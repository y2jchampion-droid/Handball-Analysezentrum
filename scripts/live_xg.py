"""xG/xGOT eines Spiels aus einem Sportradar-Spielverlauf (z. B. live/match.json aus dem privaten Repo).
Regel für das leere Tor: Tore ins leere Tor zählen bei Toren, Würfen und Würfen aufs Tor mit und gehen mit
xG = 0,95 (Treffsicherheit aufs leere Tor) und xGOT = 1,0 ein; für die Torhüterwerte zählen sie nicht.
    python3 scripts/live_xg.py <match.json>"""
import json, sys
from collections import defaultdict
from pathlib import Path
EMPTY_XG = 0.95  # Wurf aufs leere Tor (Annahme, je nach Entfernung nicht immer sicher)
D = Path(__file__).resolve().parent.parent / 'site/data'
m = json.load(open(D / 'main.json')); R = m['xgRates']
sr2 = {v: k for k, v in json.load(open(D / 'timeline-stats.json'))['playerMap'].items()}
pos = {r['player']: r.get('position') for r in m['roster']}
d = json.load(open(sys.argv[1])); tl = d['timeline']
def cat(e, pid):
    if e.get('method') == 'penalty' or e['type'] == 'seven_m_missed': return 'sevenMetre'
    stt = e.get('shot_type'); z = e.get('zone') or ''
    if stt == 'fast_break': return 'fastBreak'
    if stt == 'pivot': return 'pivot'
    if stt == 'breakthrough': return 'rest'
    if z.startswith('wing'): return 'wing'
    pp = pos.get(pid); return 'wing' if pp in ('LW', 'RW') else 'pivot' if pp == 'P' else 'nineMetre'
T = defaultdict(lambda: dict(tore=0, wuerfe=0, aufsTor=0, xg=0.0, xgot=0.0, leeresTor=0))
P = defaultdict(lambda: dict(team=None, tore=0, wuerfe=0, xg=0.0, leeresTor=0))
K = defaultdict(lambda: dict(team=None, paraden=0, gegentore=0, xgot=0.0))
for e in tl:
    t = e['type']; c = e.get('competitor'); ps = e.get('players', [])
    if t == 'score_change':
        who = (e.get('scorer') or {}); gk = next((x for x in ps if x.get('type') == 'goalkeeper'), None); goal, on = 1, True
    elif t in ('shot_saved', 'seven_m_missed', 'shot_off_target', 'shot_blocked'):
        who = e.get('player') or next((x for x in ps if x.get('type') == 'shot'), {}); gk = next((x for x in ps if x.get('type') == 'saved'), None)
        goal, on = 0, t == 'shot_saved' or (t == 'seven_m_missed' and gk is not None)
    else:
        continue
    empty = t == 'score_change' and gk is None
    xg = EMPTY_XG if empty else R[cat(e, sr2.get(who.get('id')))]['conv']
    xgot = (1.0 if empty else R[cat(e, sr2.get(who.get('id')))]['goalOnTarget']) if on else 0.0
    tt = T[c]; tt['tore'] += goal; tt['wuerfe'] += 1; tt['aufsTor'] += on; tt['xg'] += xg; tt['xgot'] += xgot; tt['leeresTor'] += empty
    pp = P[who.get('name', '?')]; pp['team'] = c; pp['tore'] += goal; pp['wuerfe'] += 1; pp['xg'] += xg; pp['leeresTor'] += empty
    if gk and on:
        k = K[gk['name']]; k['team'] = 'away' if c == 'home' else 'home'; k['xgot'] += xgot; k['gegentore'] += goal; k['paraden'] += 1 - goal
st = d['sport_event_status']
out = {'stand': f"{st.get('home_score')}:{st.get('away_score')}", 'status': st.get('match_status'),
       'teams': {c: {k: round(v, 1) for k, v in T[c].items()} for c in ('home', 'away')},
       'spieler': {n: {**{k: round(v, 1) if isinstance(v, float) else v for k, v in p.items()}, 'toreMinusXg': round(p['tore'] - p['xg'], 1)} for n, p in P.items()},
       'torhueter': {n: {**{k: round(v, 1) if isinstance(v, float) else v for k, v in k_.items()}, 'xgVerhindert': round(k_['xgot'] - k_['gegentore'], 1)} for n, k_ in K.items()}}
print(json.dumps(out, ensure_ascii=False, indent=1))
