"""Scrape 2026 Men's T20 World Cup (2025/26 season) from Cricsheet.
Skips Afghanistan matches (withheld upstream by Cricsheet).
Outputs CSVs matching codebasics video shape.
"""
import io
import json
import zipfile
from pathlib import Path
from collections import defaultdict
import requests
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RAW = BASE / "data" / "raw"
PROC = BASE / "data" / "processed"
ZIP_URL = "https://cricsheet.org/downloads/icc_mens_t20_world_cup_json.zip"
ZIP_PATH = RAW / "icc_mens_t20_world_cup_json.zip"
SEASON = "2025/26"

RAW.mkdir(parents=True, exist_ok=True)
PROC.mkdir(parents=True, exist_ok=True)

def download():
    if ZIP_PATH.exists() and ZIP_PATH.stat().st_size > 1000:
        print(f"exists: {ZIP_PATH}")
        return
    print(f"downloading {ZIP_URL} ...")
    r = requests.get(ZIP_URL, timeout=120)
    r.raise_for_status()
    ZIP_PATH.write_bytes(r.content)
    print(f"saved {len(r.content)} bytes")

def load_matches():
    z = zipfile.ZipFile(ZIP_PATH)
    out = []
    for n in z.namelist():
        if not n.endswith(".json"):
            continue
        d = json.loads(z.read(n))
        info = d.get("info", {})
        if info.get("season") != SEASON:
            continue
        if info.get("event", {}).get("name") != "ICC Men's T20 World Cup":
            continue
        # skip Afghanistan (also withheld upstream, double-guard)
        teams = info.get("teams", [])
        if "Afghanistan" in teams:
            continue
        d["_file"] = n
        out.append(d)
    print(f"kept {len(out)} matches for {SEASON} (no AFG)")
    return out

def parse(matches):
    batting_rows, bowling_rows, match_rows = [], [], []
    player_teams = {}  # name -> team

    for d in matches:
        info = d["info"]
        match_id = d["_file"].replace(".json", "")
        teams = info.get("teams", [])
        dates = info.get("dates", [""])[0]
        venue = info.get("venue", "")
        city = info.get("city", "")
        toss = info.get("toss", {})
        outcome = info.get("outcome", {})
        by = outcome.get("by", {})
        event = info.get("event", {})
        pom = ",".join(info.get("player_of_match", []))

        for t in teams:
            for p in info.get("players", {}).get(t, []):
                player_teams.setdefault(p, t)

        match_rows.append({
            "match_id": match_id,
            "date": dates,
            "venue": venue,
            "city": city,
            "team1": teams[0] if len(teams) > 0 else "",
            "team2": teams[1] if len(teams) > 1 else "",
            "toss_winner": toss.get("winner", ""),
            "toss_decision": toss.get("decision", ""),
            "winner": outcome.get("winner", outcome.get("result", "")),
            "win_by_runs": by.get("runs", 0),
            "win_by_wickets": by.get("wickets", 0),
            "player_of_match": pom,
            "stage": event.get("group", "") or event.get("stage", ""),
            "match_number": event.get("match_number", ""),
            "match": f"{teams[0]} Vs {teams[1]}" if len(teams) == 2 else match_id,
        })

        # per-match accumulators
        bat = defaultdict(lambda: {"runs": 0, "balls": 0, "fours": 0, "sixes": 0,
                                   "out": "", "kind": "", "team": ""})
        bowl = defaultdict(lambda: {"balls_legal": 0, "balls_total": 0, "runs": 0,
                                    "wickets": 0, "wides": 0, "noballs": 0,
                                    "dots": 0, "fours": 0, "sixes": 0, "team": ""})

        for inn in d.get("innings", []):
            bat_team = inn.get("team", "")
            # bowling team = other team
            bowl_team = [t for t in teams if t != bat_team]
            bowl_team = bowl_team[0] if bowl_team else ""
            for ov in inn.get("overs", []):
                for dl in ov.get("deliveries", []):
                    batter = dl.get("batter", "")
                    bowler = dl.get("bowler", "")
                    runs = dl.get("runs", {})
                    r_bat = runs.get("batter", 0)
                    r_total = runs.get("total", 0)
                    extras = dl.get("extras", {})
                    # extras may be dict like {"wides":1} or {"legbyes":1}
                    is_wide = "wides" in extras
                    is_noball = "noballs" in extras
                    is_legbye = "legbyes" in extras
                    is_bye = "byes" in extras

                    b = bat[(bat_team, batter)]
                    b["team"] = bat_team
                    b["runs"] += r_bat
                    if not is_wide:
                        b["balls"] += 1
                    if r_bat == 4:
                        b["fours"] += 1
                    if r_bat == 6:
                        b["sixes"] += 1

                    for w in dl.get("wickets", []):
                        out_name = w.get("player_out", "")
                        # mark dismissal on batter row (also handles run-outs of non-striker approx)
                        key = (bat_team, out_name)
                        if key not in bat:
                            bat[key]["team"] = bat_team
                        bat[key]["out"] = out_name
                        bat[key]["kind"] = w.get("kind", "")

                    bo = bowl[(bowl_team, bowler)]
                    bo["team"] = bowl_team
                    bo["balls_total"] += 1
                    if not is_wide and not is_noball:
                        bo["balls_legal"] += 1
                    # bowler concedes everything except byes/legbyes
                    conceded = r_total
                    if is_legbye:
                        conceded -= extras.get("legbyes", 0)
                    if is_bye:
                        conceded -= extras.get("byes", 0)
                    bo["runs"] += conceded
                    if is_wide:
                        bo["wides"] += extras.get("wides", 1)
                    if is_noball:
                        bo["noballs"] += 1
                    if r_total == 0:
                        bo["dots"] += 1
                    if r_bat == 4:
                        bo["fours"] += 1
                    if r_bat == 6:
                        bo["sixes"] += 1
                    # bowler wickets exclude run-outs
                    for w in dl.get("wickets", []):
                        kind = (w.get("kind") or "").lower()
                        if kind not in ("run out", "retired hurt", "obstructing the field", "retired out"):
                            # credit only if bowler involved; cricsheet wickets belong to this delivery bowler
                            bo["wickets"] += 1

        match_label = f"{teams[0]} Vs {teams[1]}" if len(teams) == 2 else match_id
        for (team, batter), v in bat.items():
            dismissed = "out" if v["out"] else "not_out"
            batting_rows.append({
                "match_id": match_id, "match": match_label, "team": team,
                "batter": batter, "runs": v["runs"], "balls": v["balls"],
                "fours": v["fours"], "sixes": v["sixes"],
                "out_not_out": dismissed, "dismissal_kind": v["kind"],
                "sr": round(v["runs"] / v["balls"] * 100, 2) if v["balls"] else 0,
            })
        for (team, bowler), v in bowl.items():
            legal = v["balls_legal"]
            overs = legal // 6 + (legal % 6) / 10
            econ = round(v["runs"] / (legal / 6), 2) if legal else 0
            bowling_rows.append({
                "match_id": match_id, "match": match_label, "team": team,
                "bowler": bowler, "overs": overs, "balls": legal,
                "runs_conceded": v["runs"], "wickets": v["wickets"],
                "wides": v["wides"], "noballs": v["noballs"],
                "dots": v["dots"], "fours_conceded": v["fours"],
                "sixes_conceded": v["sixes"], "economy": econ,
            })

    batting = pd.DataFrame(batting_rows)
    bowling = pd.DataFrame(bowling_rows)
    matches_df = pd.DataFrame(match_rows).sort_values("date")
    players = pd.DataFrame(
        [{"player": k, "team": v} for k, v in sorted(player_teams.items())]
    )
    return matches_df, batting, bowling, players

def main():
    download()
    matches = load_matches()
    m, bat, bowl, players = parse(matches)
    m.to_csv(PROC / "match_results.csv", index=False)
    bat.to_csv(PROC / "batting_summary.csv", index=False)
    bowl.to_csv(PROC / "bowling_summary.csv", index=False)
    players.to_csv(PROC / "player_info.csv", index=False)
    print(f"wrote: match_results {m.shape}, batting {bat.shape}, bowling {bowl.shape}, players {players.shape}")
    print(f"matches: {m['match'].tolist()[:3]} ... total {len(m)}")

if __name__ == "__main__":
    main()
