# Datenstand: veröffentlichter Projektstand f4d3bab vom 02.12.2026 (1. HBL, 124 Timelines).
# Aufruf: python 03_timeline_kennzahlen.py reports.zip --data-dir public/data
# Eingabe: alle geschlossenen Timelines, main.json und assist-network.json.
# directTurnoverGoals: Gegentor nach eigenem technischem Fehler innerhalb 0..15 Sekunden,
# belastet Fehlerteam und identifizierten Verursacher. Teammetrik je Spiel; byGame ist eine Anzahl.
# Angriffsdauer: ab eigenem Steal oder gegnerischem Tor bis zum eigenen Terminalereignis,
# sofern die Ereigniskette den Start erhalten hat. Zustandswechsel und Halbzeitgrenzen siehe process_game.
# timeout.unknown = total - known. Kein fixes Zeitfenster. HPI und Crunch sind nach Spieltagen
# gewichtete Saisonmittel aus main.json. Offizielle Wurfquoten kommen unverändert aus main.team.
"""Build public/data/timeline-stats.json: python model/build_timeline_stats.py TIMELINES.zip"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from zipfile import ZipFile

DATA = Path(__file__).resolve().parents[1] / "public/data"
FAULTS = {"technical_ball_fault", "technical_rule_fault"}
SHOTS = {"score_change", "shot_saved", "shot_off_target", "shot_blocked", "seven_m_missed"}
TERMINALS = SHOTS | FAULTS
SIDES = ("home", "away")


def quotient(numerator, denominator, factor=1):
    return round(factor * numerator / denominator, 4) if denominator else None


def bins():
    return [0] * 6


def team_record(name):
    return dict(name=name, games=0, metrics={}, timeout=dict(goals=0, known=0, unknown=0, total=0),
                postSave=dict(goalsFor=0, goalsAgainst=0, unresolved=0, total=0),
                attack=dict(seconds=0, count=0), phaseGoals=bins(), phaseAgainst=bins(), duels={})


def player_record(name, team):
    return dict(name=name, team=team, games=0, penaltiesWon=0, directTurnoverGoals=0,
                errors=0, phaseGoals=bins(), phaseAssists=bins(), phaseShots=bins(), phaseSaves=bins(), goalkeeper=False, goalTypes={},
                duels={}, asKeeper={}, byGame={})


def clock(event):
    value = event.get("match_clock")
    if value:
        minutes, seconds = map(int, value.split(":"))
        return minutes * 60 + seconds
    return None


def goal_type(event):
    if event.get("method") == "penalty":
        return "seven"
    kind = {"fast_break": "fast", "pivot": "pivot", "breakthrough": "breakthrough",
            "direct_free_throw": "free"}.get(event.get("shot_type"))
    if kind:
        return kind
    zone = event.get("zone", "")
    for prefix, key in (("wing_", "wing"), ("nine_meter", "nine"), ("six_meter", "six"), ("back_court", "back")):
        if zone.startswith(prefix):
            return key
    return "unknown"


def increment_duel(matrix, opponent, outcome):
    matrix.setdefault(opponent, {"saves": 0, "goals": 0})[outcome] += 1


def halves(timeline):
    group = []
    for e in timeline:
        if e["type"] in {"break_start", "match_ended", "period_start"}:
            if group:
                yield group
            group = []
        else:
            group.append(e)
    if group:
        yield group


def process_game(game, teams, players, totals, breakthroughs, shot_zones):
    event = game["sport_event"]
    game_id = event["id"]
    ids = {t["qualifier"]: t["id"] for t in event["competitors"]}
    rivals = {"home": "away", "away": "home"}
    snapshots = {s["qualifier"]: s for s in game["statistics"]["totals"]["competitors"]}
    game_players = set()
    breakthrough_players = set()
    round_key = str(event["sport_event_context"].get("round", {}).get("number", ""))

    def breakthrough_counts(records, key):
        buckets = records.setdefault(key, {})
        return [buckets.setdefault(bucket, {"goals": 0, "attempts": 0, "games": 0})
                for bucket in ("season", round_key) if bucket]


    def find_player(ref, side):
        pid = (ref or {}).get("id")
        if not pid:
            return None
        if pid not in players:
            players[pid] = player_record(ref.get("name", pid), ids[side])
        p = players[pid]
        player_key = f"{ids[side]}|{pid}"
        if player_key not in breakthrough_players:
            breakthrough_players.add(player_key)
            for count in breakthrough_counts(breakthroughs["players"], player_key):
                count["games"] += 1
        if pid not in game_players:
            p["games"] += 1
            game_players.add(pid)
            p["byGame"][game_id] = dict(penaltiesWon=0, directTurnoverGoals=0)
        return p

    for t in event["competitors"]:
        side, tid = t["qualifier"], t["id"]
        if tid not in teams:
            teams[tid] = team_record(t["name"])
        teams[tid]["games"] += 1
        for count in breakthrough_counts(breakthroughs["teams"], tid):
            count["games"] += 1
        stat = snapshots[side]
        totals[tid].update(stat["statistics"])
        totals[tid]["score"] += game["sport_event_status"][side + "_score"]
        totals[tid]["against"] += game["sport_event_status"][rivals[side] + "_score"]
        for p in stat.get("players", []):
            record = find_player(p, side)
            if record and p.get("statistics", {}).get("goalkeeper_minutes_played"):
                record["goalkeeper"] = True

    for half in halves(game["timeline"]):
        pending_saves = Counter()
        timeout = None
        previous_fault = None
        attack_start = None
        for e in half:
            kind, side = e["type"], e.get("competitor")
            if side not in ids:
                continue
            tid, other = ids[side], rivals[side]
            team = teams[tid]
            time = clock(e)
            phase = min(5, max(0, (time - 1) // 600)) if time is not None else None
            if kind == "timeout":
                team["timeout"]["total"] += 1
                timeout = side
                continue
            if kind == "seven_m_awarded":
                p = find_player(e.get("player"), side)
                if p:
                    p["penaltiesWon"] += 1
                    p["byGame"][game_id]["penaltiesWon"] += 1
                continue
            if kind == "steal":
                if previous_fault and previous_fault[0] == side:
                    previous_fault = None
                attack_start = (side, time)
                if timeout == other:
                    teams[ids[timeout]]["timeout"]["known"] += 1
                    timeout = None
                continue
            if kind not in TERMINALS:
                continue
            goal = kind == "score_change"
            ref = e.get("scorer") if goal else e.get("player")
            p = find_player(ref, side)
            if timeout is not None:
                if timeout == side:
                    team["timeout"]["known"] += 1
                    team["timeout"]["goals"] += goal
                timeout = None
            if attack_start and attack_start[0] == side and time is not None and attack_start[1] is not None:
                duration = time - attack_start[1]
                if duration >= 0:
                    team["attack"]["count"] += 1
                    team["attack"]["seconds"] += duration
            attack_start = (other, time) if goal else None
            if goal and previous_fault and previous_fault[0] == other and time is not None:
                _, fault_time, fault_player = previous_fault
                if fault_time is not None and 0 <= time - fault_time <= 15:
                    totals[ids[other]]["direct"] += 1
                    if fault_player:
                        fault_player["directTurnoverGoals"] += 1
                        fault_player["byGame"][game_id]["directTurnoverGoals"] += 1
            previous_fault = (side, time, p) if kind in FAULTS else None
            if kind in FAULTS and p:
                p["errors"] += 1
            if kind in SHOTS and kind != "seven_m_missed" and e.get("shot_type") == "breakthrough" and e.get("method") != "penalty":
                counts = breakthrough_counts(breakthroughs["teams"], tid)
                if p:
                    counts += breakthrough_counts(breakthroughs["players"], f"{tid}|{ref['id']}")
                for count in counts:
                    count["attempts"] += 1
                    count["goals"] += goal
            if kind in SHOTS and p:
                zone = "seven" if e.get("method") == "penalty" or kind == "seven_m_missed" else e.get("zone") or "unknown"
                counts = shot_zones[f"{tid}|{ref['id']}"].setdefault(zone, {"shots": 0, "goals": 0})
                counts["shots"] += 1
                counts["goals"] += goal
            if kind in SHOTS and p and phase is not None:
                p["phaseShots"][phase] += 1
            if kind == "seven_m_missed":
                totals[tid]["sevenMissed"] += 1
            roles = {r.get("type"): r for r in e.get("players", [])}
            keeper = roles.get("goalkeeper" if goal else "saved")
            if kind == "shot_saved" or "saved" in roles:
                pending_saves[other] += 1
                teams[ids[other]]["postSave"]["total"] += 1
            k = find_player(keeper, other)
            if k:
                k["goalkeeper"] = True
                if not goal and phase is not None:
                    k["phaseSaves"][phase] += 1
            if k and p:
                outcome = "goals" if goal else "saves"
                increment_duel(teams[ids[other]]["duels"].setdefault(keeper["id"], {}), ref["id"], outcome)
                increment_duel(p["duels"], keeper["id"], outcome)
                increment_duel(k["asKeeper"], ref["id"], outcome)
            if not goal:
                continue
            for save_side, count in pending_saves.items():
                key = "goalsFor" if save_side == side else "goalsAgainst"
                teams[ids[save_side]]["postSave"][key] += count
            pending_saves.clear()
            if p:
                label = goal_type(e)
                p["goalTypes"][label] = p["goalTypes"].get(label, 0) + 1
            if phase is not None:
                team["phaseGoals"][phase] += 1
                teams[ids[other]]["phaseAgainst"][phase] += 1
                if p:
                    p["phaseGoals"][phase] += 1
                for assist in e.get("assists", []):
                    a = find_player(assist, side)
                    if a:
                        a["phaseAssists"][phase] += 1
        for save_side, count in pending_saves.items():
            teams[ids[save_side]]["postSave"]["unresolved"] += count


def build(zip_path, data_dir):
    with ZipFile(zip_path) as archive:
        docs = [json.loads(archive.read(path)) for path in archive.namelist()
                if Path(path).suffix == ".json" and "__MACOSX" not in Path(path).parts and not Path(path).name.startswith(".")]
    main = json.loads((data_dir / "main.json").read_text())
    net = json.loads((data_dir / "assist-network.json").read_text())
    return build_from(docs, main, net)


def build_from(docs, main, net):
    """Originalberechnung, direkt mit geladenen Spielberichten (für den täglichen Generator)."""
    teams, players, totals = {}, {}, defaultdict(Counter)
    breakthroughs = {"teams": {}, "players": {}}
    shot_zones = defaultdict(dict)
    player_map = dict(net["playerMap"])
    games = {}
    for doc in docs:
        if doc.get("sport_event_status", {}).get("status") == "closed" and doc.get("timeline"):
            games[doc["sport_event"]["id"]] = doc
    for doc in sorted(games.values(), key=lambda d: d["sport_event"]["start_time"]):
        process_game(doc, teams, players, totals, breakthroughs, shot_zones)
    averages = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for source, section, days_key in (("hpi", "index", "matchdays"), ("crunch", "crunchtime", "index_matchdays")):
        for row in main[source]:
            tid = net["teamMap"].get(row["team"]["dc_id"])
            if row.get("sr_id") and row.get("dc_id"):
                player_map.setdefault(row["dc_id"], f"sr:player:{row['sr_id']}")
            stats = row.get(section, {})
            weight = stats.get(days_key) or 0
            if stats.get("avg") is not None and weight:
                values = averages[tid][source]
                values[0] += stats["avg"] * weight
                values[1] += weight
    official = {net["teamMap"].get(row["team"]): row["stats"] for row in main["team"]}
    counts = {"goals": "score", "conceded": "against", "assists": "assists", "sevenGoals": "seven_m_goals",
              "blocks": "blocks", "steals": "steals", "errors": "technical_fouls", "directTurnoverGoals": "direct",
              "suspensions": "suspensions", "yellow": "yellow_cards", "red": "red_cards"}
    for tid, team in teams.items():
        t, m, o = totals[tid], team["metrics"], official.get(tid, {})
        team["officialGames"] = o.get("games")
        for key, field in counts.items():
            m[key] = quotient(t[field], team["games"])
        for key, field in (("wing", "wing"), ("nine", "nineMetre"), ("pivot", "pivot"), ("fast", "fastBreak")):
            goals = o.get(field + "GoalsScored")
            m[key + "Goals"] = quotient(goals, o.get("games")) if goals is not None else None
            m[key + "Pct"] = o.get(field + "ShootingAccuracy")
        breakthrough = breakthroughs["teams"][tid]["season"]
        m["breakthroughGoals"] = quotient(breakthrough["goals"], breakthrough["games"])
        m["breakthroughPct"] = quotient(breakthrough["goals"], breakthrough["attempts"], 100)
        m["shootPct"] = quotient(t["goals_scored"], t["shots"], 100)
        m["savePct"] = quotient(t["saves"], t["saves"] + t["goals_conceded"], 100)
        m["sevenPct"] = quotient(t["seven_m_goals"], t["seven_m_goals"] + t["sevenMissed"], 100)
        timeout = team["timeout"]
        timeout["unknown"] = timeout["total"] - timeout["known"]
        m["timeoutPct"] = quotient(timeout["goals"], timeout["known"], 100)
        m["attackSeconds"] = quotient(team["attack"]["seconds"], team["attack"]["count"])
        for key in ("crunch", "hpi"):
            m[key] = quotient(*averages[tid][key])
    return dict(games=len(games), latest=max(d["sport_event"]["start_time"] for d in games.values()),
                officialDate=main["meta"]["abruf_utc"], teamMap=net["teamMap"], playerMap=player_map,
                teams=teams, players=players, breakthroughs=breakthroughs, shotZones=shot_zones,
                reportMatches={f"{m['home']}|{m['away']}": key for key, m in net["game_coverage"].items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    args = parser.parse_args()
    dataset = build(args.zip, args.data_dir)
    (args.data_dir / "timeline-stats.json").write_text(json.dumps(dataset, ensure_ascii=False, separators=(",", ":")))
