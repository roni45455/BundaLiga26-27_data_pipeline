"""
data_and_stats.py
=================
Statistics & metrics module for the football dashboard.

Expects a single DataFrame loaded from the CSV produced by the extraction
pipeline, with these columns:

    matchweek            : int      – gameweek number
    matchID              : int      – unique match identifier
    matchDateTime        : str      – kick-off datetime
    leagueSeason         : int      – season year
    team1                : str      – home team name
    team2                : str      – away team name
    halftime             : str      – half-time score  e.g. "1-0"
    fulltime             : str      – full-time score  e.g. "3-2"
    team1_goal_minutes   : str/list – home goal minutes e.g. "[21, 55, 57]"
    team2_goal_minutes   : str/list – away goal minutes e.g. "[52]"

Call  prepare_data(df)  first to parse score strings into numeric columns
and convert goal-minute strings into proper Python lists.
"""

import pandas as pd
import numpy as np
import ast
from typing import Optional


# ──────────────────────────────────────────────
# COLUMN ALIASES  (match the CSV headers)
# ──────────────────────────────────────────────
MATCHDAY = "matchweek"
MATCH_ID = "matchID"
MATCH_DATE = "matchDateTime"
SEASON = "leagueSeason"
HOME_TEAM = "team1"
AWAY_TEAM = "team2"
HT_STR = "halftime"
FT_STR = "fulltime"
HOME_MINS = "team1_goal_minutes"
AWAY_MINS = "team2_goal_minutes"

# derived columns (created by prepare_data)
FT_HOME = "ft_home_goals"
FT_AWAY = "ft_away_goals"
HT_HOME = "ht_home_goals"
HT_AWAY = "ht_away_goals"


# ═══════════════════════════════════════════════
#  DATA PREPARATION
# ═══════════════════════════════════════════════

def _parse_score(score_str: str) -> tuple:
    """Split '3-1' into (3, 1) as ints."""
    try:
        parts = str(score_str).split("-")
        return int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return np.nan, np.nan


def _parse_minutes(minutes_val) -> list:
    """Convert a goal-minutes value to a Python list of ints.
    Handles: '[21, 55]' (string), [21, 55] (list), [] , NaN."""
    if isinstance(minutes_val, list):
        return minutes_val
    if pd.isna(minutes_val):
        return []
    try:
        result = ast.literal_eval(str(minutes_val))
        return result if isinstance(result, list) else []
    except (ValueError, SyntaxError):
        return []


def prepare_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Parse score strings and goal-minute lists.
    Returns a copy with added numeric columns — call once after loading CSV.
    """
    m = df.copy()

    # parse score strings → int columns
    m[[FT_HOME, FT_AWAY]] = m[FT_STR].apply(
        lambda s: pd.Series(_parse_score(s))
    )
    m[[HT_HOME, HT_AWAY]] = m[HT_STR].apply(
        lambda s: pd.Series(_parse_score(s))
    )

    # ensure ints
    for col in [FT_HOME, FT_AWAY, HT_HOME, HT_AWAY]:
        m[col] = m[col].astype(int)

    # parse goal-minute lists
    m[HOME_MINS] = m[HOME_MINS].apply(_parse_minutes)
    m[AWAY_MINS] = m[AWAY_MINS].apply(_parse_minutes)

    # parse datetime
    m[MATCH_DATE] = pd.to_datetime(m[MATCH_DATE])

    return m


# ═══════════════════════════════════════════════
#  INTERNAL: build a flat list of all goal minutes
# ═══════════════════════════════════════════════

def _explode_goals(matches: pd.DataFrame) -> pd.DataFrame:
    """
    Build a goal-level DataFrame from the minute lists in matches.
    Each row = one goal with: matchID, matchweek, team, minute, venue.
    """
    rows = []
    for _, r in matches.iterrows():
        for minute in r[HOME_MINS]:
            rows.append({
                MATCH_ID: r[MATCH_ID],
                MATCHDAY: r[MATCHDAY],
                "team": r[HOME_TEAM],
                "minute": minute,
                "venue": "home",
            })
        for minute in r[AWAY_MINS]:
            rows.append({
                MATCH_ID: r[MATCH_ID],
                MATCHDAY: r[MATCHDAY],
                "team": r[AWAY_TEAM],
                "minute": minute,
                "venue": "away",
            })
    return pd.DataFrame(rows)


# ═══════════════════════════════════════════════
#  INTERNAL: explode matches into team-perspective rows
# ═══════════════════════════════════════════════

def _build_team_rows(matches: pd.DataFrame, venue_filter: Optional[str] = None) -> pd.DataFrame:
    """
    Each match → two rows (one per team) with goals-for/against from that
    team's perspective.  venue_filter: None=all, 'home', 'away'.
    """
    rows = []
    for _, r in matches.iterrows():
        if venue_filter != "away":
            rows.append({
                "team": r[HOME_TEAM],
                "venue": "home",
                "gf": r[FT_HOME],
                "ga": r[FT_AWAY],
                "ht_gf": r[HT_HOME],
                "ht_ga": r[HT_AWAY],
                MATCHDAY: r[MATCHDAY],
                MATCH_ID: r[MATCH_ID],
                MATCH_DATE: r[MATCH_DATE],
            })
        if venue_filter != "home":
            rows.append({
                "team": r[AWAY_TEAM],
                "venue": "away",
                "gf": r[FT_AWAY],
                "ga": r[FT_HOME],
                "ht_gf": r[HT_AWAY],
                "ht_ga": r[HT_HOME],
                MATCHDAY: r[MATCHDAY],
                MATCH_ID: r[MATCH_ID],
                MATCH_DATE: r[MATCH_DATE],
            })

    df = pd.DataFrame(rows)
    df["gd"] = df["gf"] - df["ga"]
    df["win"] = (df["gf"] > df["ga"]).astype(int)
    df["draw"] = (df["gf"] == df["ga"]).astype(int)
    df["loss"] = (df["gf"] < df["ga"]).astype(int)
    df["points"] = df["win"] * 3 + df["draw"]
    df["clean_sheet"] = (df["ga"] == 0).astype(int)
    df["failed_to_score"] = (df["gf"] == 0).astype(int)
    return df


# ═══════════════════════════════════════════════
#  1.  LEAGUE TABLE / STANDINGS
# ═══════════════════════════════════════════════

def league_table(matches: pd.DataFrame, venue_filter: Optional[str] = None) -> pd.DataFrame:
    """
    Full league standings sorted by Pts → GD → GF.

    Parameters
    ----------
    matches      : prepared matches DataFrame
    venue_filter : None | 'home' | 'away'

    Returns
    -------
    DataFrame with columns:
        team, MP, W, D, L, GF, GA, GD, Pts, CS, FTS,
        PPG, win_pct, avg_gf, avg_ga
    """
    tr = _build_team_rows(matches, venue_filter)

    table = tr.groupby("team").agg(
        MP=("points", "count"),
        W=("win", "sum"),
        D=("draw", "sum"),
        L=("loss", "sum"),
        GF=("gf", "sum"),
        GA=("ga", "sum"),
        GD=("gd", "sum"),
        Pts=("points", "sum"),
        CS=("clean_sheet", "sum"),
        FTS=("failed_to_score", "sum"),
    ).reset_index()

    table["PPG"] = (table["Pts"] / table["MP"]).round(2)
    table["win_pct"] = (table["W"] / table["MP"] * 100).round(1)
    table["avg_gf"] = (table["GF"] / table["MP"]).round(2)
    table["avg_ga"] = (table["GA"] / table["MP"]).round(2)

    table = table.sort_values(
        ["Pts", "GD", "GF"], ascending=[False, False, False]
    ).reset_index(drop=True)
    table.index += 1
    table.index.name = "Pos"
    return table


# ═══════════════════════════════════════════════
#  2.  TEAM FORM  (last N matches)
# ═══════════════════════════════════════════════

def team_form(matches: pd.DataFrame, team: str, last_n: int = 5) -> pd.DataFrame:
    """
    Last N matches for a team with W/D/L result and opponent info.
    """
    tr = _build_team_rows(matches)
    t = tr[tr["team"] == team].sort_values(MATCH_DATE, ascending=False).head(last_n).copy()
    t["result"] = np.where(t["win"] == 1, "W", np.where(t["draw"] == 1, "D", "L"))
    return t[[MATCH_DATE, MATCHDAY, "venue", "gf", "ga", "result"]]


def form_string(matches: pd.DataFrame, team: str, last_n: int = 5) -> str:
    """Compact form string like 'W W D L W'."""
    f = team_form(matches, team, last_n)
    return " ".join(f["result"].tolist())


def all_teams_form(matches: pd.DataFrame, last_n: int = 5) -> pd.DataFrame:
    """Form string and points from last N for every team."""
    tr = _build_team_rows(matches)
    teams = tr["team"].unique()
    rows = []
    for team in teams:
        t = tr[tr["team"] == team].sort_values(MATCH_DATE, ascending=False).head(last_n)
        results = np.where(t["win"] == 1, "W", np.where(t["draw"] == 1, "D", "L"))
        rows.append({
            "team": team,
            "form": " ".join(results),
            "form_pts": int(t["points"].sum()),
            "form_gf": int(t["gf"].sum()),
            "form_ga": int(t["ga"].sum()),
        })
    return pd.DataFrame(rows).sort_values("form_pts", ascending=False).reset_index(drop=True)


# ═══════════════════════════════════════════════
#  3.  MATCH-LEVEL METRICS
# ═══════════════════════════════════════════════

def match_metrics(matches: pd.DataFrame) -> pd.DataFrame:
    """
    Add per-match boolean/metric columns:
        total_goals, btts, over_15, over_25, over_35,
        home_win, draw, away_win, ht_result, ft_result,
        ht_ft_same, first_half_goals, second_half_goals
    """
    m = matches.copy()

    m["total_goals"] = m[FT_HOME] + m[FT_AWAY]
    m["btts"] = (m[FT_HOME] > 0) & (m[FT_AWAY] > 0)
    m["over_15"] = m["total_goals"] > 1.5
    m["over_25"] = m["total_goals"] > 2.5
    m["over_35"] = m["total_goals"] > 3.5

    m["home_win"] = m[FT_HOME] > m[FT_AWAY]
    m["draw"] = m[FT_HOME] == m[FT_AWAY]
    m["away_win"] = m[FT_HOME] < m[FT_AWAY]

    def _result_label(gf, ga):
        if gf > ga:
            return "H"
        elif gf == ga:
            return "D"
        return "A"

    m["ht_result"] = m.apply(lambda r: _result_label(r[HT_HOME], r[HT_AWAY]), axis=1)
    m["ft_result"] = m.apply(lambda r: _result_label(r[FT_HOME], r[FT_AWAY]), axis=1)
    m["ht_ft_same"] = m["ht_result"] == m["ft_result"]

    m["first_half_goals"] = m[HT_HOME] + m[HT_AWAY]
    m["second_half_goals"] = m["total_goals"] - m["first_half_goals"]

    return m


def league_averages(matches: pd.DataFrame) -> dict:
    """League-wide averages and percentages."""
    m = match_metrics(matches)
    n = len(m)
    return {
        "matches_played": n,
        "total_goals": int(m["total_goals"].sum()),
        "avg_goals_per_match": round(m["total_goals"].mean(), 2),
        "avg_home_goals": round(m[FT_HOME].mean(), 2),
        "avg_away_goals": round(m[FT_AWAY].mean(), 2),
        "home_win_pct": round(m["home_win"].mean() * 100, 1),
        "draw_pct": round(m["draw"].mean() * 100, 1),
        "away_win_pct": round(m["away_win"].mean() * 100, 1),
        "btts_pct": round(m["btts"].mean() * 100, 1),
        "over_15_pct": round(m["over_15"].mean() * 100, 1),
        "over_25_pct": round(m["over_25"].mean() * 100, 1),
        "over_35_pct": round(m["over_35"].mean() * 100, 1),
        "avg_first_half_goals": round(m["first_half_goals"].mean(), 2),
        "avg_second_half_goals": round(m["second_half_goals"].mean(), 2),
        "ht_ft_same_pct": round(m["ht_ft_same"].mean() * 100, 1),
        "clean_sheet_matches": int(((m[FT_HOME] == 0) | (m[FT_AWAY] == 0)).sum()),
    }


# ═══════════════════════════════════════════════
#  4.  TEAM-SPECIFIC STATS
# ═══════════════════════════════════════════════

def team_stats(matches: pd.DataFrame, team: str) -> dict:
    """Comprehensive stats dictionary for a single team (overall + home/away)."""
    tr = _build_team_rows(matches)
    t = tr[tr["team"] == team]

    if t.empty:
        return {"error": f"Team '{team}' not found"}

    home = t[t["venue"] == "home"]
    away = t[t["venue"] == "away"]

    def _venue_stats(df, label):
        n = len(df)
        if n == 0:
            return {}
        return {
            f"{label}_mp": n,
            f"{label}_w": int(df["win"].sum()),
            f"{label}_d": int(df["draw"].sum()),
            f"{label}_l": int(df["loss"].sum()),
            f"{label}_gf": int(df["gf"].sum()),
            f"{label}_ga": int(df["ga"].sum()),
            f"{label}_gd": int(df["gd"].sum()),
            f"{label}_pts": int(df["points"].sum()),
            f"{label}_ppg": round(df["points"].mean(), 2),
            f"{label}_cs": int(df["clean_sheet"].sum()),
            f"{label}_fts": int(df["failed_to_score"].sum()),
            f"{label}_avg_gf": round(df["gf"].mean(), 2),
            f"{label}_avg_ga": round(df["ga"].mean(), 2),
        }

    n = len(t)
    stats = {
        "team": team,
        "mp": n,
        "w": int(t["win"].sum()),
        "d": int(t["draw"].sum()),
        "l": int(t["loss"].sum()),
        "gf": int(t["gf"].sum()),
        "ga": int(t["ga"].sum()),
        "gd": int(t["gd"].sum()),
        "pts": int(t["points"].sum()),
        "ppg": round(t["points"].mean(), 2),
        "win_pct": round(t["win"].mean() * 100, 1),
        "clean_sheets": int(t["clean_sheet"].sum()),
        "clean_sheet_pct": round(t["clean_sheet"].mean() * 100, 1),
        "failed_to_score": int(t["failed_to_score"].sum()),
        "fts_pct": round(t["failed_to_score"].mean() * 100, 1),
        "avg_gf": round(t["gf"].mean(), 2),
        "avg_ga": round(t["ga"].mean(), 2),
    }
    stats.update(_venue_stats(home, "home"))
    stats.update(_venue_stats(away, "away"))
    return stats


def team_btts_and_overs(matches: pd.DataFrame, team: str) -> dict:
    """BTTS and Over/Under percentages for a specific team's matches."""
    team_matches = matches[
        (matches[HOME_TEAM] == team) | (matches[AWAY_TEAM] == team)
    ].copy()
    n = len(team_matches)
    if n == 0:
        return {"error": f"No matches for '{team}'"}

    team_matches["total_goals"] = team_matches[FT_HOME] + team_matches[FT_AWAY]
    team_matches["btts"] = (team_matches[FT_HOME] > 0) & (team_matches[FT_AWAY] > 0)

    return {
        "team": team,
        "matches": n,
        "btts_pct": round(team_matches["btts"].mean() * 100, 1),
        "over_15_pct": round((team_matches["total_goals"] > 1.5).mean() * 100, 1),
        "over_25_pct": round((team_matches["total_goals"] > 2.5).mean() * 100, 1),
        "over_35_pct": round((team_matches["total_goals"] > 3.5).mean() * 100, 1),
    }


# ═══════════════════════════════════════════════
#  5.  GOAL TIMING ANALYSIS
# ═══════════════════════════════════════════════

def goal_timing_distribution(matches: pd.DataFrame, interval: int = 15) -> pd.DataFrame:
    """
    All goals binned by time intervals (default 15-min buckets).
    Returns: interval, goal_count, pct.
    """
    goals = _explode_goals(matches)
    if goals.empty:
        return pd.DataFrame(columns=["interval", "goal_count", "pct"])

    goals["minute"] = goals["minute"].astype(int)
    max_min = max(goals["minute"].max(), 90)
    bins = list(range(0, max_min + interval, interval))
    labels = [f"{b+1}-{min(b + interval, 90)}'" for b in bins[:-1]]

    goals["interval"] = pd.cut(goals["minute"], bins=bins, labels=labels, right=True)
    dist = goals.groupby("interval", observed=False).size().reset_index(name="goal_count")
    dist["pct"] = (dist["goal_count"] / dist["goal_count"].sum() * 100).round(1)
    return dist


def team_goal_timing(matches: pd.DataFrame, team: str, interval: int = 15) -> pd.DataFrame:
    """Goal timing distribution for a specific team."""
    goals = _explode_goals(matches)
    goals = goals[goals["team"] == team]
    if goals.empty:
        return pd.DataFrame(columns=["interval", "goal_count", "pct"])

    goals["minute"] = goals["minute"].astype(int)
    max_min = max(goals["minute"].max(), 90)
    bins = list(range(0, max_min + interval, interval))
    labels = [f"{b+1}-{min(b + interval, 90)}'" for b in bins[:-1]]

    goals["interval"] = pd.cut(goals["minute"], bins=bins, labels=labels, right=True)
    dist = goals.groupby("interval", observed=False).size().reset_index(name="goal_count")
    dist["pct"] = (dist["goal_count"] / dist["goal_count"].sum() * 100).round(1)
    return dist


def first_half_vs_second_half_goals(matches: pd.DataFrame) -> dict:
    """Split all goals into 1st half (≤45) vs 2nd half (>45)."""
    goals = _explode_goals(matches)
    if goals.empty:
        return {"first_half_goals": 0, "second_half_goals": 0,
                "first_half_pct": 0, "second_half_pct": 0}

    first = len(goals[goals["minute"] <= 45])
    second = len(goals[goals["minute"] > 45])
    total = first + second
    return {
        "first_half_goals": first,
        "second_half_goals": second,
        "first_half_pct": round(first / total * 100, 1) if total else 0,
        "second_half_pct": round(second / total * 100, 1) if total else 0,
    }


# ═══════════════════════════════════════════════
#  6.  HT / FT PATTERNS
# ═══════════════════════════════════════════════

def ht_ft_matrix(matches: pd.DataFrame) -> pd.DataFrame:
    """
    Cross-tabulation of half-time result vs full-time result.
    Rows = HT result (H/D/A), cols = FT result.
    """
    m = match_metrics(matches)
    ct = pd.crosstab(m["ht_result"], m["ft_result"], margins=True, margins_name="Total")
    order = [x for x in ["H", "D", "A", "Total"] if x in ct.index]
    ct = ct.reindex(index=order, columns=order)
    return ct


def comeback_wins(matches: pd.DataFrame) -> pd.DataFrame:
    """Matches where a team was losing at HT but won at FT."""
    m = match_metrics(matches)
    comebacks = m[
        ((m["ht_result"] == "A") & (m["ft_result"] == "H"))
        | ((m["ht_result"] == "H") & (m["ft_result"] == "A"))
    ].copy()
    comebacks["comeback_team"] = np.where(
        (comebacks["ht_result"] == "A") & (comebacks["ft_result"] == "H"),
        comebacks[HOME_TEAM],
        comebacks[AWAY_TEAM],
    )
    return comebacks[[MATCH_ID, MATCHDAY, HOME_TEAM, AWAY_TEAM,
                       HT_HOME, HT_AWAY, FT_HOME, FT_AWAY,
                       "comeback_team"]]


# ═══════════════════════════════════════════════
#  7.  HEAD-TO-HEAD
# ═══════════════════════════════════════════════

def head_to_head(matches: pd.DataFrame, team_a: str, team_b: str) -> dict:
    """Head-to-head record between two teams."""
    h2h = matches[
        ((matches[HOME_TEAM] == team_a) & (matches[AWAY_TEAM] == team_b))
        | ((matches[HOME_TEAM] == team_b) & (matches[AWAY_TEAM] == team_a))
    ]

    if h2h.empty:
        return {"error": f"No matches between {team_a} and {team_b}"}

    a_wins, b_wins, draws = 0, 0, 0
    a_goals, b_goals = 0, 0

    for _, r in h2h.iterrows():
        if r[HOME_TEAM] == team_a:
            a_g, b_g = r[FT_HOME], r[FT_AWAY]
        else:
            a_g, b_g = r[FT_AWAY], r[FT_HOME]
        a_goals += a_g
        b_goals += b_g
        if a_g > b_g:
            a_wins += 1
        elif a_g < b_g:
            b_wins += 1
        else:
            draws += 1

    n = len(h2h)
    return {
        "matches": n,
        f"{team_a}_wins": a_wins,
        "draws": draws,
        f"{team_b}_wins": b_wins,
        f"{team_a}_goals": int(a_goals),
        f"{team_b}_goals": int(b_goals),
        "avg_total_goals": round((a_goals + b_goals) / n, 2),
    }


# ═══════════════════════════════════════════════
#  8.  POINTS PROGRESSION OVER MATCHDAYS
# ═══════════════════════════════════════════════

def points_progression(matches: pd.DataFrame, teams: Optional[list] = None) -> pd.DataFrame:
    """
    Cumulative points per matchday for each team (or a subset).
    Returns: team, matchweek, match_pts, cumulative_pts.
    """
    tr = _build_team_rows(matches)
    if teams:
        tr = tr[tr["team"].isin(teams)]

    tr = tr.sort_values(["team", MATCHDAY])
    tr["cumulative_pts"] = tr.groupby("team")["points"].cumsum()
    return tr[["team", MATCHDAY, "points", "cumulative_pts"]].rename(
        columns={"points": "match_pts"}
    )


def position_by_matchday(matches: pd.DataFrame) -> pd.DataFrame:
    """
    League position of each team at each matchday.
    Returns: team, matchweek, cumulative_pts, cum_gd, position.
    """
    prog = points_progression(matches)

    tr = _build_team_rows(matches).sort_values(["team", MATCHDAY])
    tr["cum_gd"] = tr.groupby("team")["gd"].cumsum()
    tr["cum_gf"] = tr.groupby("team")["gf"].cumsum()

    prog = prog.merge(
        tr[["team", MATCHDAY, "cum_gd", "cum_gf"]],
        on=["team", MATCHDAY],
        how="left",
    )

    prog["position"] = prog.groupby(MATCHDAY).apply(
        lambda g: g[["cumulative_pts", "cum_gd", "cum_gf"]]
        .apply(tuple, axis=1)
        .rank(ascending=False, method="min")
    ).reset_index(level=0, drop=True)

    prog["position"] = prog["position"].astype(int)
    return prog


# ═══════════════════════════════════════════════
#  9.  SCORING STREAKS & RECORDS
# ═══════════════════════════════════════════════

def scoring_streaks(matches: pd.DataFrame) -> pd.DataFrame:
    """
    For each team: longest + current winning, unbeaten, scoring,
    and clean-sheet streaks.
    """
    tr = _build_team_rows(matches).sort_values(["team", MATCHDAY])
    teams = tr["team"].unique()
    rows = []

    for team in teams:
        t = tr[tr["team"] == team].reset_index(drop=True)
        best_win, best_unbeaten, best_scoring, best_cs = 0, 0, 0, 0
        cur_win, cur_unbeaten, cur_scoring, cur_cs = 0, 0, 0, 0

        for _, r in t.iterrows():
            if r["win"]:
                cur_win += 1
                best_win = max(best_win, cur_win)
            else:
                cur_win = 0

            if r["loss"] == 0:
                cur_unbeaten += 1
                best_unbeaten = max(best_unbeaten, cur_unbeaten)
            else:
                cur_unbeaten = 0

            if r["gf"] > 0:
                cur_scoring += 1
                best_scoring = max(best_scoring, cur_scoring)
            else:
                cur_scoring = 0

            if r["clean_sheet"]:
                cur_cs += 1
                best_cs = max(best_cs, cur_cs)
            else:
                cur_cs = 0

        rows.append({
            "team": team,
            "longest_win_streak": best_win,
            "longest_unbeaten_streak": best_unbeaten,
            "longest_scoring_streak": best_scoring,
            "longest_clean_sheet_streak": best_cs,
            "current_win_streak": cur_win,
            "current_unbeaten_streak": cur_unbeaten,
            "current_scoring_streak": cur_scoring,
            "current_cs_streak": cur_cs,
        })

    return pd.DataFrame(rows).sort_values("longest_win_streak", ascending=False).reset_index(drop=True)


# ═══════════════════════════════════════════════
#  10.  BIGGEST WINS / HIGHEST SCORING
# ═══════════════════════════════════════════════

def biggest_wins(matches: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Matches with the largest goal difference."""
    m = matches.copy()
    m["goal_diff"] = (m[FT_HOME] - m[FT_AWAY]).abs()
    m["total_goals"] = m[FT_HOME] + m[FT_AWAY]
    return m.nlargest(top_n, ["goal_diff", "total_goals"])[
        [MATCHDAY, HOME_TEAM, AWAY_TEAM, FT_HOME, FT_AWAY, "goal_diff"]
    ].reset_index(drop=True)


def highest_scoring(matches: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Matches with the most goals."""
    m = matches.copy()
    m["total_goals"] = m[FT_HOME] + m[FT_AWAY]
    return m.nlargest(top_n, "total_goals")[
        [MATCHDAY, HOME_TEAM, AWAY_TEAM, FT_HOME, FT_AWAY, "total_goals"]
    ].reset_index(drop=True)


# ═══════════════════════════════════════════════
#  11.  GOALS PER MATCHDAY (TREND)
# ═══════════════════════════════════════════════

def goals_per_matchday(matches: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregate goal stats per matchday.
    Returns: matchweek, matches, total_goals, avg_goals, home_goals, away_goals.
    """
    m = matches.copy()
    m["total_goals"] = m[FT_HOME] + m[FT_AWAY]

    agg = m.groupby(MATCHDAY).agg(
        matches=(MATCH_ID, "count"),
        total_goals=("total_goals", "sum"),
        home_goals=(FT_HOME, "sum"),
        away_goals=(FT_AWAY, "sum"),
    ).reset_index()

    agg["avg_goals"] = (agg["total_goals"] / agg["matches"]).round(2)
    return agg


# ═══════════════════════════════════════════════
#  12.  FIRST GOAL ADVANTAGE
# ═══════════════════════════════════════════════

def first_goal_advantage(matches: pd.DataFrame) -> dict:
    """
    How often does the team that scores first win / draw / lose?
    Uses goal-minute lists — no separate goals DataFrame needed.
    """
    wins, draws, losses = 0, 0, 0

    for _, r in matches.iterrows():
        home_mins = r[HOME_MINS] if isinstance(r[HOME_MINS], list) else []
        away_mins = r[AWAY_MINS] if isinstance(r[AWAY_MINS], list) else []

        # skip matches with no goals
        if not home_mins and not away_mins:
            continue

        first_home = min(home_mins) if home_mins else float("inf")
        first_away = min(away_mins) if away_mins else float("inf")

        if first_home < first_away:
            # home scored first
            if r[FT_HOME] > r[FT_AWAY]:
                wins += 1
            elif r[FT_HOME] == r[FT_AWAY]:
                draws += 1
            else:
                losses += 1
        elif first_away < first_home:
            # away scored first
            if r[FT_AWAY] > r[FT_HOME]:
                wins += 1
            elif r[FT_AWAY] == r[FT_HOME]:
                draws += 1
            else:
                losses += 1
        # if equal minutes (simultaneous), skip — ambiguous

    n = wins + draws + losses
    return {
        "matches_with_first_goal": n,
        "first_scorer_wins": wins,
        "first_scorer_draws": draws,
        "first_scorer_losses": losses,
        "first_scorer_win_pct": round(wins / n * 100, 1) if n else 0,
    }


# ═══════════════════════════════════════════════
#  13.  CONVENIENCE HELPERS
# ═══════════════════════════════════════════════

def all_teams(matches: pd.DataFrame) -> list:
    """Return sorted list of unique team names."""
    teams = set(matches[HOME_TEAM].unique()) | set(matches[AWAY_TEAM].unique())
    return sorted(teams)


def matchday_summary(matches: pd.DataFrame, matchday_num: int) -> pd.DataFrame:
    """All results for a single matchday."""
    md = matches[matches[MATCHDAY] == matchday_num].copy()
    md["score"] = md[FT_HOME].astype(str) + " - " + md[FT_AWAY].astype(str)
    return md[[HOME_TEAM, "score", AWAY_TEAM]].reset_index(drop=True)


# ═══════════════════════════════════════════════
#  QUICK DEMO  (runs only when executed directly)
# ═══════════════════════════════════════════════

if __name__ == "__main__":
    print("data_and_stats.py loaded successfully.\n")
    print("Available functions:")
    public = [name for name in dir() if not name.startswith("_")
              and callable(eval(name)) and name not in ("pd", "np", "ast", "Optional")]
    for fn in sorted(public):
        print(f"  • {fn}")