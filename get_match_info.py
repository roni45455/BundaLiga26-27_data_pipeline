import json
import time
from pathlib import Path
import requests
import pandas as pd


BASE_URL = "https://api.openligadb.de"
LEAGUE = "bl1"
SEASON = "2026"

def get_current_matchweek(LEAGUE):
    response = requests.get(f"{BASE_URL}/getcurrentgroup/{LEAGUE}")
    return response.json()['groupOrderID']

completed_mw = set()

def get_weeks_to_fetch(current_week, completed_weeks):
    return [w for w in range(1, current_week + 1) if w not in completed_weeks]

def fetch_matchweek(LEAGUE, season, mw):
    response = requests.get(f"{BASE_URL}/getmatchdata/{LEAGUE}/{season}/{mw}")
    return response.json()
def extract_finished_matches(matches, mw):
    new_rows = []
    all_finished = True
    
    for match in matches:
        if not match.get('matchIsFinished'):
            all_finished = False
            continue
        
        ht_result = ft_result = None
        for r in match.get('matchResults', []):
            if r['resultTypeKind'] == 'HalfTime':
                ht_result = f"{r['pointsTeam1']}-{r['pointsTeam2']}"
            elif r['resultTypeKind'] == 'After90Minutes':
                ft_result = f"{r['pointsTeam1']}-{r['pointsTeam2']}"
        
        team1_id = match['team1']['teamId']
        team1_goals = []
        team2_goals = []
        
        for g in match.get('goals', []):
            if g.get('matchMinute') is not None:
                if g.get('scoringTeamId') == team1_id:
                    team1_goals.append(g['matchMinute'])
                else:
                    team2_goals.append(g['matchMinute'])
        
        new_rows.append({
            "matchweek": mw,
            "matchID": match['matchID'],
            "matchDateTime": match['matchDateTime'],
            "leagueSeason": match['leagueSeason'],
            "team1": match['team1']['shortName'],
            "team2": match['team2']['shortName'],
            "halftime": ht_result,
            "fulltime": ft_result,
            "team1_goal_minutes": team1_goals,
            "team2_goal_minutes": team2_goals,
        })
    
    return new_rows, all_finished


def update_dataframe(df, new_rows, week):
    # Delete old rows for this week (skip if df is empty)
    if not df.empty:
        df = df[df['matchweek'] != week]
    
    # Insert fresh data
    if new_rows:
        new_df = pd.DataFrame(new_rows)
        new_df['matchDateTime'] = pd.to_datetime(new_df['matchDateTime'])
        df = pd.concat([df, new_df], ignore_index=True)
        df.sort_values('matchDateTime', ascending=True, inplace=True)
        df.reset_index(drop=True, inplace=True)
    
    return df

df = pd.DataFrame()

def run(LEAGUE, SEASON):
    global df
    
    # Phase 1 — which weeks to fetch
    current_week = get_current_matchweek(LEAGUE)
    weeks_to_fetch = get_weeks_to_fetch(current_week, completed_mw)
    
    if not weeks_to_fetch:
        print("Nothing new to fetch")
        return df
    
    # Phase 2 — fetch, extract, update
    total_new = 0
    for week in weeks_to_fetch:
        matches = fetch_matchweek(LEAGUE, SEASON, week)
        rows, is_complete = extract_finished_matches(matches, week)
        df = update_dataframe(df, rows, week)
        
        if is_complete:
            completed_mw.add(week)
        
        total_new += len(rows)
        print(f"Week {week}: {'✓ locked' if is_complete else '⏳ partial'} ({len(rows)} rows)")
    
    print(f"\nTotal new rows: {total_new}")
    print(f"DataFrame size: {len(df)}")
    print(f"Completed weeks: {sorted(completed_mw)}")

    return df


def save_matches(df, path):
    # Refuse to overwrite a good file with an empty one
    if df.empty:
        raise ValueError("No matches to save - keeping the existing CSV")

    df.to_csv(path, index=False)
    print(f"Saved {len(df)} matches to {path}")
