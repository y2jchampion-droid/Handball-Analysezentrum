"""xG/xGOT eines laufenden oder beendeten Spiels aus einem Sportradar-Spielverlauf (z. B. live/match.json
aus dem privaten Repo). Gleiche Methode wie in der Spielanalyse (scripts/xg_events.py).
    python3 scripts/live_xg.py <match.json>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import xg_events as X

d = json.load(open(sys.argv[1])); g = X.game(d); st = d['sport_event_status']
r1 = lambda v: round(v, 1) if isinstance(v, float) else v
out = {'stand': f"{st.get('home_score')}:{st.get('away_score')}", 'status': st.get('match_status'),
       'teams': {c: {k: r1(v) for k, v in t.items()} for c, t in g['teams'].items()},
       'spieler': {p['name']: {**{k: r1(v) for k, v in p.items()}, 'toreMinusXg': round(p['tore'] - p['xg'], 1)} for p in g['players'].values()},
       'torhueter': {k['name']: {kk: r1(vv) for kk, vv in k.items()} for k in g['keepers'].values()}}
print(json.dumps(out, ensure_ascii=False, indent=1))
