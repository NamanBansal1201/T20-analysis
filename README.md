# ICC Men's T20 World Cup 2026 — Cricket Analytics Dashboard

An end-to-end analytics project: a Python pipeline that turns ball-by-ball match data into structured datasets, and a four-page Power BI dashboard that uses them to compare players by role and select a balanced **Final XI** — a team built to score 180+ and defend 150.

**Tools:** Python (requests, pandas) · Power BI (DAX) · Data: [Cricsheet](https://cricsheet.org) ball-by-ball JSON

## The question

Picking a T20 XI on raw totals favours whoever played the most matches. This project instead defines roles first — openers, anchors, hitters, a keeper, and bowlers — sets explicit statistical criteria for each role, and selects the best XI that satisfies the balance: **2 openers, 2 anchors, 2 hitters, 4 bowlers, and a flex pick**, with wicketkeeping covered by Samson and Kishan.

## Role criteria

| Role | Criteria |
|---|---|
| Anchor | Batting average 30+ and strike rate 130+ (min. 3 innings) |
| Hitter | Strike rate 150+ and boundary % 50+ (min. 3 innings) |
| Bowler | Low bowling average + low economy (min. 5 wickets) |

Boundary % = share of a batter's runs scored in fours and sixes. It separates genuine power hitters from fast scorers who rely on running.

## Final XI

| # | Player | Team | Role | Key numbers |
|---|---|---|---|---|
| 1 | Sahibzada Farhan | Pakistan | Opener | 383 runs, avg 76.60, SR 160 |
| 2 | SV Samson | India | Opener (wk) | 321 runs, avg 80.25, SR 199 |
| 3 | BJ Bennett | Zimbabwe | Anchor | 292 runs, avg 146.00, SR 135 |
| 4 | T Stubbs | South Africa | Anchor | 134 runs, avg 134.00, SR 137 |
| 5 | JC Archer | England | Hitter | 11 wkts, SR 213 |
| 6 | FH Allen | New Zealand | Hitter | 297 runs, avg 59.40, SR 202 |
| 7 | CV Varun | India | Bowler | 14 wkts, econ 9.26 |
| 8 | JJ Bumrah | India | Bowler | 14 wkts, avg 12.43, econ 6.21 |
| 9 | B Muzarabani | Zimbabwe | Bowler | 13 wkts, avg 14.46, econ 7.89 |
| 10 | AU Rashid | England | Bowler | 13 wkts, avg 19.23, econ 8.15 |
| 11 | Ishan Kishan | India | Flex (wk) | 317 runs, avg 35.22, SR 193 |

India won the tournament; three Indians make the XI, with Bumrah and Varun jointly the tournament's top wicket-takers (14 each).

## Dashboard pages

1. **Tournament overview** — KPI cards (total runs, wickets, balls), top batters and bowlers, and leaderboards with team/stage slicers that filter the whole page.
2. **Anchors vs Hitters** — batting contenders ranked against the role criteria: runs, average, strike rate, boundary %, and 30+ scores.
3. **Bowlers** — bowling contenders ranked by wickets, with average, economy, and bowling strike rate; economy chart ordered lowest-first, since lower is better.
4. **Final XI** — the selected team with roles, batting and bowling numbers side by side.

## Data pipeline

`src/scraper.py` does the full extraction and transformation:

1. Downloads the ICC Men's T20 World Cup ball-by-ball archive from Cricsheet.
2. Filters to the 2025/26 season — **49 matches** (Afghanistan matches are withheld upstream by Cricsheet and excluded).
3. Parses every delivery in every innings, handling cricket's edge cases explicitly:
   - Wides don't count as balls faced; wides and no-balls don't count as legal balls bowled.
   - Byes and leg-byes are not charged to the bowler's runs conceded.
   - Run-outs (and retired hurt/out) are not credited as bowler wickets.
   - Non-striker run-outs are marked on the dismissed player's batting record.
4. Aggregates to per-match batting and bowling summaries and writes four analysis-ready CSVs.

### Outputs (`data/processed/`)

| File | Grain | Contents |
|---|---|---|
| `match_results.csv` | One row per match | Date, venue, teams, toss, winner, margin, player of the match, stage |
| `batting_summary.csv` | One row per batter per match | Runs, balls, 4s, 6s, dismissal, strike rate |
| `bowling_summary.csv` | One row per bowler per match | Overs, runs conceded, wickets, wides/no-balls, dots, economy |
| `player_info.csv` | One row per player | Player and team |

## DAX measures (Power BI)

All headline metrics are measures, not pre-aggregated columns, so they respond correctly to slicers:

- **Batting Average** = total runs ÷ times dismissed
- **Strike Rate** = total runs ÷ balls faced × 100
- **Boundary Pct** = boundary runs ÷ total runs × 100
- **Bowling Average** = runs conceded ÷ wickets
- **Bowling Econ** = runs conceded ÷ overs bowled
- **Bowling SR** = legal balls bowled ÷ wickets

## How to reproduce

```bash
pip install requests pandas
python src/scraper.py        # downloads data and writes data/processed/*.csv
```

Then open `final/transformed_Data.pbix` in Power BI Desktop and refresh, or view `final/final.pdf` for a static export of the four pages.

## Limitations

- Afghanistan's matches are withheld by the data source, so the dataset covers 49 of the tournament's matches and no Afghan players can be selected.
- Role criteria use tournament aggregates only; they don't adjust for opposition strength, pitch conditions, or match situation.
- Small samples (a player with 3 innings) can clear the anchor/hitter thresholds more easily than regulars — the minimum-innings filter mitigates but doesn't eliminate this.

## What I learned

- Parsing ball-by-ball data forces precision about definitions: a wide is a ball bowled but not a ball faced, a leg-bye is a run conceded by the team but not the bowler. Getting these right is the difference between a dashboard and a correct dashboard.
- Measures over columns: defining average/strike-rate/economy as DAX measures keeps every visual consistent under any slicer combination.
- Selection is a constrained-optimisation problem, not a leaderboard: the best XI is not the top 11 players, it's the best combination that covers every role.

---

*Built by Naman Bansal. Data: Cricsheet (cricsheet.org), used under its open licence.*
