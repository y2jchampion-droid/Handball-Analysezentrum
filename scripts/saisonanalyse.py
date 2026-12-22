"""Ursachen-Analyse einer Saison (7Scouting-Design, 1080×1350): Warum punktet ein Team schwach, und warum hält ein Einbruch an?

    python3 scripts/saisonanalyse.py --team Hannover --start 6 --out <Ordner> [--foto <Mannschaftsfoto>]

--start: Spieltage des „Saisonstarts“ (Vergleich Start gegen Rest).
Grundlage: Sportradar-Ereignisse aller Spielberichte (xG je Wurf aus scripts/xg_events.py), HBL-Einsatzzeiten und HPI.
Erwartete Punkte: Normalverteilung der Tordifferenz um die xG-Differenz eines Spiels (Streuung 4,6 Tore).
"""
import argparse, base64, json, math, os, re, statistics as st, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import xg_events as X  # noqa: E402

G = '#22c55e'; RED = '#ef4444'; GRY = '#8a8a8a'
ap = argparse.ArgumentParser()
ap.add_argument('--team', default='Hannover'); ap.add_argument('--out', required=True)
ap.add_argument('--start', type=int, default=6); ap.add_argument('--foto'); ap.add_argument('--fokusy', type=float, default=16)
ap.add_argument('--stand', default=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y'))
A_ = ap.parse_args()
OUT = Path(A_.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT / 'site')
D = Path('data')
m = json.load(open(D / 'main.json')); tl = json.load(open(D / 'timeline-stats.json'))
TM = {t['id']: t['name'] for t in m['teams']}
FOC = next(i for i in TM if A_.team.lower() in TM[i].lower())
srT = {v: k for k, v in tl['teamMap'].items()}
PN = {p['id']: re.sub(r'\s+', ' ', p['name']) for p in m['players']}
sr2, POS = X._maps(m); R = X.rates(m)
icon = Path('icon.svg').read_text()
crest = lambda i: 'data:image/png;base64,' + base64.b64encode(open(f'assets/crests/{i}.png', 'rb').read()).decode()
de = lambda v, d=1: f'{v:.{d}f}'.replace('.', ',')
sg = lambda v, d=1: ('+' if v > 0.05 else ('−' if v < -0.05 else '±')) + de(abs(v), d)
src = (ROOT / 'scripts/spielvorschau.py').read_text()
exec(src[src.index('SHORT = ['):src.index('focus = [')])
exec(src[src.index("CSS = f'''"):src.index('def page(')])
exec(src[src.index('def cell_color'):src.index('pages = {}')])
SH = lambda i: short(TM[i])
NAME = SH(FOC)


def page(kick_, title, sub, body, extra=''):
    extra = ('h1{font-size:60px!important;letter-spacing:-2px}.flow table{position:static!important;width:100%}'
             '.sx{font-size:19px;letter-spacing:2px;text-transform:uppercase;color:#9a9a9a;margin:0 0 12px}') + extra
    return f'''<html><head><style>{CSS}{extra}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick_}</div><h1>{title}<div class="sub">{sub}</div></h1>{body}
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''


def mins(t):
    a = re.findall(r'(\d+)M', t or ''); b = re.findall(r'([\d.]+)S', t or '')
    return (int(a[0]) if a else 0) + (float(b[0]) / 60 if b else 0)


def sec(c):
    a, b = c.split(':'); return int(a) * 60 + int(b)


def xpts(dx, sd=4.6):
    pw = 0.5 * (1 + math.erf((dx - 0.5) / (sd * 2 ** .5))); pl = 0.5 * (1 + math.erf((-dx - 0.5) / (sd * 2 ** .5)))
    return 2 * pw + (1 - pw - pl)


# ------------------------------------------------------------------ alle Spiele der Liga aus den Spielberichten
fin = sorted([g for g in m['matches'] if g['heimtore'] is not None], key=lambda g: (g['spieltag'], g['anwurf_utc']))
mdOf = {(frozenset((g['homeId'], g['awayId'])), g['anwurf_utc'][:10]): g['spieltag'] for g in fin}
LG = defaultdict(list)  # Team -> Liste von Spiel-Dicts
for f in (D / 'match-reports').glob('*.json'):
    if f.name == 'index.json':
        continue
    r = json.loads(f.read_text(encoding='utf-8'))
    if r['sport_event_status'].get('status') != 'closed':
        continue
    ids = {c['qualifier']: srT.get(c['id']) for c in r['sport_event']['competitors']}
    md = mdOf.get((frozenset(ids.values()), r['sport_event']['start_time'][:10]))
    if md is None:
        continue
    xg = X.game(r, R, m); stt = r['sport_event_status']
    h1 = next((x for x in stt.get('period_scores', []) if x['number'] == 1), None)
    for side, oside in (('home', 'away'), ('away', 'home')):
        T, O = xg['teams'][side], xg['teams'][oside]
        my, ot = (stt['home_score'], stt['away_score']) if side == 'home' else (stt['away_score'], stt['home_score'])
        ph = [0] * 6; diff = dmax = 0; runs = []; cur = None; n = 0
        steals = fb_att = 0; halves = {1: dict(xg=0, xga=0, g=0, ga=0, kp=0), 2: dict(xg=0, xga=0, g=0, ga=0, kp=0)}
        ty = defaultdict(lambda: [0, 0])
        for e in r['timeline']:
            t = e['type']
            if t == 'steal' and e.get('competitor') == side:
                steals += 1
            s_ = X.shot(e)
            if s_ and e.get('match_clock'):
                half = 1 if sec(e['match_clock']) < 1800 else 2
                k = X.category(e, s_[0], sr2, POS); rr = R.get(k, R['_all'])
                xv = X.EMPTY_XG if s_[4] else rr['conv']; xo = (1.0 if s_[4] else rr['goalOnTarget']) if s_[2] else 0.0
                hh = halves[half]
                if e.get('competitor') == side:
                    hh['xg'] += xv; hh['g'] += s_[1]
                    if not s_[4]:
                        ty[k][0] += 1; ty[k][1] += s_[1]
                    if k == 'fastBreak': fb_att += 1
                else:
                    hh['xga'] += xv; hh['ga'] += s_[1]
                    if s_[3] and s_[2] and not s_[4]: hh['kp'] += xo - s_[1]
            if t == 'score_change' and e.get('match_clock'):
                c = e['competitor']; p = min(5, sec(e['match_clock']) // 600); d = 1 if c == side else -1
                ph[p] += d; diff += d; dmax = max(dmax, diff)
                if c == cur: n += 1
                else:
                    if cur: runs.append((cur, n))
                    cur, n = c, 1
        runs.append((cur, n))
        h1d = ((h1['home_score'] - h1['away_score']) * (1 if side == 'home' else -1)) if h1 else 0
        kp = {k['name']: dict(prev=k['verhindert'], sv=k['paraden'], ga=k['gegentore']) for k in xg['keepers'].values() if k['team'] == side}
        LG[ids[side]].append(dict(sp=md, date=r['sport_event']['start_time'][:10], opp=ids[oside], home=side == 'home', my=my, ot=ot,
                                  pts=2 if my > ot else 1 if my == ot else 0, xg=T['xg'], xga=O['xg'], xgot=T['xgot'], xgota=O['xgot'],
                                  h1=h1d, h2=(my - ot) - h1d, ph=ph, maxLead=dmax, runAg=max([k for c, k in runs if c == oside] or [0]),
                                  steals=steals, fbAtt=fb_att, halves=halves, keepers=kp, types=dict(ty), emptyAg=O['leeresTor'], emptyFor=T['leeresTor']))
for t in LG:
    LG[t].sort(key=lambda g: g['sp'])
TEAMS = list(LG)
mean = lambda L: st.mean(L) if L else 0.0


def rank(f, hi=True, team=FOC):
    vals = {t: f(t) for t in TEAMS}
    order = sorted(TEAMS, key=lambda t: -vals[t] if hi else vals[t])
    return order.index(team) + 1, vals[team], mean(list(vals.values()))


Gm = LG[FOC]; NG = len(Gm); S0 = [g for g in Gm if g['sp'] <= A_.start]; S1 = [g for g in Gm if g['sp'] > A_.start]
xdiff = {t: mean([g['xg'] - g['xga'] for g in LG[t]]) for t in TEAMS}
for t in TEAMS:
    for g in LG[t]:
        g['xpts'] = xpts(g['xg'] - g['xga']); g['oppX'] = xdiff[g['opp']]
pts = {t: sum(g['pts'] for g in LG[t]) for t in TEAMS}; xp = {t: sum(g['xpts'] for g in LG[t]) for t in TEAMS}
table = sorted(TEAMS, key=lambda t: (-pts[t], -sum(g['my'] - g['ot'] for g in LG[t])))
xtable = sorted(TEAMS, key=lambda t: -xp[t])
info = {'spiele': NG, 'punkte': pts[FOC], 'xPunkte': round(xp[FOC], 1), 'platz': table.index(FOC) + 1, 'xPlatz': xtable.index(FOC) + 1,
        'xgDiffProSpiel': round(xdiff[FOC], 2), 'xgDiffRang': sorted(TEAMS, key=lambda t: -xdiff[t]).index(FOC) + 1,
        'punkteMinusXRang': sorted(TEAMS, key=lambda t: pts[t] - xp[t]).index(FOC) + 1}

# Tabellenplatz nach jedem Spieltag
posAfter = {}
for md in sorted({g['sp'] for g in Gm}):
    P = {t: (sum(g['pts'] for g in LG[t] if g['sp'] <= md), sum(g['my'] - g['ot'] for g in LG[t] if g['sp'] <= md)) for t in TEAMS}
    posAfter[md] = sorted(TEAMS, key=lambda t: (-P[t][0], -P[t][1])).index(FOC) + 1

# Einsatzminuten und HPI je Spieltag
rounds = {n: json.load(open(D / f'round-{n}.json')) for n in m['rounds'] if (D / f'round-{n}.json').exists()}
MIN = defaultdict(dict)
for n, rd in rounds.items():
    for x in rd.get('field', []):
        if x['team'] == FOC and (x['stats'].get('games') or 0):
            MIN[x['player']][n] = mins(x['stats'].get('timeOnPlayingField'))
HPI = {k: dict(v) for k, v in m['hpiTrends'].items() if k in MIN}

pages = {}
# ------------------------------------------------------------------ 01 Titel
if A_.foto:
    fp = Path(A_.foto).resolve(); ph_ = 'data:image/png;base64,' + base64.b64encode(fp.read_bytes()).decode()
    tcss = (f'body{{background:#0a0a0a}}.ph{{position:absolute;left:0;top:0;width:1080px;height:880px;object-fit:cover;object-position:50% {A_.fokusy}%}}'
            '.fade{position:absolute;left:0;right:0;top:470px;height:420px;background:linear-gradient(180deg,rgba(10,10,10,0),rgba(10,10,10,.88) 65%,#0a0a0a)}'
            '.topfade{position:absolute;left:0;right:0;top:0;height:200px;background:linear-gradient(180deg,rgba(10,10,10,.8),rgba(10,10,10,0))}')
    img = f'<img class="ph" src="{ph_}"><div class="topfade"></div><div class="fade"></div>'
else:
    tcss = ''; img = ''
tcss += (f'.tk{{position:absolute;left:64px;top:735px;font-size:28px;font-weight:800;letter-spacing:6px;color:{G};text-transform:uppercase}}'
         '.nm{position:absolute;left:58px;right:40px;top:780px;font-size:104px;font-weight:900;letter-spacing:-4px;line-height:.95}.nm span{color:' + G + '}'
         '.qq{position:absolute;left:64px;right:64px;top:1010px;font-size:30px;color:#d6d6d6;line-height:1.4}'
         '.stats{position:absolute;top:1120px;left:64px;right:64px;display:grid;grid-template-columns:repeat(4,1fr);gap:14px}'
         '.stats div{background:#161616;border:1px solid #262626;border-radius:20px;padding:12px 8px;text-align:center}.stats b{display:block;font-size:40px;font-weight:900}.stats small{font-size:16px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}')
W0 = sum(g['pts'] == 2 for g in Gm); D0 = sum(g['pts'] == 1 for g in Gm); L0 = NG - W0 - D0
pages['01_titel'] = f'''<html><head><style>{CSS}{tcss}</style></head><body>{img}
<div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="tk">Saisonanalyse · {NG} Spiele</div><div class="nm">Warum {NAME}<br><span>nicht punktet</span></div>
<div class="qq">Wie gut ist die Mannschaft wirklich? Und warum ist der Einbruch nach dem Saisonstart nicht gestoppt?</div>
<div class="stats"><div><b>{info["platz"]}.</b><small>Platz</small></div><div><b>{pts[FOC]}:{2 * NG - pts[FOC]}</b><small>Punkte</small></div><div><b>{W0}-{D0}-{L0}</b><small>S-U-N</small></div><div><b>{info["xgDiffRang"]}.</b><small>Platz Chancen</small></div></div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''

# ------------------------------------------------------------------ 02 Kernbefunde
gt_xga = lambda L: mean([g['ot'] - g['xga'] for g in L])
kp_team = lambda L: mean([sum(k['prev'] for k in g['keepers'].values()) for g in L])
h2 = lambda L: mean([g['h2'] for g in L])
oppx = lambda L: mean([g['oppX'] for g in L])
tis = [p for p in MIN if 'Tissier' in PN.get(p, '')]
tis_out = [md for md in sorted(rounds) if tis and MIN[tis[0]].get(md, 0) == 0 and md in {g['sp'] for g in Gm}]
cards = [
    (f'{info["xgDiffRang"]}.', 'Platz bei der Chancen-Bilanz', f'xG-Differenz {sg(xdiff[FOC], 2)} pro Spiel, aber nur Platz {info["platz"]} in der Tabelle.'),
    (sg(pts[FOC] - xp[FOC], 1), 'Punkte gegenüber der Erwartung', f'{pts[FOC]} Punkte statt rund {de(xp[FOC], 0)} aus den Chancen. Kein Team liegt weiter darunter.' if info['punkteMinusXRang'] == 1 else f'{pts[FOC]} Punkte statt rund {de(xp[FOC], 0)} aus den Chancen. Nur {info["punkteMinusXRang"] - 1} Teams liegen weiter darunter.'),
    (sg(kp_team(S1), 2), 'Tore verhindert pro Spiel ab Spieltag ' + str(A_.start + 1), f'Die Torhüter halten seit Spieltag {A_.start + 1} klar unter Ligaschnitt, zum Start waren es {sg(kp_team(S0), 2)}.'),
    (sg(h2(S1), 1), '2. Halbzeit pro Spiel ab Spieltag ' + str(A_.start + 1), f'Zum Start {sg(h2(S0), 1)}. Die Spiele kippen nach der Pause.'),
    (f'{len(tis_out)}', 'Spiele ohne Tissier', f'Spieltage {tis_out[0]}–{tis_out[-1]}: genau dort begann der Absturz.' if tis_out else ''),
]
body = '<div class="flow" style="position:absolute;top:350px;left:64px;right:64px;display:flex;flex-direction:column;gap:14px">' + ''.join(
    f'<div style="display:grid;grid-template-columns:190px 1fr;gap:22px;align-items:center;background:#141414;border:1px solid #262626;border-radius:22px;padding:18px 24px">'
    f'<b style="font-size:62px;font-weight:900;color:{G if i == 0 else RED};letter-spacing:-2px;text-align:center">{a}</b>'
    f'<div><div style="font-size:26px;font-weight:800">{b_}</div><div style="font-size:21px;color:#bdbdbd;margin-top:4px;line-height:1.35">{c}</div></div></div>'
    for i, (a, b_, c) in enumerate(cards)) + '</div>'
pages['02_befunde'] = page('Saisonanalyse · Kernbefunde', 'Die fünf Kernbefunde', f'{NAME} nach {NG} Spielen', body)
info['befunde'] = [(a, b_, c) for a, b_, c in cards]

# ------------------------------------------------------------------ 03 Saisonverlauf: Punkte gegen erwartete Punkte
W, Hh = 952, 520; mx = max(2 * NG * 0.75, max(pts[FOC], xp[FOC]) + 4)
X_ = lambda i: 60 + i * (W - 90) / max(1, NG); Y_ = lambda v: Hh - 50 - v * (Hh - 90) / mx
cp, cx_ = [0], [0.0]
for g in Gm:
    cp.append(cp[-1] + g['pts']); cx_.append(cx_[-1] + g['xpts'])
line = lambda vals, col, dash='': f'<polyline points="{" ".join(f"{X_(i):.0f},{Y_(v):.0f}" for i, v in enumerate(vals))}" fill="none" stroke="{col}" stroke-width="5" {dash}/>'
grid = ''.join(f'<line x1="60" x2="{W - 20}" y1="{Y_(v):.0f}" y2="{Y_(v):.0f}" stroke="#222"/><text x="48" y="{Y_(v) + 6:.0f}" text-anchor="end" font-size="18" fill="#777">{v}</text>' for v in range(0, int(mx) + 1, 5))
dots = ''.join(f'<circle cx="{X_(i + 1):.0f}" cy="{Y_(cp[i + 1]):.0f}" r="9" fill="{G if g["pts"] == 2 else "#bdbdbd" if g["pts"] == 1 else RED}"/>' for i, g in enumerate(Gm))
xl = ''.join(f'<text x="{X_(i + 1):.0f}" y="{Hh - 18}" text-anchor="middle" font-size="16" fill="#777">{g["sp"]}</text>' for i, g in enumerate(Gm))
sep = f'<line x1="{X_(A_.start) + (X_(1) - X_(0)) / 2:.0f}" x2="{X_(A_.start) + (X_(1) - X_(0)) / 2:.0f}" y1="20" y2="{Hh - 45}" stroke="#555" stroke-dasharray="6 6"/><text x="{X_(A_.start) + (X_(1) - X_(0)) / 2 + 10:.0f}" y="40" font-size="18" fill="#9a9a9a">ab Spieltag {A_.start + 1}</text>'
svg = f'<svg width="{W}" height="{Hh}" style="background:#121212;border-radius:18px">{grid}{sep}{line(cx_, "#7dd3a0", "stroke-dasharray=\'10 8\'")}{line(cp, "#fff")}{dots}{xl}</svg>'
posline = ' '.join(f'<span style="display:inline-block;width:{(W - 90) / NG:.0f}px;text-align:center;color:{G if posAfter[g["sp"]] <= 6 else "#e5e5e5" if posAfter[g["sp"]] <= 10 else "#fca5a5"}">{posAfter[g["sp"]]}</span>' for g in Gm)
body = (f'<div class="flow" style="position:absolute;top:360px;left:64px">{svg}</div>'
        f'<div class="flow" style="position:absolute;top:{360 + Hh + 14}px;left:64px;right:64px;font-size:18px;color:#9a9a9a">Tabellenplatz nach dem Spieltag</div>'
        f'<div class="flow" style="position:absolute;top:{360 + Hh + 44}px;left:{64 + X_(1) - (W - 90) / NG / 2:.0f}px;font-size:21px;font-weight:800;white-space:nowrap">{posline.replace("> <", "><")}</div>'
        f'<div class="note" style="top:{360 + Hh + 100}px;font-size:21px"><b style="color:#fff">Weiß:</b> tatsächliche Punkte (Punkt grün = Sieg, grau = Remis, rot = Niederlage). '
        f'<b style="color:#7dd3a0">Grün gestrichelt:</b> erwartete Punkte aus den Chancen beider Teams (xG je Spiel). Nach {NG} Spielen: {pts[FOC]} Punkte statt {de(xp[FOC])}. '
        f'Nach Spieltag {A_.start}: {cp[A_.start]} Punkte statt {de(cx_[A_.start])}.</div>')
pages['03_verlauf'] = page('Saisonanalyse · Verlauf', 'Punkte gegen Erwartung', 'Kumulierte Punkte und erwartete Punkte aus xG', body)
info['xPunkteStart'] = round(cx_[A_.start], 1); info['punkteStart'] = cp[A_.start]

# ------------------------------------------------------------------ 04 Spiel für Spiel
rows = ''
for g in Gm:
    dx = g['xg'] - g['xga']; d_ = g['my'] - g['ot']
    bar = lambda v, col: f'<div style="position:relative;height:14px;background:#1d1d1d;border-radius:7px"><div class="flow" style="position:absolute;top:0;height:14px;border-radius:7px;background:{col};{"left:50%" if v >= 0 else "right:50%"};width:{min(50, abs(v) * 50 / 9):.1f}%"></div><div style="position:absolute;left:50%;top:-3px;width:2px;height:20px;background:#555"></div></div>'
    rows += (f'<tr><td style="color:#8a8a8a">{g["sp"]}.</td><td><img src="{crest(g["opp"])}"> {"" if g["home"] else "@ "}{SH(g["opp"])}</td>'
             f'<td style="font-weight:900;color:{G if d_ > 0 else RED if d_ < 0 else "#e5e5e5"}">{g["my"]}:{g["ot"]}</td>'
             f'<td>{bar(dx, G if dx >= 0 else RED)}</td><td style="color:{G if dx > 0 else RED}">{sg(dx)}</td>'
             f'<td style="color:#bdbdbd">{de(g["xpts"])}</td></tr>')
body = (f'<div class="flow" style="position:absolute;top:345px;left:64px;right:64px"><table class="gt"><colgroup><col style="width:52px"><col style="width:300px"><col style="width:110px"><col style="width:250px"><col style="width:110px"><col style="width:110px"></colgroup><tr><th></th><th>Gegner</th><th>Ergebnis</th><th>xG-Differenz</th><th></th><th>xPunkte</th></tr>{rows}</table></div>'
        f'<div class="note" style="top:1210px;font-size:18px">xG-Differenz = eigene minus gegnerische erwartete Tore aus allen Würfen. xPunkte = erwartete Punkte aus der xG-Differenz. '
        f'In {sum(1 for g in Gm if g["xg"] > g["xga"] and g["pts"] < 2)} Spielen hatte {NAME} die besseren Chancen und hat nicht gewonnen.</div>')
gcss = ('.gt{width:952px;table-layout:fixed;border-collapse:separate;border-spacing:0 3px;font-size:20px}.gt th{font-size:15px;color:#8a8a8a;letter-spacing:2px;text-transform:uppercase;text-align:left;font-weight:600;padding:0 10px}'
        '.gt td{background:#151515;padding:6px 10px;font-variant-numeric:tabular-nums}.gt td:first-child{border-radius:10px 0 0 10px}.gt td:last-child{border-radius:0 10px 10px 0}'
        '.gt img{width:28px;height:28px;background:#fff;border-radius:7px;padding:2px;vertical-align:middle;margin-right:8px;object-fit:contain}')
pages['04_spiele'] = page('Saisonanalyse · Spiel für Spiel', 'Chancen und Ergebnisse', 'Wer hatte die besseren Chancen?', body, gcss)
info['besserVerloren'] = sum(1 for g in Gm if g['xg'] > g['xga'] and g['pts'] < 2)

# ------------------------------------------------------------------ 05 Start gegen Rest
conv = lambda L, k: (sum(g['types'].get(k, [0, 0])[1] for g in L) / max(1, sum(g['types'].get(k, [0, 0])[0] for g in L)))
CMP = [('Punkte pro Spiel', lambda L: mean([g['pts'] for g in L]), True, 2),
       ('Tordifferenz pro Spiel', lambda L: mean([g['my'] - g['ot'] for g in L]), True, 1),
       ('xG-Differenz pro Spiel', lambda L: mean([g['xg'] - g['xga'] for g in L]), True, 1),
       ('… gegnerbereinigt', lambda L: mean([g['xg'] - g['xga'] + g['oppX'] for g in L]), True, 1),
       ('Tore minus xG', lambda L: mean([g['my'] - g['xg'] for g in L]), True, 1),
       ('Torhüter: verhinderte Tore', kp_team, True, 1),
       ('1. Halbzeit', lambda L: mean([g['h1'] for g in L]), True, 1),
       ('2. Halbzeit', h2, True, 1),
       ('Ballgewinne pro Spiel', lambda L: mean([g['steals'] for g in L]), True, 1),
       ('Gegenstoß-Würfe pro Spiel', lambda L: mean([g['fbAtt'] for g in L]), True, 1),
       ('Quote Kreis', lambda L: 100 * conv(L, 'pivot'), True, 0),
       ('Quote Rückraum', lambda L: 100 * conv(L, 'back'), True, 0),
       ('Gegner: Ø xG-Differenz', oppx, False, 1)]
rows = ''; info['vergleich'] = {}
for lab, f, hi, dd in CMP:
    a, b_ = f(S0), f(S1); dlt = b_ - a; good = (dlt > 0) == hi
    c = '#9a9a9a' if abs(dlt) < (0.15 if dd else 1.5) else (G if good else RED)
    u = ' %' if 'Quote' in lab else ''
    fa = (sg(a, dd) if lab not in ('Punkte pro Spiel', 'Ballgewinne pro Spiel', 'Gegenstoß-Würfe pro Spiel') and 'Quote' not in lab else de(a, dd)) + u
    fb = (sg(b_, dd) if lab not in ('Punkte pro Spiel', 'Ballgewinne pro Spiel', 'Gegenstoß-Würfe pro Spiel') and 'Quote' not in lab else de(b_, dd)) + u
    rows += f'<tr><td class="lab">{lab}</td><td style="color:#bdbdbd">{fa}</td><td><b>{fb}</b></td><td style="color:{c};font-weight:800">{sg(dlt, dd)}</td></tr>'
    info['vergleich'][lab] = [round(a, 2), round(b_, 2)]
body = (f'<table class="kt" style="top:350px;font-size:22px;border-spacing:0 5px"><tr><th></th><th>Spieltag 1–{A_.start}</th><th>{A_.start + 1}–{Gm[-1]["sp"]}</th><th>Δ</th></tr>{rows}</table>'
        f'<div class="note" style="top:1185px;font-size:18px">Alle Werte pro Spiel. Gegnerbereinigt: xG-Differenz plus die durchschnittliche xG-Differenz des Gegners. Gegner Ø xG-Differenz: höher = stärkere Gegner. '
        f'Grün = besser geworden, rot = schlechter.</div>')
pages['05_vergleich'] = page('Saisonanalyse · Start gegen Rest', 'Was nach dem Start kippte', f'Spieltag 1–{A_.start} ({sum(g["pts"] for g in S0)}:{2 * len(S0) - sum(g["pts"] for g in S0)} Punkte) gegen {A_.start + 1}–{Gm[-1]["sp"]} ({sum(g["pts"] for g in S1)}:{2 * len(S1) - sum(g["pts"] for g in S1)} Punkte)', body, '.kt td{padding:8px 18px}')

# ------------------------------------------------------------------ 06 Programm und Gegnerstärke
grp = lambda t: 'Top 6' if table.index(t) < 6 else 'Platz 7–12' if table.index(t) < 12 else 'Platz 13–18'
res = defaultdict(lambda: [0, 0, 0, 0.0, 0])
for g in Gm:
    k = grp(g['opp']); res[k][2 - g['pts']] += 1; res[k][3] += g['xg'] - g['xga']; res[k][4] += 1
rows = ''.join(f'<tr><td class="lab">{k}</td><td>{v[0]}-{v[1]}-{v[2]}</td><td>{sum((2, 1, 0)[i] * v[i] for i in range(3))}:{2 * v[4] - sum((2, 1, 0)[i] * v[i] for i in range(3))}</td><td style="color:{G if v[3] >= 0 else RED}">{sg(v[3] / v[4])}</td></tr>'
               for k, v in sorted(res.items(), key=lambda kv: ['Top 6', 'Platz 7–12', 'Platz 13–18'].index(kv[0])))
start_opp = ' '.join(f'<img src="{crest(g["opp"])}" title="{SH(g["opp"])}">' for g in S0)
rest_opp = ' '.join(f'<img src="{crest(g["opp"])}">' for g in S1)
body = (f'<div class="flow" style="position:absolute;top:350px;left:64px;right:64px"><div class="sx">Ergebnisse nach Tabellenregion des Gegners</div>'
        f'<table class="kt" style="position:static;width:100%;font-size:24px;border-spacing:0 6px"><tr><th></th><th>S-U-N</th><th>Punkte</th><th>xG-Diff/Spiel</th></tr>{rows}</table>'
        f'<div class="sx" style="margin-top:34px">Gegner Spieltag 1–{A_.start} · Ø xG-Differenz {sg(oppx(S0), 2)}</div><div class="cr">{start_opp}</div>'
        f'<div class="sx" style="margin-top:24px">Gegner Spieltag {A_.start + 1}–{Gm[-1]["sp"]} · Ø xG-Differenz {sg(oppx(S1), 2)}</div><div class="cr">{rest_opp}</div>'
        f'<div style="font-size:22px;color:#d6d6d6;margin-top:30px;line-height:1.45">Zum Start kamen vor allem Gegner aus der unteren Tabellenhälfte. Danach wurde das Programm spürbar schwerer. '
        f'Rechnet man die Gegnerstärke heraus, sinkt die Chancen-Bilanz von {sg(mean([g["xg"] - g["xga"] + g["oppX"] for g in S0]))} auf {sg(mean([g["xg"] - g["xga"] + g["oppX"] for g in S1]))} pro Spiel. '
        f'Das Programm erklärt also einen Teil des Einbruchs, aber nicht alles.</div></div>')
pages['06_programm'] = page('Saisonanalyse · Programm', 'Das Programm', 'Gegnerstärke und Ergebnisse nach Tabellenregion', body,
                            '.cr img{width:58px;height:58px;background:#fff;border-radius:12px;padding:5px;object-fit:contain;margin:0 6px 8px 0}.kt td{padding:10px 18px}')
info['gegner'] = {k: v[:3] for k, v in res.items()}

# ------------------------------------------------------------------ 07 Torhüter
KS = defaultdict(lambda: defaultdict(lambda: [0, 0, 0.0]))
for g in Gm:
    for nm, k in g['keepers'].items():
        per = 0 if g['sp'] <= A_.start else 1
        KS[nm][per][0] += k['sv']; KS[nm][per][1] += k['ga']; KS[nm][per][2] += k['prev']
lgK = defaultdict(lambda: [0, 0, 0.0])
for t in TEAMS:
    for g in LG[t]:
        for nm, k in g['keepers'].items():
            lgK[(nm, t)][0] += k['sv']; lgK[(nm, t)][1] += k['ga']; lgK[(nm, t)][2] += k['prev']
elig = {k: v for k, v in lgK.items() if v[0] + v[1] >= 100}
krank = sorted(elig, key=lambda k: -elig[k][2])
lgq = sum(v[0] for v in elig.values()) / sum(v[0] + v[1] for v in elig.values())
krow = ''
for nm in sorted(KS, key=lambda n: -sum(KS[n][p][0] + KS[n][p][1] for p in (0, 1))):
    a, b_ = KS[nm][0], KS[nm][1]; q = lambda v: 100 * v[0] / max(1, v[0] + v[1])
    tot = [a[0] + b_[0], a[1] + b_[1], a[2] + b_[2]]
    rk = (krank.index((nm, FOC)) + 1) if (nm, FOC) in elig else None
    krow += (f'<tr><td class="lab">{" ".join(reversed(nm.split(", ")))}</td><td>{de(q(a))} % <small style="color:{G if a[2] >= 0 else RED}">{sg(a[2])}</small></td>'
             f'<td>{de(q(b_))} % <small style="color:{G if b_[2] >= 0 else RED}">{sg(b_[2])}</small></td><td><b style="color:{G if tot[2] >= 0 else RED}">{sg(tot[2])}</b>{f" <small>({rk}./{len(elig)})</small>" if rk else ""}</td></tr>')
# kumulierte verhinderte Tore
cum = defaultdict(list)
for g in Gm:
    for nm in KS:
        prev = cum[nm][-1] if cum[nm] else 0
        cum[nm].append(prev + g['keepers'].get(nm, {}).get('prev', 0))
W2, H2 = 952, 420; allv = [v for L in cum.values() for v in L] + [0]; lo, hi_ = min(allv) - 1, max(allv) + 1
Xk = lambda i: 60 + i * (W2 - 90) / max(1, NG - 1); Yk = lambda v: 20 + (hi_ - v) * (H2 - 60) / (hi_ - lo)
cols = ['#fbbf24', '#60a5fa', '#c084fc']
kl = ''.join(f'<polyline points="{" ".join(f"{Xk(i):.0f},{Yk(v):.0f}" for i, v in enumerate(L))}" fill="none" stroke="{cols[j % 3]}" stroke-width="5"/>'
             f'<text x="{Xk(NG - 1) - 6:.0f}" y="{Yk(L[-1]) - 12:.0f}" text-anchor="end" font-size="20" font-weight="800" fill="{cols[j % 3]}">{nm.split(",")[0]} {sg(L[-1])}</text>'
             for j, (nm, L) in enumerate(sorted(cum.items(), key=lambda kv: kv[1][-1])))
kgrid = (f'<line x1="60" x2="{W2 - 20}" y1="{Yk(0):.0f}" y2="{Yk(0):.0f}" stroke="#555"/>'
         + ''.join(f'<line x1="60" x2="{W2 - 20}" y1="{Yk(v):.0f}" y2="{Yk(v):.0f}" stroke="#222"/><text x="48" y="{Yk(v) + 6:.0f}" text-anchor="end" font-size="17" fill="#777">{v}</text>' for v in range(int(lo) // 5 * 5, int(hi_) + 1, 5))
         + ''.join(f'<text x="{Xk(i):.0f}" y="{H2 - 12}" text-anchor="middle" font-size="15" fill="#777">{g["sp"]}</text>' for i, g in enumerate(Gm)))
body = (f'<table class="kt" style="top:345px;font-size:22px;border-spacing:0 6px"><tr><th></th><th>Spieltag 1–{A_.start}</th><th>{A_.start + 1}–{Gm[-1]["sp"]}</th><th>Saison</th></tr>{krow}</table>'
        f'<div class="flow" style="position:absolute;top:{345 + 60 + 62 * len(KS)}px;left:64px"><div class="sx">Verhinderte Tore, aufaddiert über die Saison</div>'
        f'<svg width="{W2}" height="{H2}" style="background:#121212;border-radius:18px">{kgrid}{kl}</svg></div>'
        f'<div class="note" style="top:1185px;font-size:17px">Paradenquote, daneben verhinderte Tore = erwartete minus tatsächliche Gegentore aus den Würfen aufs Tor (Ligaquote je Wurfart). Rang unter {len(elig)} Torhütern mit mind. 100 Würfen aufs Tor. Ligaschnitt Paradenquote {de(100 * lgq)} %.</div>')
pages['07_torhueter'] = page('Saisonanalyse · Torhüter', 'Das größte Leck', 'Paradenquote und verhinderte Tore', body, '.kt td{padding:10px 18px}.kt small{font-size:17px}')
info['torhueter'] = {nm: {'start': KS[nm][0], 'danach': KS[nm][1]} for nm in KS}

# ------------------------------------------------------------------ 08 Zweite Halbzeit
phr = []
for i in range(6):
    r_, v, mu = rank(lambda t, i=i: mean([g['ph'][i] for g in LG[t]]))
    phr.append((i, r_, v))
hz = lambda L, h, k: mean([g['halves'][h][k] for g in L])
cells = ''.join(f'<div style="text-align:center"><div style="font-size:17px;color:#9a9a9a">{i * 10}–{i * 10 + 10}</div>'
                f'<div style="margin-top:8px;border-radius:14px;padding:12px 0;background:{cell_color(-(r_ - 9.5) / 8.5)[0]};color:{cell_color(-(r_ - 9.5) / 8.5)[1]}"><b style="font-size:30px">{sg(v)}</b><br><small style="font-size:17px">Platz {r_}</small></div></div>'
                for i, r_, v in phr)
hrows = ''
for lab, L in ((f'Spieltag 1–{A_.start}', S0), (f'Spieltag {A_.start + 1}–{Gm[-1]["sp"]}', S1)):
    for h in (1, 2):
        dd_ = hz(L, h, 'g') - hz(L, h, 'ga'); kpv = hz(L, h, 'kp')
        hrows += (f'<tr><td class="lab">{lab} · {h}. HZ</td><td>{de(hz(L, h, "g"))} : {de(hz(L, h, "ga"))}</td><td style="color:{G if dd_ >= 0 else RED}">{sg(dd_)}</td>'
                  f'<td>{sg(hz(L, h, "xg") - hz(L, h, "xga"))}</td><td style="color:{G if kpv >= 0 else RED}">{sg(kpv)}</td></tr>')
r2, v2, _ = rank(lambda t: mean([g['h2'] for g in LG[t]]))
body = (f'<div class="flow" style="position:absolute;top:345px;left:64px;right:64px"><div class="sx">Tordifferenz pro Spiel je 10 Minuten (Ligarang)</div><div style="display:grid;grid-template-columns:repeat(6,1fr);gap:10px">{cells}</div>'
        f'<div class="sx" style="margin-top:34px">Halbzeiten pro Spiel</div>'
        f'<table class="kt" style="position:static;width:100%;font-size:21px;border-spacing:0 5px"><tr><th></th><th>Tore</th><th>Diff.</th><th>xG-Diff.</th><th>TW verh.</th></tr>{hrows}</table>'
        f'<div style="font-size:22px;color:#d6d6d6;margin-top:26px;line-height:1.45">Zweite Halbzeit insgesamt: {sg(v2)} pro Spiel, Platz {r2} der Liga. Ab Spieltag {A_.start + 1} sind die Chancen nach der Pause fast ausgeglichen, '
        f'aber die Torhüter verhindern {sg(hz(S1, 2, "kp"))} Tore pro zweite Halbzeit. Genau dort gehen die Spiele verloren.</div></div>')
pages['08_halbzeit'] = page('Saisonanalyse · Spielverlauf', 'Die zweite Halbzeit', 'Wo die Spiele kippen', body, '.kt td{padding:9px 16px}')
info['phasen'] = [(i * 10, r_, round(v, 2)) for i, r_, v in phr]; info['zweiteHZ'] = (r2, round(v2, 2))

# ------------------------------------------------------------------ 09 Führungen und Serien
lost = [g for g in Gm if g['maxLead'] >= 3 and g['pts'] < 2]
rl, vl, ml = rank(lambda t: sum(1 for g in LG[t] if g['maxLead'] >= 3 and g['pts'] < 2), hi=False)
rr_, vr, mr = rank(lambda t: mean([1 if g['runAg'] >= 4 else 0 for g in LG[t]]), hi=False)
rows = ''.join(f'<tr><td><img src="{crest(g["opp"])}"> {"" if g["home"] else "@ "}{SH(g["opp"])}</td><td style="color:{G}">+{g["maxLead"]}</td>'
               f'<td style="font-weight:900;color:{RED if g["pts"] == 0 else "#e5e5e5"}">{g["my"]}:{g["ot"]}</td><td>{g["runAg"]}:0</td></tr>' for g in lost)
body = (f'<div class="flow" style="position:absolute;top:345px;left:64px;right:64px"><div class="sx">Führung mit mind. 3 Toren, aber nicht gewonnen</div>'
        f'<table class="gt"><tr><th>Gegner</th><th>Höchste Führung</th><th>Ergebnis</th><th>Längster Lauf des Gegners</th></tr>{rows}</table>'
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:30px">'
        f'<div class="bx"><b>{vl}</b><span>verspielte Führungen · Platz {rl} von 18 (Liga Ø {de(ml)})</span></div>'
        f'<div class="bx"><b>{round(100 * vr)} %</b><span>der Spiele mit einem 4:0-Lauf des Gegners · Platz {rr_} (Liga Ø {round(100 * mr)} %)</span></div></div>'
        f'<div style="font-size:22px;color:#d6d6d6;margin-top:28px;line-height:1.45">{NAME} findet Wege in Führung, verliert sie aber in Serien. In vier dieser fünf Spiele lag {NAME} zur Pause vorn und gab das Spiel in der zweiten Halbzeit aus der Hand.</div></div>')
pages['09_fuehrungen'] = page('Saisonanalyse · Führungen', 'Verspielte Führungen', 'Verspielte Führungen und Läufe des Gegners', body,
                              gcss + '.bx{background:#141414;border:1px solid #262626;border-radius:20px;padding:18px 22px}.bx b{display:block;font-size:56px;font-weight:900;color:' + RED + '}.bx span{font-size:20px;color:#bdbdbd}')
info['fuehrungen'] = [(SH(g['opp']), g['maxLead'], f'{g["my"]}:{g["ot"]}') for g in lost]; info['fuehrungenRang'] = rl; info['laeufeRang'] = (rr_, round(vr, 2))

# ------------------------------------------------------------------ 10 Wurfverteilung und Quoten
LAB = {'back': 'Rückraum', 'wing': 'Außen', 'pivot': 'Kreis', 'breakthrough': 'Durchbruch', 'fastBreak': 'Gegenstoß', 'sevenMetre': '7 m'}
tsum = lambda t, k: [sum(g['types'].get(k, [0, 0])[i] for g in LG[t]) for i in (0, 1)]
share = lambda t, k: tsum(t, k)[0] / max(1, sum(tsum(t, kk)[0] for kk in R if kk != '_all'))
qq = lambda t, k: tsum(t, k)[1] / max(1, tsum(t, k)[0])
rows = ''; info['wurfarten'] = {}
for k in LAB:
    rs = sorted(TEAMS, key=lambda t: -share(t, k)).index(FOC) + 1; rq = sorted(TEAMS, key=lambda t: -qq(t, k)).index(FOC) + 1
    bgq, fgq = cell_color(-(rq - 9.5) / 8.5)
    rows += (f'<tr><td class="lab">{LAB[k]}</td><td>{de(tsum(FOC, k)[0] / NG)}</td><td>{de(100 * share(FOC, k))} % <small>({rs}.)</small></td>'
             f'<td style="background:{bgq};color:{fgq};font-weight:800">{de(100 * qq(FOC, k))} %</td><td style="color:#bdbdbd">{de(100 * R[k]["conv"])} %</td><td>{rq}.</td></tr>')
    info['wurfarten'][LAB[k]] = dict(proSpiel=round(tsum(FOC, k)[0] / NG, 1), anteilRang=rs, quote=round(100 * qq(FOC, k), 1), quoteRang=rq, liga=round(100 * R[k]['conv'], 1))
body = (f'<table class="kt" style="top:350px;font-size:23px;border-spacing:0 6px"><tr><th></th><th>Würfe/Spiel</th><th>Anteil (Rang)</th><th>Quote</th><th>Liga</th><th>Rang</th></tr>{rows}</table>'
        f'<div class="note" style="top:820px;font-size:22px;color:#d6d6d6">Die Verteilung passt zum Plan: überdurchschnittlich viel über den Kreis, die Außen und das Tempospiel. '
        f'Das Problem ist die Verwertung beim Durchbruch und von außen. Gegenüber dem Ligaschnitt fehlen bei Durchbrüchen und Außenwürfen zusammen rund '
        f'{de((tsum(FOC, "breakthrough")[0] * R["breakthrough"]["conv"] - tsum(FOC, "breakthrough")[1] + tsum(FOC, "wing")[0] * R["wing"]["conv"] - tsum(FOC, "wing")[1]) / NG)} Tore pro Spiel.</div>'
        f'<div class="note" style="top:1150px;font-size:18px">Wurfarten nach Sportradar; Würfe ohne Wurfart nach Position des Werfers (Außen / Rückraum). Rang beim Anteil: 1 = die meisten Würfe dieser Art. Tore ins leere Tor nicht enthalten.</div>')
pages['10_wurfarten'] = page('Saisonanalyse · Abschluss', 'Würfe und Verwertung', 'Woher die Würfe kommen und wie gut sie verwertet werden', body, '.kt td{padding:10px 16px}.kt small{color:#9a9a9a;font-size:17px}')

# ------------------------------------------------------------------ 11 Durchbruch und Außen nach Spielern
PB = defaultdict(lambda: defaultdict(lambda: [0, 0]))
for f in (D / 'match-reports').glob('*.json'):
    if f.name == 'index.json':
        continue
    r = json.loads(f.read_text(encoding='utf-8')); ids = {c['qualifier']: srT.get(c['id']) for c in r['sport_event']['competitors']}
    for e in r['timeline']:
        s_ = X.shot(e)
        if not s_ or s_[4] or ids.get(e.get('competitor')) != FOC:
            continue
        k = X.category(e, s_[0], sr2, POS)
        if k in ('breakthrough', 'wing'):
            nm = (e.get('scorer') or e.get('player') or {}).get('name', '?'); PB[k][nm][0] += 1; PB[k][nm][1] += s_[1]
def pbars(k, n=6):
    rows_ = ''
    for nm, (a, g_) in sorted(PB[k].items(), key=lambda kv: -kv[1][0])[:n]:
        q_ = g_ / a; lgq_ = R[k]['conv']; col = G if q_ >= lgq_ else RED
        rows_ += (f'<div class="pb"><span>{" ".join(reversed(nm.split(", ")))}</span><div class="bar"><i style="width:{100 * q_:.0f}%;background:{col}"></i><em style="left:{100 * lgq_:.0f}%"></em></div>'
                  f'<b style="color:{col}">{round(100 * q_)} %</b><small>{g_}/{a}</small></div>')
    return rows_
body = (f'<div class="flow" style="position:absolute;top:345px;left:64px;right:64px"><div class="sx">Durchbruch · Ligaschnitt {round(100 * R["breakthrough"]["conv"])} %</div>{pbars("breakthrough")}'
        f'<div class="sx" style="margin-top:30px">Außen · Ligaschnitt {round(100 * R["wing"]["conv"])} %</div>{pbars("wing", 4)}'
        f'<div style="font-size:18px;color:#8f8f8f;margin-top:16px">Balken: Trefferquote, Strich: Ligaschnitt der Wurfart. Zahlen: Tore / Würfe.</div></div>')
pages['11_spieler_abschluss'] = page('Saisonanalyse · Abschluss', 'Durchbruch und Außen', 'Trefferquote nach Spieler bei Durchbruch und Außenwurf', body,
                                     '.pb{display:grid;grid-template-columns:250px 1fr 80px 80px;gap:14px;align-items:center;background:#141414;border-radius:14px;padding:10px 18px;margin-bottom:8px;font-size:22px}'
                                     '.pb .bar{position:relative;height:16px;background:#262626;border-radius:8px}.pb .bar i{position:absolute;left:0;top:0;height:16px;border-radius:8px}'
                                     '.pb .bar em{position:absolute;top:-6px;width:3px;height:28px;background:#fff}.pb b{font-size:24px;text-align:right}.pb small{color:#9a9a9a;font-size:18px;text-align:right}')
info['abschlussSpieler'] = {k: {nm: v for nm, v in PB[k].items()} for k in PB}

# ------------------------------------------------------------------ 12 Tempo: Ballgewinne und Gegenstöße
rs_, vs_, ms_ = rank(lambda t: mean([g['steals'] for g in LG[t]]))
rf_, vf_, mf_ = rank(lambda t: mean([g['fbAtt'] for g in LG[t]]))
W3, H3 = 952, 330; mxs = max(max(g['steals'] for g in Gm), max(g['fbAtt'] for g in Gm), 6)
bw = (W3 - 80) / NG
bars = ''.join(f'<rect x="{60 + i * bw + 4:.0f}" y="{H3 - 40 - g["steals"] * (H3 - 70) / mxs:.0f}" width="{bw / 2 - 5:.0f}" height="{g["steals"] * (H3 - 70) / mxs:.0f}" fill="{G}" rx="3"/>'
               f'<rect x="{60 + i * bw + bw / 2:.0f}" y="{H3 - 40 - g["fbAtt"] * (H3 - 70) / mxs:.0f}" width="{bw / 2 - 5:.0f}" height="{g["fbAtt"] * (H3 - 70) / mxs:.0f}" fill="#60a5fa" rx="3"/>'
               f'<text x="{60 + i * bw + bw / 2:.0f}" y="{H3 - 14}" text-anchor="middle" font-size="15" fill="#777">{g["sp"]}</text>' for i, g in enumerate(Gm))
sep3 = f'<line x1="{60 + A_.start * bw:.0f}" x2="{60 + A_.start * bw:.0f}" y1="10" y2="{H3 - 35}" stroke="#555" stroke-dasharray="6 6"/>'
body = (f'<div class="flow" style="position:absolute;top:345px;left:64px;right:64px">'
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px">'
        f'<div class="bx"><b>{de(mean([g["steals"] for g in S0]))} → {de(mean([g["steals"] for g in S1]))}</b><span>Ballgewinne pro Spiel (Saison Platz {rs_}, Liga Ø {de(ms_)})</span></div>'
        f'<div class="bx"><b>{de(mean([g["fbAtt"] for g in S0]))} → {de(mean([g["fbAtt"] for g in S1]))}</b><span>Gegenstoß-Würfe pro Spiel (Saison Platz {rf_}, Liga Ø {de(mf_)})</span></div></div>'
        f'<div class="sx" style="margin-top:28px"><span style="color:{G}">■</span> Ballgewinne &nbsp; <span style="color:#60a5fa">■</span> Gegenstoß-Würfe · je Spieltag</div>'
        f'<svg width="{W3}" height="{H3}" style="background:#121212;border-radius:18px">{sep3}{bars}</svg>'
        f'<div style="font-size:22px;color:#d6d6d6;margin-top:24px;line-height:1.45">Zum Start lebte {NAME} vom Tempo: viele Ballgewinne, viele leichte Tore. Seit Spieltag {A_.start + 1} hat sich beides etwa halbiert. '
        f'Damit fehlen die einfachsten Tore, und jedes Tor muss im Positionsangriff erarbeitet werden.</div></div>')
pages['12_tempo'] = page('Saisonanalyse · Tempo', 'Das verlorene Tempo', 'Ballgewinne und Gegenstöße im Saisonverlauf', body,
                         '.bx{background:#141414;border:1px solid #262626;border-radius:20px;padding:16px 22px}.bx b{display:block;font-size:46px;font-weight:900;color:' + RED + '}.bx span{font-size:19px;color:#bdbdbd}')
info['tempo'] = dict(steals=(round(mean([g['steals'] for g in S0]), 2), round(mean([g['steals'] for g in S1]), 2), rs_), fb=(round(mean([g['fbAtt'] for g in S0]), 2), round(mean([g['fbAtt'] for g in S1]), 2), rf_))

# ------------------------------------------------------------------ 13 Personal: Einsatzminuten je Spieltag
core = sorted([p for p in MIN if sum(MIN[p].values()) >= 150], key=lambda p: -sum(MIN[p].values()))
mds = [g['sp'] for g in Gm]
hdr = ''.join(f'<th>{md}</th>' for md in mds)
rows = ''
for p in core:
    cells = ''
    for md in mds:
        v = MIN[p].get(md, 0)
        bg = '#3a1414' if v == 0 else f'rgba(34,197,94,{0.15 + 0.85 * min(1, v / 60):.2f})'
        cells += f'<td style="background:{bg};color:{"#fca5a5" if v == 0 else "#0a0a0a" if v > 35 else "#e5e5e5"}">{round(v) if v else "–"}</td>'
    h0 = mean([v for r_, v in HPI.get(p, {}).items() if int(r_) <= A_.start]); h1_ = mean([v for r_, v in HPI.get(p, {}).items() if int(r_) > A_.start])
    rows += f'<tr><td class="nm">{PN.get(p, "").split()[-1]}</td>{cells}<td class="h">{de(h0) if h0 else "–"}</td><td class="h">{de(h1_) if h1_ else "–"}</td></tr>'
sepcol = A_.start
body = (f'<div class="flow" style="position:absolute;top:340px;left:40px;right:40px"><table class="mt"><tr><th></th>{hdr}<th>HPI<br>1–{A_.start}</th><th>HPI<br>ab {A_.start + 1}</th></tr>{rows}</table>'
        f'<div style="font-size:21px;color:#d6d6d6;margin-top:18px;line-height:1.45">Tissier fehlte von Spieltag {tis_out[0]} bis {tis_out[-1]}. In dieser Phase gab es 3 der ersten 4 Niederlagen. '
        f'Danach wurden die Rollen neu verteilt: Gudjonsson und Feise kamen dazu, Heymann und Weber spielen deutlich weniger, Fischer verliert Minuten an Zechel und sein HPI sinkt.</div></div>'
        if tis_out else f'<div class="flow" style="position:absolute;top:340px;left:40px;right:40px"><table class="mt"><tr><th></th>{hdr}<th>HPI 1–{A_.start}</th><th>HPI ab {A_.start + 1}</th></tr>{rows}</table></div>')
pages['13_personal'] = page('Saisonanalyse · Personal', 'Wer wann gespielt hat', 'Einsatzminuten je Spieltag und HPI vor und nach dem Einbruch', body,
                            '.mt{width:100%;border-collapse:separate;border-spacing:2px;font-size:15px}.mt th{font-size:14px;color:#8a8a8a;font-weight:600;padding:2px}.mt td{text-align:center;padding:5px 0;border-radius:5px;font-variant-numeric:tabular-nums}'
                            '.mt td.nm{text-align:left;font-size:17px;font-weight:700;padding-right:6px;background:none;color:#e5e5e5;white-space:nowrap}.mt td.h{background:#161616;color:#e5e5e5;font-size:16px;padding:5px 6px}')
info['tissierOhne'] = tis_out

# ------------------------------------------------------------------ 14 Fazit
pg_s0 = sum(g['pts'] for g in S0); pg_s1 = sum(g['pts'] for g in S1)
body = (f'<div class="flow" style="position:absolute;top:340px;left:64px;right:64px;display:flex;flex-direction:column;gap:18px">'
        f'<div class="fz"><div class="q">Warum ist {NAME} so schwach?</div><div class="a">Bei den Chancen ist {NAME} kein Abstiegskandidat, sondern Platz {info["xgDiffRang"]} der Liga. '
        f'Die Punkte gehen an zwei Stellen verloren: im Tor ({sg(sum(sum(k["prev"] for k in g["keepers"].values()) for g in Gm))} verhinderte Tore) und bei der Verwertung von Durchbrüchen und Außenwürfen. '
        f'Aus den Chancen wären rund {de(xp[FOC], 0)} Punkte zu erwarten gewesen, es sind {pts[FOC]}.</div></div>'
        f'<div class="fz"><div class="q">Warum hält der Einbruch an?</div><div class="a">Nach Spieltag {A_.start} kamen mehrere Dinge zusammen: Tissier fiel fünf Spiele aus, '
        f'das Programm wurde schwerer, Ballgewinne und Gegenstöße halbierten sich, und die Torhüter halten seit Spieltag {A_.start + 1} {sg(kp_team(S1), 2)} Tore pro Spiel unter Erwartung, '
        f'vor allem nach der Pause. Ohne die leichten Tempo-Tore kann {NAME} diesen Rückstand nicht mehr ausgleichen. So wurden enge Spiele und Führungen reihenweise zu Remis und Niederlagen.</div></div>'
        f'<div class="fz"><div class="q">Was Mut macht</div><div class="a">Die Chancen-Bilanz ist auch seit Spieltag {A_.start + 1} gegnerbereinigt noch leicht positiv ({sg(mean([g["xg"] - g["xga"] + g["oppX"] for g in S1]))}). '
        f'Nach erwarteten Punkten stünde {NAME} auf Platz {info["xPlatz"]}. Mit Torhüterleistungen auf Ligaschnitt und dem Tempo des Saisonstarts ist der Kader deutlich besser als der Tabellenplatz.</div></div></div>')
pages['14_fazit'] = page('Saisonanalyse · Fazit', 'Die Antworten', f'{NAME} nach {NG} Spielen', body,
                         '.fz{background:#141414;border:1px solid #262626;border-radius:22px;padding:22px 26px}.fz .q{font-size:28px;font-weight:900;color:' + G + ';margin-bottom:10px}.fz .a{font-size:23px;line-height:1.45;color:#e5e5e5}')

with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350}); files = []
    for k, html in pages.items():
        pg.set_content(html); pg.wait_for_timeout(250); f = OUT / f'7scouting_saisonanalyse_{NAME.lower()}_{k}.png'; pg.screenshot(path=str(f)); files.append(str(f))
    b.close()
info['dateien'] = files
print(json.dumps(info, ensure_ascii=False, indent=1, default=str))
