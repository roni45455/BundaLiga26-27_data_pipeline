# ⚽ Bundesliga Match Analysis

Download Bundesliga results, turn them into statistics, and explore them in an interactive dashboard.

The data comes from [OpenLigaDB](https://www.openligadb.de), a free community API. You don't need an account or an API key.

> Covers the **Bundesliga 2026/27** season. The project began as a Premier League tracker.

## Contents

- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Project files](#project-files)
- [The notebook, step by step](#the-notebook-step-by-step)
- [The dashboard](#the-dashboard)
- [The data](#the-data)
- [Statistics you can use](#statistics-you-can-use)
- [Common changes](#common-changes)
- [Troubleshooting](#troubleshooting)
- [Known issues](#known-issues)
- [What's next](#whats-next)

## Quick start

You need Python 3.10 or newer. Run these commands in a terminal from the project folder.

**1. Create an environment and install the packages**

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install pandas requests streamlit plotly ipykernel
```

**2. Get the latest matches**

Open `pipeline.ipynb` in VS Code, choose the `.venv` environment as the kernel, and click **Run All**.

**3. Open the dashboard**

```bash
streamlit run app.py
```

It opens in your browser. Press `Ctrl+C` in the terminal to stop it.

## How it works

```text
   OpenLigaDB API
         │
         ▼
 get_match_info.py      download finished matches
         │
         ▼
 get_match_info.csv     one row per match
         │
         ▼
 data_and_stats.py      clean the data, calculate statistics
         │
    ┌────┴─────┐
    ▼          ▼
pipeline     app.py
 .ipynb      dashboard
```

`pipeline.ipynb` runs the whole flow from download to statistics. The dashboard only reads the saved CSV, so **run the notebook whenever you want newer results**.

The rule that keeps the project tidy: **functions live in `.py` files, and the notebook only calls them.**

## Project files

| File | What it does |
|---|---|
| `pipeline.ipynb` | Runs everything in order. Start here. |
| `get_match_info.py` | Downloads matches and saves them to the CSV |
| `data_and_stats.py` | Prepares the data and calculates every statistic |
| `app.py` | The Streamlit dashboard |
| `get_match_info.csv` | The saved matches, created by the notebook |

## The notebook, step by step

| Step | What happens | Good to know |
|---|---|---|
| 1. Setup | Loads the modules and settings | Choose `TEAM` and `OPPONENT` here |
| 2. Fetch | Downloads every matchweek so far | Needs internet |
| 3. Save | Writes the CSV | Replaces the old file, but never with an empty one |
| 4. Prepare | Turns scores such as `"3-1"` into numbers | Start here to work offline, after running step 1 |
| 5. League stats | Table, averages, form and goal timing | |
| 6. Team stats | One team's numbers and a head-to-head | |
| 7. Dashboard | Shows the command to start it | Run it in a terminal |

During step 2, each week is marked:

- `✓ locked`: every match is finished. The week is skipped if you run the cell again before restarting the kernel.
- `⏳ partial`: some matches haven't finished. The week is downloaded again next time.

## The dashboard

| Page | What you can see |
|---|---|
| **League Overview** | Key numbers, standings (overall, home or away), goals per matchweek, goal timing |
| **Team Analysis** | One team's record, recent form, home and away split, streaks |
| **Head-to-Head** | Results between any two teams this season |
| **Matchday View** | All results for a matchweek, biggest wins, comebacks |
| **Standings Race** | Points and league position over time |

## The data

Each row in `get_match_info.csv` is one finished match.

| Column | Meaning | Example |
|---|---|---|
| `matchweek` | Round of the season | `1` |
| `matchID` | Unique match number | `83156` |
| `matchDateTime` | Kick-off date and time | `2026-08-28 20:30:00` |
| `leagueSeason` | Year the season started | `2026` |
| `team1` | Home team | `Bayern` |
| `team2` | Away team | `Stuttgart` |
| `halftime` | Half-time score, home team first | `1-0` |
| `fulltime` | Full-time score, home team first | `5-1` |
| `team1_goal_minutes` | Minutes of the home team's goals | `[21, 55, 57, 82, 92]` |
| `team2_goal_minutes` | Minutes of the away team's goals | `[52]` |

## Statistics you can use

Load the data once, then call any function:

```python
import pandas as pd
import data_and_stats as ds

matches = ds.prepare_data(pd.read_csv("get_match_info.csv"))

ds.league_table(matches)
ds.form_string(matches, "Bayern")
ds.head_to_head(matches, "Bayern", "Stuttgart")
```

| Question | Function |
|---|---|
| Who is top of the league? | `league_table(matches)` |
| Who is best at home? | `league_table(matches, "home")` |
| How is a team doing overall? | `team_stats(matches, team)` |
| How did its last five matches go? | `team_form(matches, team)` |
| What happened between two teams? | `head_to_head(matches, team_a, team_b)` |
| When are goals scored? | `goal_timing_distribution(matches)` |
| Does scoring first help? | `first_goal_advantage(matches)` |
| Who came back to win? | `comeback_wins(matches)` |
| Who is on a streak? | `scoring_streaks(matches)` |
| What were the biggest wins? | `biggest_wins(matches)` |
| How did the title race develop? | `position_by_matchday(matches)` |

Use team names exactly as they appear in the data. `ds.all_teams(matches)` lists them all.

**Abbreviations:** MP matches played · W/D/L won, drawn, lost · GF/GA goals for, against · GD goal difference · Pts points · PPG points per game · CS clean sheets · FTS failed to score · BTTS both teams scored · HT/FT half-time, full-time

## Common changes

**Look at another team:** change `TEAM` and `OPPONENT` in step 1 of the notebook.

**Use another season or league:** change these lines in `get_match_info.py`, restart the notebook kernel, and click **Run All**.

```python
LEAGUE = "bl1"     # OpenLigaDB league code
SEASON = "2026"    # year the season started
```

The download goes up to the league's *current* matchweek, so a past season may come back incomplete. The dashboard title is set separately, as `PAGE_TITLE` in `app.py`.

**Add a statistic:** write the function in `data_and_stats.py`, try it in the notebook, then show it in `app.py`.

## Troubleshooting

| Problem | Try this |
|---|---|
| `ModuleNotFoundError` | Check that the notebook or terminal is using `.venv`, then install the packages again |
| `FileNotFoundError: get_match_info.csv` | Run the notebook first, and start the dashboard from the project folder |
| Dashboard shows old results | Run the notebook, then choose **Clear cache** and **Rerun** in the dashboard menu |
| Step 2 fails | Check your internet connection and try again later. The API may be down |
| `No matches to save` | The download returned no finished matches. Your existing CSV is safe |
| Head-to-head shows no matches | The two teams haven't played each other yet this season |

## Known issues

- **First-half goals are undercounted.** Goals in first-half stoppage time are counted as second-half goals.
- **One goal-timing label is wrong.** Goals after minute 90 can appear as `91-90'`.
- **Downloads have no timeout or retry.** A slow or failing API can stop step 2.
- **There are no automated tests yet.**

## What's next

This project is the base for learning AI engineering by building:

- [ ] Fix the known issues and add tests
- [ ] Chatbot that answers questions about the match data
- [ ] Search across match reports and club news
- [ ] Test set of 50 football questions with checked answers
- [ ] AI agent that uses the statistics functions as tools
- [ ] Public deployment

## Credits

Match data: [OpenLigaDB](https://www.openligadb.de), maintained by its community.
