"""
app.py
======
Streamlit dashboard for Bundesliga / league football stats.

Usage:
    streamlit run app.py

Requires:
    pip install streamlit pandas plotly
    + data_and_stats.py in the same directory
    + get_match_info.csv (or configure CSV_PATH below)
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import data_and_stats as ds

# ──────────────────────────────────────────────
# CONFIG
# ──────────────────────────────────────────────
CSV_PATH = "get_match_info.csv"
PAGE_TITLE = "Bundesliga Dashboard"
PAGE_ICON = "⚽"

COLORS = {
    "primary": "#D20515",       # Bundesliga red
    "secondary": "#1A1A2E",     # dark navy
    "accent": "#E94560",        # softer red
    "success": "#2ECC71",       # green for wins
    "warning": "#F39C12",       # amber for draws
    "danger": "#E74C3C",        # red for losses
    "bg_card": "#F8F9FA",
    "home": "#3498DB",
    "away": "#E67E22",
    "neutral": "#95A5A6",
}

# ──────────────────────────────────────────────
# DATA LOADING
# ──────────────────────────────────────────────

@st.cache_data
def load_data():
    raw = pd.read_csv(CSV_PATH)
    return ds.prepare_data(raw)


# ──────────────────────────────────────────────
# HELPERS
# ──────────────────────────────────────────────

def metric_row(cols_data: list[tuple], columns=None):
    """Render a row of st.metric cards.  cols_data = [(label, value, delta?), ...]"""
    if columns is None:
        columns = st.columns(len(cols_data))
    for col, item in zip(columns, cols_data):
        label, value = item[0], item[1]
        delta = item[2] if len(item) > 2 else None
        col.metric(label, value, delta)


def form_badges(form_str: str) -> str:
    """Convert 'W D L' into colored emoji badges for display."""
    mapping = {"W": "🟢", "D": "🟡", "L": "🔴"}
    return " ".join(mapping.get(c, c) for c in form_str.split())


def styled_table(df: pd.DataFrame):
    """Display a DataFrame with clean styling."""
    st.dataframe(df, use_container_width=True, hide_index=False)


# ──────────────────────────────────────────────
# PAGE: LEAGUE OVERVIEW
# ──────────────────────────────────────────────

def page_league_overview(df):
    st.header("League Overview")

    avgs = ds.league_averages(df)

    # KPI row 1 — core numbers
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matches Played", avgs["matches_played"])
    c2.metric("Total Goals", avgs["total_goals"])
    c3.metric("Avg Goals / Match", avgs["avg_goals_per_match"])
    c4.metric("Clean Sheet Matches", avgs["clean_sheet_matches"])

    # KPI row 2 — results split
    c1, c2, c3 = st.columns(3)
    c1.metric("Home Win %", f"{avgs['home_win_pct']}%")
    c2.metric("Draw %", f"{avgs['draw_pct']}%")
    c3.metric("Away Win %", f"{avgs['away_win_pct']}%")

    # KPI row 3 — betting metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BTTS %", f"{avgs['btts_pct']}%")
    c2.metric("Over 1.5 %", f"{avgs['over_15_pct']}%")
    c3.metric("Over 2.5 %", f"{avgs['over_25_pct']}%")
    c4.metric("Over 3.5 %", f"{avgs['over_35_pct']}%")

    st.divider()

    # ── League table ──
    st.subheader("Standings")
    venue = st.radio(
        "Filter", ["Overall", "Home", "Away"],
        horizontal=True, key="table_venue"
    )
    venue_map = {"Overall": None, "Home": "home", "Away": "away"}
    table = ds.league_table(df, venue_filter=venue_map[venue])
    st.dataframe(
        table[["team", "MP", "W", "D", "L", "GF", "GA", "GD", "Pts", "PPG"]],
        use_container_width=True,
    )

    st.divider()

    # ── Goals per matchday trend ──
    st.subheader("Goals per Matchday")
    gpm = ds.goals_per_matchday(df)
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=gpm["matchweek"], y=gpm["home_goals"],
        name="Home Goals", marker_color=COLORS["home"],
    ))
    fig.add_trace(go.Bar(
        x=gpm["matchweek"], y=gpm["away_goals"],
        name="Away Goals", marker_color=COLORS["away"],
    ))
    fig.add_trace(go.Scatter(
        x=gpm["matchweek"], y=gpm["avg_goals"],
        name="Avg Goals", mode="lines+markers",
        line=dict(color=COLORS["primary"], width=2),
        yaxis="y2",
    ))
    fig.update_layout(
        barmode="stack",
        xaxis_title="Matchweek",
        yaxis_title="Total Goals",
        yaxis2=dict(title="Avg Goals", overlaying="y", side="right"),
        legend=dict(orientation="h", y=-0.15),
        height=400, margin=dict(t=20),
    )
    st.plotly_chart(fig, use_container_width=True)

    # ── Goal timing + 1H vs 2H side by side ──
    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.subheader("Goal Timing Distribution")
        timing = ds.goal_timing_distribution(df)
        fig_timing = px.bar(
            timing, x="interval", y="goal_count",
            text="pct", color_discrete_sequence=[COLORS["primary"]],
        )
        fig_timing.update_traces(texttemplate="%{text}%", textposition="outside")
        fig_timing.update_layout(
            xaxis_title="Interval", yaxis_title="Goals",
            height=350, margin=dict(t=20),
        )
        st.plotly_chart(fig_timing, use_container_width=True)

    with col_right:
        st.subheader("1st vs 2nd Half")
        halves = ds.first_half_vs_second_half_goals(df)
        fig_halves = go.Figure(go.Pie(
            labels=["1st Half", "2nd Half"],
            values=[halves["first_half_goals"], halves["second_half_goals"]],
            marker_colors=[COLORS["home"], COLORS["away"]],
            hole=0.45,
            textinfo="value+percent",
        ))
        fig_halves.update_layout(height=350, margin=dict(t=20, b=0))
        st.plotly_chart(fig_halves, use_container_width=True)

    # ── HT/FT matrix ──
    st.subheader("Half-Time / Full-Time Matrix")
    matrix = ds.ht_ft_matrix(df)
    st.dataframe(matrix, use_container_width=True)

    # ── First goal advantage ──
    st.subheader("First Goal Advantage")
    fga = ds.first_goal_advantage(df)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matches", fga["matches_with_first_goal"])
    c2.metric("Wins", f"{fga['first_scorer_wins']}  ({fga['first_scorer_win_pct']}%)")
    c3.metric("Draws", fga["first_scorer_draws"])
    c4.metric("Losses", fga["first_scorer_losses"])


# ──────────────────────────────────────────────
# PAGE: TEAM ANALYSIS
# ──────────────────────────────────────────────

def page_team_analysis(df):
    st.header("Team Analysis")

    teams = ds.all_teams(df)
    team = st.selectbox("Select Team", teams, key="team_select")

    stats = ds.team_stats(df, team)

    # ── KPI row ──
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("MP", stats["mp"])
    c2.metric("Pts", stats["pts"])
    c3.metric("PPG", stats["ppg"])
    c4.metric("GD", f"{'+' if stats['gd'] > 0 else ''}{stats['gd']}")
    c5.metric("Win %", f"{stats['win_pct']}%")

    # ── Form ──
    st.subheader("Current Form")
    form_str = ds.form_string(df, team)
    st.markdown(f"### {form_badges(form_str)}")
    st.caption(f"Last {len(form_str.split())} matches: {form_str}")

    st.divider()

    # ── Overall vs Home vs Away ──
    st.subheader("Performance Split")
    split_data = []
    for label, prefix in [("Overall", ""), ("Home", "home_"), ("Away", "away_")]:
        mp_key = f"{prefix}mp" if prefix else "mp"
        if mp_key not in stats:
            continue
        split_data.append({
            "Venue": label,
            "MP": stats[mp_key],
            "W": stats[f"{prefix}w"],
            "D": stats[f"{prefix}d"],
            "L": stats[f"{prefix}l"],
            "GF": stats[f"{prefix}gf"],
            "GA": stats[f"{prefix}ga"],
            "GD": stats[f"{prefix}gd"],
            "Pts": stats[f"{prefix}pts"],
            "PPG": stats[f"{prefix}ppg"],
            "CS": stats.get(f"{prefix}cs", stats.get("clean_sheets", 0)),
        })
    st.dataframe(pd.DataFrame(split_data).set_index("Venue"), use_container_width=True)

    st.divider()

    col_left, col_right = st.columns(2)

    # ── BTTS & Overs ──
    with col_left:
        st.subheader("BTTS & Over/Under")
        bo = ds.team_btts_and_overs(df, team)
        labels = ["BTTS", "Over 1.5", "Over 2.5", "Over 3.5"]
        values = [bo["btts_pct"], bo["over_15_pct"], bo["over_25_pct"], bo["over_35_pct"]]
        fig_bo = px.bar(
            x=labels, y=values,
            text=[f"{v}%" for v in values],
            color_discrete_sequence=[COLORS["accent"]],
        )
        fig_bo.update_traces(textposition="outside")
        fig_bo.update_layout(
            yaxis_title="%", yaxis_range=[0, 105],
            xaxis_title="", height=350, margin=dict(t=20),
        )
        st.plotly_chart(fig_bo, use_container_width=True)

    # ── Team goal timing ──
    with col_right:
        st.subheader("Goal Timing")
        tgt = ds.team_goal_timing(df, team)
        if not tgt.empty:
            fig_tgt = px.bar(
                tgt, x="interval", y="goal_count",
                text="pct", color_discrete_sequence=[COLORS["primary"]],
            )
            fig_tgt.update_traces(texttemplate="%{text}%", textposition="outside")
            fig_tgt.update_layout(
                xaxis_title="Interval", yaxis_title="Goals",
                height=350, margin=dict(t=20),
            )
            st.plotly_chart(fig_tgt, use_container_width=True)
        else:
            st.info("No goals scored yet.")

    # ── Streaks ──
    st.subheader("Streaks")
    streaks = ds.scoring_streaks(df)
    team_streak = streaks[streaks["team"] == team]
    if not team_streak.empty:
        s = team_streak.iloc[0]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Win Streak", f"{s['current_win_streak']}",
                   delta=f"Best: {s['longest_win_streak']}", delta_color="off")
        c2.metric("Unbeaten", f"{s['current_unbeaten_streak']}",
                   delta=f"Best: {s['longest_unbeaten_streak']}", delta_color="off")
        c3.metric("Scoring", f"{s['current_scoring_streak']}",
                   delta=f"Best: {s['longest_scoring_streak']}", delta_color="off")
        c4.metric("Clean Sheets", f"{s['current_cs_streak']}",
                   delta=f"Best: {s['longest_clean_sheet_streak']}", delta_color="off")


# ──────────────────────────────────────────────
# PAGE: HEAD-TO-HEAD
# ──────────────────────────────────────────────

def page_head_to_head(df):
    st.header("Head-to-Head")

    teams = ds.all_teams(df)
    col1, col2 = st.columns(2)
    team_a = col1.selectbox("Team A", teams, index=0, key="h2h_a")
    team_b = col2.selectbox("Team B", teams, index=min(1, len(teams) - 1), key="h2h_b")

    if team_a == team_b:
        st.warning("Please select two different teams.")
        return

    h2h = ds.head_to_head(df, team_a, team_b)

    if "error" in h2h:
        st.info(h2h["error"])
        return

    # KPIs
    c1, c2, c3 = st.columns(3)
    c1.metric(f"{team_a} Wins", h2h[f"{team_a}_wins"])
    c2.metric("Draws", h2h["draws"])
    c3.metric(f"{team_b} Wins", h2h[f"{team_b}_wins"])

    c1, c2, c3 = st.columns(3)
    c1.metric(f"{team_a} Goals", h2h[f"{team_a}_goals"])
    c2.metric("Avg Total Goals", h2h["avg_total_goals"])
    c3.metric(f"{team_b} Goals", h2h[f"{team_b}_goals"])

    # Show the actual matches
    st.subheader("Matches")
    h2h_matches = df[
        ((df["team1"] == team_a) & (df["team2"] == team_b))
        | ((df["team1"] == team_b) & (df["team2"] == team_a))
    ].copy()
    h2h_matches["score"] = (
        h2h_matches["ft_home_goals"].astype(str) + " - "
        + h2h_matches["ft_away_goals"].astype(str)
    )
    st.dataframe(
        h2h_matches[["matchweek", "team1", "score", "team2"]].reset_index(drop=True),
        use_container_width=True, hide_index=True,
    )


# ──────────────────────────────────────────────
# PAGE: MATCHDAY VIEW
# ──────────────────────────────────────────────

def page_matchday(df):
    st.header("Matchday View")

    matchdays = sorted(df["matchweek"].unique())
    md = st.selectbox("Select Matchday", matchdays, index=len(matchdays) - 1, key="md_select")

    summary = ds.matchday_summary(df, md)
    st.subheader(f"Matchweek {md} Results")
    st.dataframe(summary, use_container_width=True, hide_index=True)

    st.divider()

    # ── Biggest wins & highest scoring from full season ──
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("Biggest Wins (Season)")
        st.dataframe(
            ds.biggest_wins(df, 5).rename(columns={
                "matchweek": "MW", "team1": "Home", "team2": "Away",
                "ft_home_goals": "HG", "ft_away_goals": "AG", "goal_diff": "Diff",
            }),
            use_container_width=True, hide_index=True,
        )
    with col_right:
        st.subheader("Highest Scoring (Season)")
        st.dataframe(
            ds.highest_scoring(df, 5).rename(columns={
                "matchweek": "MW", "team1": "Home", "team2": "Away",
                "ft_home_goals": "HG", "ft_away_goals": "AG", "total_goals": "Total",
            }),
            use_container_width=True, hide_index=True,
        )

    # ── Comeback wins ──
    st.subheader("Comeback Wins (Season)")
    cbacks = ds.comeback_wins(df)
    if cbacks.empty:
        st.info("No comeback wins yet.")
    else:
        st.dataframe(
            cbacks.rename(columns={
                "matchID": "ID", "matchweek": "MW", "team1": "Home", "team2": "Away",
                "ht_home_goals": "HT H", "ht_away_goals": "HT A",
                "ft_home_goals": "FT H", "ft_away_goals": "FT A",
                "comeback_team": "Comeback",
            }),
            use_container_width=True, hide_index=True,
        )


# ──────────────────────────────────────────────
# PAGE: STANDINGS RACE
# ──────────────────────────────────────────────

def page_standings_race(df):
    st.header("Standings Race")

    teams = ds.all_teams(df)
    default_top = ds.league_table(df).head(6)["team"].tolist()
    selected = st.multiselect(
        "Select teams to compare",
        teams,
        default=default_top,
        key="race_teams",
    )

    if not selected:
        st.info("Select at least one team.")
        return

    # ── Points progression ──
    st.subheader("Points Progression")
    prog = ds.points_progression(df, teams=selected)
    fig_pts = px.line(
        prog, x="matchweek", y="cumulative_pts", color="team",
        markers=True,
    )
    fig_pts.update_layout(
        xaxis_title="Matchweek", yaxis_title="Cumulative Points",
        legend_title="Team", height=450, margin=dict(t=20),
        xaxis=dict(dtick=1),
    )
    st.plotly_chart(fig_pts, use_container_width=True)

    # ── Position by matchday ──
    st.subheader("League Position over Time")
    pos = ds.position_by_matchday(df)
    pos = pos[pos["team"].isin(selected)]
    fig_pos = px.line(
        pos, x="matchweek", y="position", color="team",
        markers=True,
    )
    fig_pos.update_layout(
        xaxis_title="Matchweek", yaxis_title="Position",
        yaxis=dict(autorange="reversed", dtick=1),
        legend_title="Team", height=450, margin=dict(t=20),
        xaxis=dict(dtick=1),
    )
    st.plotly_chart(fig_pos, use_container_width=True)

    # ── Form table ──
    st.subheader("Current Form (Last 5)")
    form_df = ds.all_teams_form(df, last_n=5)
    form_df["form_display"] = form_df["form"].apply(form_badges)
    st.dataframe(
        form_df[["team", "form_display", "form_pts", "form_gf", "form_ga"]].rename(columns={
            "team": "Team", "form_display": "Form", "form_pts": "Pts",
            "form_gf": "GF", "form_ga": "GA",
        }),
        use_container_width=True, hide_index=True,
    )

    # ── Streaks table ──
    st.subheader("Streaks")
    streaks = ds.scoring_streaks(df)
    st.dataframe(
        streaks.rename(columns={
            "team": "Team",
            "longest_win_streak": "Best Win",
            "longest_unbeaten_streak": "Best Unbeaten",
            "longest_scoring_streak": "Best Scoring",
            "longest_clean_sheet_streak": "Best CS",
            "current_win_streak": "Curr Win",
            "current_unbeaten_streak": "Curr Unbeaten",
            "current_scoring_streak": "Curr Scoring",
            "current_cs_streak": "Curr CS",
        }),
        use_container_width=True, hide_index=True,
    )


# ──────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────

def main():
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon=PAGE_ICON,
        layout="wide",
    )

    # Sidebar navigation
    st.sidebar.title(f"{PAGE_ICON} {PAGE_TITLE}")
    st.sidebar.markdown("---")
    page = st.sidebar.radio(
        "Navigate",
        ["League Overview", "Team Analysis", "Head-to-Head",
         "Matchday View", "Standings Race"],
        label_visibility="collapsed",
    )

    # Season info
    df = load_data()
    season = df["leagueSeason"].iloc[0]
    max_mw = df["matchweek"].max()
    st.sidebar.markdown("---")
    st.sidebar.caption(f"Season {season}/{season+1}")
    st.sidebar.caption(f"Matchweeks 1–{max_mw} · {len(df)} matches")

    # Route to page
    if page == "League Overview":
        page_league_overview(df)
    elif page == "Team Analysis":
        page_team_analysis(df)
    elif page == "Head-to-Head":
        page_head_to_head(df)
    elif page == "Matchday View":
        page_matchday(df)
    elif page == "Standings Race":
        page_standings_race(df)


if __name__ == "__main__":
    main()