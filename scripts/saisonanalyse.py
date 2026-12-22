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

# ------------------------------------------------------------------ 14–16 Crunchtime
# Letzte 15 Minuten (ab 45:00). Klasse nach Stand bei 45:00 aus Sicht des Teams: eng (|Diff| ≤ 3), Führung (≥ +4), Rückstand (≤ −4).
CT = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))      # Team -> Klasse -> Werte
CP = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))      # SR-Spieler (nur FOC) -> Klasse -> Werte
CG = []                                                                # Spiele von FOC
SRN = {}
pid_ = lambda e: (e.get('player') or {}).get('id') or next((p['id'] for p in e.get('players', []) or []), None)
for f in (D / 'match-reports').glob('*.json'):
    if f.name == 'index.json':
        continue
    r = json.loads(f.read_text(encoding='utf-8'))
    if r['sport_event_status'].get('status') != 'closed':
        continue
    ids = {c['qualifier']: srT.get(c['id']) for c in r['sport_event']['competitors']}
    evs = [e for e in r['timeline'] if e.get('match_clock')]
    hs = as_ = 0
    for e in evs:
        if sec(e['match_clock']) >= 2700:
            break
        if e['type'] == 'score_change':
            hs, as_ = e['home_score'], e['away_score']
    stt = r['sport_event_status']
    for side, oside in (('home', 'away'), ('away', 'home')):
        t = ids[side]; d45 = (hs - as_) * (1 if side == 'home' else -1)
        cls = 'eng' if abs(d45) <= 3 else ('fuehrung' if d45 > 0 else 'rueckstand')
        T = CT[t][cls]; T['n'] += 1
        for e in evs:
            if sec(e['match_clock']) < 2700:
                continue
            c = e.get('competitor'); s_ = X.shot(e)
            for p in (e.get('players') or []) + [e.get('scorer') or {}, e.get('player') or {}] + (e.get('assists') or []):
                if p.get('id'): SRN[p['id']] = p.get('name')
            if s_:
                k = X.category(e, s_[0], sr2, POS); rr = R.get(k, R['_all'])
                xv = X.EMPTY_XG if s_[4] else rr['conv']; xo = (1.0 if s_[4] else rr['goalOnTarget']) if s_[2] else 0.0
                if c == side:
                    T['g'] += s_[1]; T['xg'] += xv
                    if t == FOC and s_[0]:
                        d = CP[s_[0]][cls]; d['g'] += s_[1]; d['sh'] += 1; d['xg'] += xv
                    if t == FOC and e['type'] == 'score_change':
                        for a in e.get('assists') or []:
                            CP[a['id']][cls]['ast'] += 1
                else:
                    T['ga'] += s_[1]; T['xga'] += xv
                    if s_[3] and s_[2] and not s_[4]:
                        T['kp'] += xo - s_[1]
                        if t == FOC:
                            d = CP[s_[3]['id']][cls]; d['kx'] += xo; d['kga'] += s_[1]; d['ksv'] += 1 - s_[1]
            if c == side and t == FOC and e['type'] in ('technical_ball_fault', 'technical_rule_fault', 'steal', 'suspension'):
                p = pid_(e)
                if p:
                    CP[p][cls]['tf' if e['type'].startswith('technical') else 'st' if e['type'] == 'steal' else 'su'] += 1
        if t == FOC:
            my = stt['home_score'] if side == 'home' else stt['away_score']; ot = stt['away_score'] if side == 'home' else stt['home_score']
            CG.append(dict(date=r['sport_event']['start_time'][:10], opp=ids[oside], d45=d45, end=my - ot, cls=cls))
CG.sort(key=lambda g: g['date'])
for t in CT:
    CT[t]['deutlich'] = defaultdict(float, {k: CT[t]['fuehrung'][k] + CT[t]['rueckstand'][k] for k in set(CT[t]['fuehrung']) | set(CT[t]['rueckstand'])})


def cval(t, cls, k):
    T = CT[t][cls]; n = T['n']
    if not n:
        return None
    return {'diff': (T['g'] - T['ga']) / n, 'xd': (T['xg'] - T['xga']) / n, 'kp': T['kp'] / n}[k]


def crank(cls, k):
    vals = {t: cval(t, cls, k) for t in TEAMS if CT[t][cls]['n'] >= 2}
    order = sorted(vals, key=lambda t: -vals[t])
    return (order.index(FOC) + 1 if FOC in vals else None), len(order), mean(list(vals.values()))


info['crunch'] = {cls: dict(n=int(CT[FOC][cls]['n']), **{k: (round(cval(FOC, cls, k), 2) if CT[FOC][cls]['n'] else None, crank(cls, k)[0]) for k in ('diff', 'xd', 'kp')})
                  for cls in ('eng', 'deutlich', 'fuehrung', 'rueckstand')}

# 14 HBL-Crunchtime-Wert
HC = [c for c in m['crunch'] if (c.get('crunchtime') or {}).get('matchdays', 0) >= 4]
HC.sort(key=lambda c: -c['crunchtime']['avg']); HCavg = mean([c['crunchtime']['avg'] for c in HC])
mine = [(i + 1, c) for i, c in enumerate(HC) if c['team']['dc_id'] == FOC]
few = [c for c in m['crunch'] if c['team']['dc_id'] == FOC and (c.get('crunchtime') or {}).get('matchdays', 0) < 4]
mx = max(abs(c['crunchtime']['avg']) for _, c in mine) or 1
rows = ''
for rk_, c in mine:
    v = c['crunchtime']['avg']; col = G if v >= HCavg else (RED if v < 0 else '#d6d6d6')
    w = 46 * abs(v) / mx
    bar = (f'<i style="left:50%;width:{w:.1f}%;background:{col}"></i>' if v >= 0 else f'<i style="left:{50 - w:.1f}%;width:{w:.1f}%;background:{col}"></i>')
    rows += (f'<div class="cr"><span>{c["lastname"]}</span><div class="bar">{bar}<em style="left:{50 + 46 * HCavg / mx:.1f}%"></em></div>'
             f'<b style="color:{col}">{de(v)}</b><small>{rk_}. / {len(HC)}</small><small>{c["crunchtime"]["matchdays"]} Sp.</small></div>')
fewtxt = ', '.join(f'{c["lastname"]} {de(c["crunchtime"]["avg"])} ({c["crunchtime"]["matchdays"]} Sp.)' for c in few)
body = (f'<div class="flow" style="position:absolute;top:340px;left:64px;right:64px">'
        f'<div class="cr hd"><span>Spieler</span><span style="text-align:center">Ø Crunchtime-Wert pro Spieltag</span><b>Ø</b><small>Liga-Rang</small><small>Spiele</small></div>{rows}'
        f'<div style="font-size:18px;color:#8f8f8f;margin-top:12px;line-height:1.4">HBL-Wert für Aktionen in der Schlussphase. Weißer Strich: Ligaschnitt {de(HCavg)} (alle {len(HC)} Spieler mit mindestens 4 Spieltagen). '
        f'{"Weniger als 4 Spieltage: " + fewtxt + "." if few else ""}</div></div>')
pages['14_crunch_hbl'] = page('Saisonanalyse · Crunchtime', 'Wer liefert am Ende?', 'Der Crunchtime-Wert der HBL für die Spieler von ' + NAME, body,
                              '.cr{display:grid;grid-template-columns:200px 1fr 76px 110px 70px;gap:12px;align-items:center;background:#141414;border-radius:12px;padding:7px 16px;margin-bottom:6px;font-size:21px}'
                              '.cr.hd{background:none;color:#8a8a8a;font-size:15px;letter-spacing:1px;text-transform:uppercase;padding:0 16px}.cr.hd b{font-size:15px;color:#8a8a8a}'
                              '.cr .bar{position:relative;height:14px;background:#232323;border-radius:7px}.cr .bar i{position:absolute;top:0;height:14px;border-radius:7px}'
                              '.cr .bar em{position:absolute;top:-5px;width:3px;height:24px;background:#fff}.cr b{font-size:23px;text-align:right}.cr small{color:#9a9a9a;font-size:17px;text-align:right}')
info['crunchHBL'] = [(rk_, c['lastname'], c['crunchtime']['avg']) for rk_, c in mine]


# 15 Team: letzte 15 Minuten nach Spielstand
def cbox(cls, label):
    n = int(CT[FOC][cls]['n'])
    if not n:
        return ''
    d, xd, kp = (cval(FOC, cls, k) for k in ('diff', 'xd', 'kp')); r1, nn, lg = crank(cls, 'diff'); r3 = crank(cls, 'kp')[0]
    col = G if d > 0.3 else RED if d < -0.3 else '#e5e5e5'
    return (f'<div class="cb"><div class="l">{label}<small>{n} Spiele</small></div><div class="v" style="color:{col}">{sg(d)}</div>'
            f'<div class="d">Tordifferenz pro Spiel in den letzten 15 Minuten{" · Platz " + str(r1) + "/" + str(nn) if r1 else ""}<br>'
            f'Chancen (xG-Diff.) {sg(xd)} · Torhüter {sg(kp, 2)} verhindert pro Spiel{" (Platz " + str(r3) + ")" if r3 else ""}</div></div>')


grows = ''
for g in CG:
    dd = g['end'] - g['d45']; col = G if dd > 0 else RED if dd < 0 else '#bdbdbd'
    lab = {'eng': 'eng', 'fuehrung': 'Führung', 'rueckstand': 'Rückstand'}[g['cls']]
    grows += f'<tr><td>{SH(g["opp"])}</td><td>{lab}</td><td>{sg(g["d45"], 0)}</td><td>{sg(g["end"], 0)}</td><td style="color:{col};font-weight:800">{sg(dd, 0)}</td></tr>'
# zweispaltige Spieltabelle
half_ = (len(CG) + 1) // 2; gl = grows.split('</tr>')[:-1]
tb = lambda L: '<table class="gt"><tr><th>Gegner</th><th>Lage 45.</th><th>45.</th><th>Ende</th><th>Letzte 15</th></tr>' + '</tr>'.join(L) + '</tr></table>'
body = (f'<div class="flow" style="position:absolute;top:330px;left:64px;right:64px">'
        f'{cbox("eng", "Eng")}{cbox("fuehrung", "Führung ab 4")}{cbox("rueckstand", "Rückstand ab 4")}'
        f'<div class="sx" style="margin-top:18px">Alle Spiele · Stand nach 45 Minuten und Ende</div>'
        f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">{tb(gl[:half_])}{tb(gl[half_:])}</div>'
        f'<div style="font-size:17px;color:#8f8f8f;margin-top:10px">Eng = höchstens 3 Tore Unterschied nach 45 Minuten. Plätze: Teams mit mindestens 2 solchen Spielen.</div></div>')
pages['15_crunch_team'] = page('Saisonanalyse · Crunchtime', 'Die letzten 15 Minuten', 'Wie sich die Schlussphase nach dem Spielstand verändert', body,
                               '.cb{display:grid;grid-template-columns:240px 140px 1fr;gap:16px;align-items:center;background:#141414;border:1px solid #262626;border-radius:18px;padding:14px 20px;margin-bottom:10px}'
                               '.cb .l{font-size:26px;font-weight:900}.cb .l small{display:block;font-size:16px;color:#9a9a9a;font-weight:500}.cb .v{font-size:52px;font-weight:900;text-align:center}.cb .d{font-size:18px;color:#cfcfcf;line-height:1.4}'
                               '.gt{width:100%;border-collapse:collapse;font-size:17px}.gt th{font-size:13px;color:#8a8a8a;text-transform:uppercase;letter-spacing:1px;text-align:left;padding:3px 4px}'
                               '.gt td{padding:5px 4px;border-top:1px solid #202020;font-variant-numeric:tabular-nums}.gt td:nth-child(n+3){text-align:right}.gt th:nth-child(n+3){text-align:right}')

# 16 Spieler: letzte 15 Minuten, eng vs deutlich
for sid in list(CP):
    CP[sid]['deutlich'] = defaultdict(float, {k: CP[sid]['fuehrung'][k] + CP[sid]['rueckstand'][k] for k in set(CP[sid]['fuehrung']) | set(CP[sid]['rueckstand'])})
fld = [s for s in CP if sum(CP[s][c]['sh'] for c in ('eng', 'deutlich')) >= 3]
fld.sort(key=lambda s: -(CP[s]['eng']['sh'] + CP[s]['deutlich']['sh']))
kps = [s for s in CP if sum(CP[s][c]['kga'] + CP[s][c]['ksv'] for c in ('eng', 'deutlich')) >= 10]
nmr = lambda s: (SRN.get(s) or '?').split(', ')[0]


def pcell(d):
    if not d['sh'] and not d['ast']:
        return '<td>–</td><td></td><td></td><td></td>'
    dx = d['g'] - d['xg']; col = G if dx > 0.5 else RED if dx < -0.5 else '#e5e5e5'
    return (f'<td><b>{int(d["g"])}</b>/{int(d["sh"])}</td><td style="color:{col}">{sg(dx)}</td><td>{int(d["ast"])}</td><td>{int(d["tf"])}</td>')


prow = ''.join(f'<tr><td class="nm">{nmr(s)}</td>{pcell(CP[s]["eng"])}<td class="gap"></td>{pcell(CP[s]["deutlich"])}</tr>' for s in fld[:11])
krow = ''
for s in kps:
    cells = ''
    for c in ('eng', 'deutlich'):
        d = CP[s][c]; tot = d['ksv'] + d['kga']; pv = d['kx'] - d['kga']; col = G if pv > 0.5 else RED if pv < -0.5 else '#e5e5e5'
        cells += f'<td>{int(d["ksv"])}/{int(tot)}</td><td>{round(100 * d["ksv"] / tot) if tot else 0} %</td><td style="color:{col}">{sg(pv)}</td><td></td>' + ('<td class="gap"></td>' if c == 'eng' else '')
    krow += f'<tr><td class="nm">{nmr(s)}</td>{cells}</tr>'
ne, nd = int(CT[FOC]['eng']['n']), int(CT[FOC]['deutlich']['n'])
body = (f'<div class="flow" style="position:absolute;top:330px;left:50px;right:50px"><table class="pt">'
        f'<tr class="grp"><th></th><th colspan="4">Eng · {ne} Spiele</th><th class="gap"></th><th colspan="4">Deutlich · {nd} Spiele</th></tr>'
        f'<tr><th></th><th>Tore/Würfe</th><th>Tore−xG</th><th>Ass.</th><th>Fehler</th><th class="gap"></th><th>Tore/Würfe</th><th>Tore−xG</th><th>Ass.</th><th>Fehler</th></tr>{prow}'
        f'<tr class="grp"><th></th><th colspan="4" style="padding-top:16px">Torhüter</th><th class="gap"></th><th colspan="4" style="padding-top:16px">Torhüter</th></tr>'
        f'<tr><th></th><th>Paraden</th><th>Quote</th><th>verhindert</th><th></th><th class="gap"></th><th>Paraden</th><th>Quote</th><th>verhindert</th><th></th></tr>{krow}</table>'
        f'<div style="font-size:17px;color:#8f8f8f;margin-top:10px">Ab Minute 45. Tore−xG: mehr oder weniger Tore als aus den Würfen zu erwarten. Fehler: technische Fehler. Verhindert: erwartete Gegentore minus Gegentore.</div></div>')
pages['16_crunch_spieler'] = page('Saisonanalyse · Crunchtime', 'Die Spieler in der Schlussphase', 'Letzte 15 Minuten: enge gegen deutliche Spiele', body,
                                  '.pt{width:100%;border-collapse:collapse;font-size:19px;font-variant-numeric:tabular-nums}.pt th{font-size:13px;color:#8a8a8a;text-transform:uppercase;letter-spacing:1px;padding:3px 6px;text-align:center}'
                                  '.pt tr.grp th{font-size:17px;color:' + G + ';letter-spacing:2px;text-align:center;border-bottom:2px solid #22c55e55}'
                                  '.pt td{padding:6px 6px;border-top:1px solid #202020;text-align:center}.pt td b{display:inline;font-size:21px}.pt td{white-space:nowrap}.pt td.nm{text-align:left;font-weight:700;white-space:nowrap}.pt .gap{width:18px;border:none}')
info['crunchSpieler'] = {nmr(s): {c: dict(CP[s][c]) for c in ('eng', 'deutlich')} for s in fld + kps}

# ------------------------------------------------------------------ 17 Neuzugänge gegen Vorgänger
H0 = json.load(open(D / 'history/2025-26.json'))
H0hp = {x['spieler_id']: x.get('avg') for x in H0.get('hpi', [])}
HPn = {x['dc_id']: (x.get('index') or {}).get('avg') for x in m['hpi']}
TM0 = {x['team_id']: x['team'] for x in H0.get('team', [])}


def prof(key, season):
    if season == 'now':
        r_ = next((r for r in m['field'] if key in PN.get(r['player'], '') and r['team'] == FOC), None)
        if not r_:
            return None
        s = r_['stats']; return dict(s=s, hpi=HPn.get(r_['player']), team=NAME, season='2026/27')
    r_ = next((r for r in H0['field'] if key in re.sub(r'\s+', ' ', r['spieler'])), None)
    if not r_:
        return None
    return dict(s=r_, hpi=H0hp.get(r_['spieler_id']), team=short(TM0.get(r_['team_id'], '')), season='2025/26')


def pg_(p, k):
    return (p['s'].get(k) or 0) / max(1, p['s'].get('games') or 1)


METR = [('Spiele', lambda p: p['s'].get('games') or 0, 0, None), ('Tore/Sp.', lambda p: pg_(p, 'goalsScored'), 2, True),
        ('Quote', lambda p: p['s'].get('shootingAccuracy') or 0, 0, True), ('Ass./Sp.', lambda p: pg_(p, 'assists'), 2, True),
        ('Fehler/Sp.', lambda p: pg_(p, 'technicalFaults'), 2, False), ('Ø HPI', lambda p: p['hpi'] or 0, 1, True)]


def duel(title, a, bs, note, extra=()):
    ps = [a] + bs; ms = list(METR) + list(extra)
    hd = ''.join(f'<th>{lab}</th>' for lab, _, _, _ in ms)
    rr_ = ''
    for i, x in enumerate(ps):
        cells = ''
        for lab, fn, dg, hi in ms:
            vals = [fn(y) for y in ps]; v = vals[i]
            best = hi is not None and v == (max(vals) if hi else min(vals)) and len(set(vals)) > 1
            txt = (de(v, dg) if dg else str(round(v))) + (' %' if lab == 'Quote' else '')
            cells += f'<td style="{("color:" + G + ";") if best else ""}{"font-weight:900" if best else ""}">{txt}</td>'
        rr_ += f'<tr class="{"me" if i == 0 else ""}"><td class="lb"><b>{x["nm"]}</b><small>{x["season"]} · {x["team"]}</small></td>{cells}</tr>'
    return f'<div class="du"><div class="dt">{title}</div><table><tr><th></th>{hd}</tr>{rr_}</table><div class="dn">{note}</div></div>'


POS0 = {r['player']: r['position'] for r in H0.get('roster', []) if r.get('team') == FOC}
POS1 = {r['player']: r['position'] for r in m['roster'] if r['team'] == FOC}
def posg(pos_):
    g1 = sum((r['stats'].get('goalsScored') or 0) for r in m['field'] if r['team'] == FOC and POS1.get(r['player']) == pos_) / NG
    g0 = sum((r.get('goalsScored') or 0) for r in H0['field'] if r.get('team_id') == FOC and POS0.get(r['spieler_id']) == pos_) / 34
    return g0, g1


gud, ste = prof('Gudjonsson', 'now'), prof('Steinhauser', 'old')
zec, sol = prof('Zechel', 'now'), prof('Solstad', 'old')
hey, orl, mic = prof('Heymann', 'now'), prof('Orlov', 'old'), prof('Michalczik', 'old')
for p_, n_ in ((gud, 'Gudjonsson'), (ste, 'Steinhauser'), (zec, 'Zechel'), (sol, 'Solstad'), (hey, 'Heymann'), (orl, 'Orlov'), (mic, 'Michalczik')):
    if p_: p_['nm'] = n_
blk = ('Blocks/Sp.', lambda p: pg_(p, 'blocks'), 2, True)
sev = ('7m/Sp.', lambda p: pg_(p, 'sevenMetreGoalsScored'), 2, True)
fbk = ('Gegenst./Sp.', lambda p: pg_(p, 'fastBreakGoalsScored'), 2, True)
body = '<div class="flow" style="position:absolute;top:320px;left:50px;right:50px;display:flex;flex-direction:column;gap:16px">'
if gud and ste:
    body += duel('Rechtsaußen', gud, [ste], f'Gudjonsson trifft besser, wirft aber nur halb so oft und teilt sich die Position mit Weber. Alle Rechtsaußen zusammen: {de(posg("RW")[0])} → {de(posg("RW")[1])} Tore pro Spiel. Vor allem Steinhausers 7m-Tore fehlen.', (sev, fbk))
if zec and sol:
    body += duel('Kreis hinter Fischer', zec, [sol], f'Gleiche Wurfquote, etwas weniger Tore, höherer HPI. Alle Kreisläufer zusammen: {de(posg("P")[0])} → {de(posg("P")[1])} Tore pro Spiel; auch Fischer trifft seltener.')
if hey and orl and mic:
    body += duel('Linker Rückraum', hey, [orl, mic], 'Heymann bringt klar mehr als Orlov und blockt viel. Michalczik war in der Vorsaison dagegen ein Spielmacher mit über 4 Assists pro Spiel. Diese Vorlagen fehlen auf links.', (blk,))
body += '</div>'
pages['17_neuzugaenge'] = page('Saisonanalyse · Kader', 'Neu gegen Vorgänger', 'Die Neuzugänge im Vergleich mit ihren Vorgängern aus 2025/26', body,
                               '.du{background:#141414;border:1px solid #262626;border-radius:18px;padding:14px 18px}.du .dt{font-size:20px;font-weight:900;color:' + G + ';letter-spacing:2px;text-transform:uppercase;margin-bottom:6px}'
                               '.du table{width:100%;border-collapse:collapse;font-size:21px;font-variant-numeric:tabular-nums}.du th{font-size:13px;color:#8a8a8a;text-transform:uppercase;letter-spacing:1px;text-align:right;padding:2px 6px;font-weight:600}'
                               '.du td{text-align:right;padding:6px 6px;border-top:1px solid #232323}.du td.lb{text-align:left}.du td.lb b{font-size:21px}.du td.lb small{display:block;font-size:13px;color:#8a8a8a}.du .dn{font-size:17px;color:#cfcfcf;margin-top:8px;line-height:1.38}')
info['neuVsVorgaenger'] = {x['nm']: {lab: round(fn(x), 2) for lab, fn, _, _ in METR} for x in (gud, ste, zec, sol, hey, orl, mic) if x}

# ------------------------------------------------------------------ 18 Was fehlt
r_kp = rank(lambda t: mean([sum(k['prev'] for k in g['keepers'].values()) for g in LG[t]]))
r_h2 = rank(lambda t: mean([g['h2'] for g in LG[t]]))
r_st = rank(lambda t: mean([g['steals'] for g in LG[t]]))
def tconv(t, k):
    a = sum(g['types'].get(k, [0, 0])[0] for g in LG[t]); return sum(g['types'].get(k, [0, 0])[1] for g in LG[t]) / max(1, a)
r_bt = rank(lambda t: tconv(t, 'breakthrough')); r_wg = rank(lambda t: tconv(t, 'wing'))
fu = info['crunch']['fuehrung']
fuG = [g for g in CG if g['cls'] == 'fuehrung']; fuP = sum(2 if g['end'] > 0 else 1 if g['end'] == 0 else 0 for g in fuG)
items = [
    ('Torhüter auf Ligaschnitt', f'{sg(r_kp[1] * NG, 0)} Tore', f'{sg(r_kp[1], 2)} verhinderte Tore pro Spiel, Platz {r_kp[0]} von {len(TEAMS)}. Über die Saison fehlen so rund {round(-r_kp[1] * NG)} Tore auf einen Torhüter mit ±0.'),
    ('Führungen nach Hause bringen', f'{sg(fu["diff"][0] or 0)}', f'Tordifferenz pro Spiel in den letzten 15 Minuten nach einer Führung ab 4 Toren ({fu["n"]} Spiele, Platz {fu["diff"][1]} von {crank("fuehrung", "diff")[1]}). Aus diesen Spielen kamen nur {fuP} von {2 * len(fuG)} Punkten.'),
    ('Tempo zurück', f'{de(mean([g["steals"] for g in S0]))} → {de(mean([g["steals"] for g in S1]))}', f'Ballgewinne pro Spiel, Start gegen danach. Über die Saison noch Platz {r_st[0]}, aber der Trend zeigt klar nach unten. Ohne Ballgewinne keine einfachen Gegenstoßtore.'),
    ('Durchbrüche und Außen verwerten', f'{round(100 * r_bt[1])}/{round(100 * r_wg[1])} %', f'Quote bei Durchbruch (Platz {r_bt[0]}) und Außenwurf (Platz {r_wg[0]}). Die Chancen sind da, sie werden zu selten genutzt.'),
    ('Zweite Halbzeit', f'{sg(r_h2[1])}', f'Tordifferenz pro Spiel nach der Pause, Platz {r_h2[0]}. Seit Spieltag {A_.start + 1}: {sg(h2(S1))}.'),
    ('Ein zweiter Spielmacher', f'{de(pg_(prof("Michalczik", "now"), "assists"), 1) if prof("Michalczik", "now") else "–"}', 'Assists pro Spiel von Michalczik, in der Vorsaison über 4. Neben Tissier fehlt ein zweiter Spieler, der den Angriff lenkt.'),
]
body = ('<div class="flow" style="position:absolute;top:330px;left:64px;right:64px;display:flex;flex-direction:column;gap:11px">' +
        ''.join(f'<div class="wf"><div class="n">{i + 1}</div><div><div class="t">{t_}</div><div class="x">{x_}</div></div><div class="v">{v_}</div></div>' for i, (t_, v_, x_) in enumerate(items)) + '</div>')
pages['18_was_fehlt'] = page('Saisonanalyse · Ausblick', 'Was fehlt?', f'Sechs Stellschrauben, damit {NAME} wieder in die Spur kommt', body,
                             '.wf{display:grid;grid-template-columns:54px 1fr 210px;gap:16px;align-items:center;background:#141414;border:1px solid #262626;border-radius:18px;padding:12px 20px}'
                             '.wf .n{width:46px;height:46px;border-radius:50%;background:' + G + ';color:#0a0a0a;font-weight:900;font-size:24px;display:flex;align-items:center;justify-content:center}'
                             '.wf .t{font-size:24px;font-weight:900}.wf .x{font-size:17px;color:#cfcfcf;line-height:1.35;margin-top:3px}.wf .v{white-space:nowrap;font-size:32px;font-weight:900;text-align:right;color:' + RED + '}')


# ------------------------------------------------------------------ 19 Kader 2027/28
def lp(key):
    p = next((p for p in m['players'] if key in re.sub(r'\s+', ' ', p['name'])), None)
    if not p:
        return None
    s = next((r['stats'] for r in m['field'] if r['player'] == p['id']), {}); mn = mins(s.get('timeOnPlayingField'))
    age = (datetime(2026, 12, 22) - datetime.fromisoformat(p['dob'])).days // 365 if p.get('dob') else None
    team = next((short(TM[r['team']]) for r in m['roster'] if r['player'] == p['id']), '')
    return dict(age=age, team=team, g=s.get('goalsScored') or 0, sh=s.get('shots') or 0, ast=s.get('assists') or 0, mn=mn, hpi=HPn.get(p['id']))


def ptxt(key, nm_):
    p = lp(key)
    if not p:
        return nm_
    q = round(100 * p['g'] / p['sh']) if p['sh'] else 0
    return f'<b>{nm_}</b> <small>{p["age"]} J. · {p["team"]} · {p["g"]}/{p["sh"]} Tore ({q} %) · HPI {de(p["hpi"] or 0)}</small>'


kprev = defaultdict(float)
for g in Gm:
    for nm_, k in g['keepers'].items():
        kprev[nm_] += k['prev']
kp_b = next((v for k, v in kprev.items() if 'Birlehm' in k), 0)
bRk = next((krank.index(k) + 1 for k in krank if 'Birlehm' in k[0] and k[1] == FOC), '–')
rowsK = [
    ('TW', 'Gade', 'Bergmann (Schaffhausen)', f'Birlehm bleibt bislang. Er liegt bei {sg(kp_b)} verhinderten Toren, Ligaschnitt wäre 0. Ein Gespann mit Bergmann trägt nur, wenn einer der beiden deutlich über Schnitt hält.', ''),
    ('RR', 'Uscins (PSG)', 'Aspenbäck (Löwen)', ptxt('Aspenb', 'Aspenbäck') + '<br>' + ptxt('Uscins', 'Uscins zum Vergleich'), 'Aspenbäck trifft sehr effizient, spielt in Mannheim aber wenig. Dahinter fällt Poulsen ab: ' + ptxt('Poulsen', 'Poulsen').split('<small>')[1].replace('</small>', '') + '.'),
    ('KM', 'Fischer (Kiel)', 'Seesing? (Gerücht)', ptxt('Seesing', 'Seesing') + '<br>' + ptxt('Justus Fischer', 'Fischer zum Vergleich'), 'Seesing wäre vom Profil der passende Ersatz: jung, sehr hohe Quote, deutlich über xG.'),
]
body = '<div class="flow" style="position:absolute;top:320px;left:56px;right:56px;display:flex;flex-direction:column;gap:11px">'
for pos_, out_, in_, t1, t2 in rowsK:
    body += (f'<div class="kp"><div class="pos">{pos_}</div><div class="io"><div><span class="o">Weg</span>{out_}</div><div><span class="i">Neu</span>{in_}</div></div>'
             f'<div class="tx">{t1}{"<div style=margin-top:4px;color:#bdbdbd>" + t2 + "</div>" if t2 else ""}</div></div>')
body += ('<div class="sx" style="margin-top:12px">Wo die Daten noch ein Upgrade nahelegen</div>'
         f'<div class="up"><b>Zweiter Torhüter</b> Birlehm ist mit Platz {bRk} von {len(elig)} bei den verhinderten Toren der größte Hebel. Wenn Bergmann die Nummer 1 wird, braucht es dahinter einen stabileren Partner.</div>'
         '<div class="up"><b>Rechter Rückraum</b> Mit Uscins geht der Hauptschütze. Poulsen trifft unter 50 % und hat den schwächsten Crunchtime-Wert im Kader. Ein zweiter Rechtshänder neben Aspenbäck wäre sinnvoll.</div>'
         '<div class="up"><b>Spielmacher neben Tissier</b> Michalczik kommt nur noch auf rund die Hälfte seiner Vorlagen aus 2025/26. Ein zweiter Lenker würde Tissier entlasten, wenn er ausfällt.</div>'
         '<div style="font-size:16px;color:#8f8f8f;margin-top:8px">Nur Leistungsdaten der laufenden Saison. Vertragslaufzeiten und Gehälter sind nicht berücksichtigt; das ist keine Aussage darüber, wer gehen muss.</div></div>')
pages['19_kader'] = page('Saisonanalyse · Ausblick', 'Kader 2027/28', 'Feststehende Wechsel und wo die Daten nachlegen würden', body,
                         '.kp{display:grid;grid-template-columns:76px 280px 1fr;gap:14px;align-items:center;background:#141414;border:1px solid #262626;border-radius:18px;padding:12px 16px}'
                         '.kp .pos{font-size:30px;font-weight:900;color:' + G + ';text-align:center}.kp .io div{font-size:19px;font-weight:700;margin:3px 0}.kp .io span{display:inline-block;width:52px;font-size:13px;font-weight:800;letter-spacing:1px;text-transform:uppercase}'
                         '.kp .o{color:' + RED + '}.kp .i{color:' + G + '}.kp .tx{font-size:16px;line-height:1.4;color:#e5e5e5}.kp .tx b{font-size:17px}.kp .tx small{font-size:15px;color:#bdbdbd}'
                         '.up{background:#141414;border-left:5px solid ' + G + ';border-radius:12px;padding:10px 16px;margin-bottom:8px;font-size:17px;line-height:1.4;color:#d6d6d6}.up b{color:#fff;margin-right:6px}')


# ------------------------------------------------------------------ 20 Fazit
pg_s0 = sum(g['pts'] for g in S0); pg_s1 = sum(g['pts'] for g in S1)
body = (f'<div class="flow" style="position:absolute;top:335px;left:64px;right:64px;display:flex;flex-direction:column;gap:12px">'
        f'<div class="fz"><div class="q">Warum ist {NAME} so schwach?</div><div class="a">Bei den Chancen ist {NAME} kein Abstiegskandidat, sondern Platz {info["xgDiffRang"]} der Liga. '
        f'Die Punkte gehen an zwei Stellen verloren: im Tor ({sg(sum(sum(k["prev"] for k in g["keepers"].values()) for g in Gm))} verhinderte Tore) und bei der Verwertung von Durchbrüchen und Außenwürfen. '
        f'Aus den Chancen wären rund {de(xp[FOC], 0)} Punkte zu erwarten gewesen, es sind {pts[FOC]}.</div></div>'
        f'<div class="fz"><div class="q">Warum hält der Einbruch an?</div><div class="a">Nach Spieltag {A_.start} kamen mehrere Dinge zusammen: Tissier fiel fünf Spiele aus, '
        f'das Programm wurde schwerer, Ballgewinne und Gegenstöße halbierten sich, und die Torhüter halten seit Spieltag {A_.start + 1} {sg(kp_team(S1), 2)} Tore pro Spiel unter Erwartung, '
        f'vor allem nach der Pause. Ohne die leichten Tempo-Tore kann {NAME} diesen Rückstand nicht mehr ausgleichen. So wurden enge Spiele und Führungen reihenweise zu Remis und Niederlagen.</div></div>'
        f'<div class="fz"><div class="q">Was Mut macht</div><div class="a">Die Chancen-Bilanz ist auch seit Spieltag {A_.start + 1} gegnerbereinigt noch leicht positiv ({sg(mean([g["xg"] - g["xga"] + g["oppX"] for g in S1]))}). '
        f'Nach erwarteten Punkten stünde {NAME} auf Platz {info["xPlatz"]}. Mit Torhüterleistungen auf Ligaschnitt und dem Tempo des Saisonstarts ist der Kader deutlich besser als der Tabellenplatz.</div></div>'
        f'<div class="fz"><div class="q">Was im Sommer zählt</div><div class="a">Mit Uscins und Fischer gehen zwei Leistungsträger. Aspenbäck und, falls er kommt, Seesing passen vom Profil. Der größte Hebel bleibt aber das Tor: Bergmann muss die Lücke schließen, die die Torhüter in dieser Saison gerissen haben.</div></div></div>')
pages['20_fazit'] = page('Saisonanalyse · Fazit', 'Die Antworten', f'{NAME} nach {NG} Spielen', body,
                         '.fz{background:#141414;border:1px solid #262626;border-radius:22px;padding:16px 24px}.fz .q{font-size:25px;font-weight:900;color:' + G + ';margin-bottom:6px}.fz .a{font-size:20px;line-height:1.45;color:#e5e5e5}')

with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350}); files = []
    for k, html in pages.items():
        pg.set_content(html); pg.wait_for_timeout(250); f = OUT / f'7scouting_saisonanalyse_{NAME.lower()}_{k}.png'; pg.screenshot(path=str(f)); files.append(str(f))
    b.close()
info['dateien'] = files
print(json.dumps(info, ensure_ascii=False, indent=1, default=str))
