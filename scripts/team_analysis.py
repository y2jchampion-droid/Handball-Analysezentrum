"""Teamanalyse für das Teamprofil: Zeitraumvergleich, Wurfbild, Torverteilung, Spielphasen und Vorlagennetz der Gegentore.

Quelle: HBL-Spielberichte (data/hist-embed/<saison>.json.gz) der letzten drei Spielzeiten.
Trainerwechsel aus config.json ("trainerwechsel": {Team-ID: [[Datum, Name], ...]}) teilen eine Saison in Abschnitte.
Schreibt site/data/team-analysis.json. Alle Werte sind Teamwerte pro Spiel oder Anteile, mit Ligarang im selben Zeitraum.
"""
import gzip, json, collections, statistics as S
from pathlib import Path
R = Path(__file__).resolve().parent.parent
SEASONS = ['2024-25', '2025-26', '2026-27']
cfg = json.loads((R / 'config.json').read_text(encoding='utf-8'))
TW = cfg.get('trainerwechsel', {})
CAT = ['sixMetre', 'nineMetre', 'backCourt', 'wing', 'pivot', 'fastBreak', 'sevenMetre']
FIELD = CAT[:-1]

def load(season):
    f = R / 'data' / 'hist-embed' / f'{season}.json.gz'
    if not f.exists(): return {}, {}, {}
    d = json.loads(gzip.decompress(f.read_bytes()))
    hf = R / 'site' / 'data' / 'history' / f'{season}.json'
    if hf.exists():
        H = json.loads(hf.read_text(encoding='utf-8')); ms = {x['spiel_id']: x['datum_utc'][:10] for x in H['matches']}
        pos = {(r['team'], r['player']): r['position'] for r in H['roster']}
    else:
        M = json.loads((R / 'site' / 'data' / 'main.json').read_text(encoding='utf-8'))
        ms = {x['spiel_id']: x['anwurf_utc'][:10] for x in M['matches'] if x.get('anwurf_utc')}
        pos = {(r['team'], r['player']): r['position'] for r in M['roster']}
        for o in __import__('role_overrides').load(): pos[(o['team'], o['player'])] = o['position']
    return d, ms, pos

def label(season): return season[:4] + '/' + season[-2:]
def period(season, date, team):
    lab = label(season)
    ch = [c for c in TW.get(team, []) if c[0][:4] in (season[:4], '20' + season[-2:]) and label(season) == lab]
    ch = [c for c in ch if f'{season[:4]}-07-01' <= c[0] <= f'20{season[-2:]}-06-30']
    if not ch: return lab
    c = ch[-1]
    return f'{lab} vor {c[1]}' if date < c[0] else f'{lab} {c[1]}'

def num(v):
    if isinstance(v, str) and '/' in v:
        a, b = v.split('/'); return int(a), int(b)
    return None

import sys; sys.path.insert(0, str(Path(__file__).resolve().parent))
rows = []; net = collections.defaultdict(collections.Counter); scorer = collections.defaultdict(collections.Counter); names = {}
for season in SEASONS:
    d, ms, pos = load(season)
    for fid, m in d.items():
        date = ms.get(fid)
        if not date or m.get('hs') is None or not m.get('players'): continue
        ids = {'home': m['home'], 'away': m['away']}; side_of = {m['home']: 'home', m['away']: 'away'}
        T = {s: collections.Counter() for s in ids}
        for pid, p in m['players'].items():
            s = p['s']; t = T.get(s)
            if t is None: continue
            for k, v in p['st'].items():
                x = num(v)
                if x: t[k.split(':')[0]] += x[0]; t[k.split(':')[1]] += x[1]
                elif isinstance(v, (int, float)) and not k.endswith('Accuracy'): t[k] += v
            if p['g'] == 'Torhüter':
                t['gkSaved'] += p['st'].get('goalKeeperShotsSaved', 0) or 0; t['gkGA'] += p['st'].get('goalKeeperGoalsAgainst', 0) or 0
            g = num(p['st'].get('goalsScored:shots'))
            names[pid] = p['n']
            if g and g[0]: scorer[(season, date, ids[s])][pid] += g[0]
        ev = m['ev']; posg = {s: collections.Counter() for s in ids}; ast = {s: collections.Counter() for s in ids}; ph = {s: [0] * 6 for s in ids}
        for i, e in enumerate(ev):
            if e.get('type') == 'goal' and e.get('ok') and e.get('team') in side_of:
                s = side_of[e['team']]; ps = pos.get((e['team'], e.get('pid')), '?'); posg[s][ps] += 1
                if e.get('t') is not None: ph[s][min(5, e['t'] // 600)] += 1
                nx = ev[i + 1] if i + 1 < len(ev) else None
                if nx and nx.get('type') == 'assist' and nx.get('team') == e['team'] and nx.get('t') == e.get('t'):
                    ast[s][(pos.get((e['team'], nx.get('pid')), '?'), ps)] += 1
        for s, o in (('home', 'away'), ('away', 'home')):
            tid = ids[s]; t = T[s]; u = T[o]
            gf, ga = (int(m['hs']), int(m['as'])) if s == 'home' else (int(m['as']), int(m['hs']))
            per = period(season, date, tid)
            r = dict(season=season, per=per, date=date, team=tid, home=s == 'home', gf=gf, ga=ga, pts=2 if gf > ga else 1 if gf == ga else 0,
                     shots=t['shots'], goals=t['goalsScored'], tf=t['technicalFaults'], st=t['steals'], bl=t['blocks'], su=t['twoMinuteSuspensions'],
                     sv=t['gkSaved'], svga=t['gkGA'], oshots=u['shots'], ogoals=u['goalsScored'], otf=u['technicalFaults'], astn=sum(ast[s].values()),
                     **{f'g_{c}': t[c + 'GoalsScored'] for c in CAT}, **{f's_{c}': t[c + 'Shots'] for c in CAT},
                     **{f'og_{c}': u[c + 'GoalsScored'] for c in CAT}, **{f'os_{c}': u[c + 'Shots'] for c in CAT},
                     **{f'opg_{k}': v for k, v in posg[o].items()}, ph=ph[s], oph=ph[o])
            rows.append(r)
            r['gaNet'] = {f'{a}>{b}': v for (a, b), v in ast[o].items()}

LAB = {'sixMetre': 'Torraumlinie', 'nineMetre': 'Distanz 9 m', 'backCourt': 'Distanz Rückraum', 'wing': 'Außen', 'pivot': 'Kreis', 'fastBreak': 'Gegenstoß'}
def agg(rs):
    n = len(rs); s = lambda k: sum(float(r.get(k, 0) or 0) for r in rs)
    fg = sum(s('g_' + c) for c in FIELD) or 1; ofg = sum(s('og_' + c) for c in FIELD) or 1
    f = {'games': n, 'pts': s('pts') / n, 'gf': s('gf') / n, 'ga': s('ga') / n, 'diff': (s('gf') - s('ga')) / n,
         'q': 100 * s('goals') / max(1, s('shots')), 'oq': 100 * s('ogoals') / max(1, s('oshots')), 'svq': 100 * s('sv') / max(1, s('sv') + s('svga')),
         'tf': s('tf') / n, 'st': s('st') / n, 'bl': s('bl') / n, 'su': s('su') / n, 'otf': s('otf') / n,
         'fb': s('g_fastBreak') / n, 'ofb': s('og_fastBreak') / n, 'm7': s('g_sevenMetre') / n, 'm7q': 100 * s('g_sevenMetre') / max(1, s('s_sevenMetre')), 'om7': s('os_sevenMetre') / n,
         'astShare': 100 * s('astn') / max(1, s('gf'))}
    for c in FIELD:
        f['sh_' + c] = 100 * s('g_' + c) / fg; f['q_' + c] = 100 * s('g_' + c) / max(1, s('s_' + c))
        f['osh_' + c] = 100 * s('og_' + c) / ofg; f['oq_' + c] = 100 * s('og_' + c) / max(1, s('os_' + c))
    ga = s('ga') or 1
    for p in ['LW', 'LB', 'CB', 'RB', 'RW', 'P']: f['gav_' + p] = 100 * s('opg_' + p) / ga
    for k in range(6): f[f'ph{k}'] = sum(r['ph'][k] - r['oph'][k] for r in rs) / n
    close = [r for r in rs if abs(r['gf'] - r['ga']) <= 2]; f['closePts'] = sum(r['pts'] for r in close) / len(close) if close else None; f['closeN'] = len(close)
    return f

M = json.loads((R / 'site' / 'data' / 'main.json').read_text(encoding='utf-8'))
current = {t['id'] for t in M['teams']}
by = collections.defaultdict(list)
for r in rows: by[(r['per'], r['team'])].append(r)
# Ligarang: jeder Zeitraum gegen alle Teams im selben Datumsbereich (gleiche Spiele)
out = {'stand': M['meta'].get('abruf_utc', '')[:10], 'teams': {}}
for team in sorted(current):
    pers = sorted({p for (p, t) in by if t == team}, key=lambda p: min(r['date'] for r in by[(p, team)]))
    res = []
    for p in pers:
        rs = by[(p, team)]; d0, d1 = min(r['date'] for r in rs), max(r['date'] for r in rs); season = rs[0]['season']
        lg = collections.defaultdict(list)
        for r in rows:
            if r['season'] == season and d0 <= r['date'] <= d1: lg[r['team']].append(r)
        A = {t: agg(v) for t, v in lg.items() if len(v) >= max(3, len(rs) // 2)}
        me = agg(rs); keys = [k for k, v in me.items() if v is not None and k not in ('games', 'closeN')]
        avg = {k: S.mean(a[k] for a in A.values() if a.get(k) is not None) for k in keys}
        rk = {k: 1 + sum(1 for a in A.values() if a.get(k) is not None and a[k] > me[k] + 1e-9) for k in keys}
        # Vorlagennetz der Gegentore, pro Spiel, mit Ligaschnitt (gleiche Spiele wie der Ligarang)
        POS6 = {'LW', 'LB', 'CB', 'RB', 'RW', 'P'}
        own = collections.Counter(); lgn = collections.Counter(); ng = 0
        for r in rs: own.update(r['gaNet'])
        for t, v in lg.items():
            ng += len(v)
            for r in v: lgn.update(r['gaNet'])
        edges = sorted([[*k.split('>'), round(c / len(rs), 2), round(lgn[k] / max(1, ng), 2)] for k, c in own.items() if set(k.split('>')) <= POS6], key=lambda e: -e[2])[:12]
        sc = collections.Counter()
        for r in rs: sc.update(scorer.get((r['season'], r['date'], team), {}))
        tot = sum(sc.values()) or 1
        top = [[names.get(k, '?').replace('  ', ' '), v, round(100 * v / tot, 1)] for k, v in sc.most_common(6)]
        res.append({'label': p, 'von': d0, 'bis': d1, 'games': len(rs), 'n': len(A), 'v': {k: round(me[k], 2) for k in keys}, 'lg': {k: round(avg[k], 2) for k in keys}, 'rk': rk,
                    'assistGA': round(sum(own.values()) / len(rs), 2), 'assistGAlg': round(sum(lgn.values()) / max(1, ng), 2), 'edges': edges, 'scorers': top})
    out['teams'][team] = res
(R / 'site' / 'data' / 'team-analysis.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print('Teamanalyse:', len(out['teams']), 'Teams', sum(len(v) for v in out['teams'].values()), 'Zeiträume')
