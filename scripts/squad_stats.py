"""Kader und Einsatzzeit je Spiel aus den HBL-Spielberichten (data/hist-embed/<saison>.json.gz).

Schreibt site/data/squad.json: je Team|Spieler die Spiele im Kader, die Spiele mit Einsatzzeit und die Minuten.
Je Spieler auch die letzten 8 Teamspiele (Minuten, -1 = nicht im Kader). Spieler, die verletzt oder aus anderen Gründen nicht im Spielberichtsbogen stehen, zählen in diesen Spielen nicht mit.
Aufruf: python scripts/squad_stats.py [saison]  (Standard 2026-27)
"""
import gzip, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
season = sys.argv[1] if len(sys.argv) > 1 else '2026-27'
f = ROOT / 'data' / 'hist-embed' / f'{season}.json.gz'
d = json.loads(gzip.decompress(f.read_bytes())) if f.exists() else {}
def mins(v):
    m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?$', v or '')
    return 0.0 if not m else int(m[1] or 0) * 60 + int(m[2] or 0) + float(m[3] or 0) / 60
players, teams = {}, {}
# Reihenfolge der Spiele je Team (für Verfügbarkeit und Spielzeit-Trend)
mm = json.loads((ROOT / 'site' / 'data' / 'main.json').read_text(encoding='utf-8')) if season == '2026-27' else {'matches': []}
kick = {x['spiel_id']: x.get('anwurf_utc') or '' for x in mm['matches']}
order = sorted(d, key=lambda f: kick.get(f, ''))
team_games = {}
for fid in order:
    m = d[fid]
    if m.get('players'):
        for t in (m['home'], m['away']): team_games.setdefault(t, []).append(fid)
LAST = 8
for fid, m in d.items():
    if not m.get('players'):
        continue
    ids = {'home': m['home'], 'away': m['away']}
    for s in ids.values():
        teams[s] = teams.get(s, 0) + 1
    for pid, p in m['players'].items():
        t = ids.get(p.get('s'))
        if not t:
            continue
        r = players.setdefault(f'{t}|{pid}', {'squad': 0, 'apps': 0, 'min': 0.0})
        mn = mins(p['st'].get('timeOnPlayingField'))
        r['squad'] += 1; r['min'] += mn
        if mn > 0:
            r['apps'] += 1
per_game = {}
for fid, m in d.items():
    ids = {'home': m['home'], 'away': m['away']}
    for pid, p in (m.get('players') or {}).items():
        t = ids.get(p.get('s'))
        if t: per_game[(fid, t, pid)] = round(mins(p['st'].get('timeOnPlayingField')))
for key, r in players.items():
    t, pid = key.split('|')
    r['last'] = [per_game.get((fid, t, pid), -1) for fid in team_games.get(t, [])[-LAST:]]  # -1 = nicht im Kader, älteste zuerst
for r in players.values():
    r['min'] = round(r['min'], 1)
out = {'season': season, 'games': len(d), 'teamGames': teams, 'players': players}
(ROOT / 'site' / 'data' / 'squad.json').write_text(json.dumps(out, separators=(',', ':')), encoding='utf-8')
print(f'squad: Spiele {len(d)}, Spieler {len(players)}')
