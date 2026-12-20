"""Hinrunden-Bilanz (7Scouting-Design) eines HBL-Teams als Instagram-Serie (1080×1350).

    python3 scripts/hinrunde.py --team Hannover --out <Ordner> [--spiele 17]

Bilder: 01 Titel · 02 Bilanz und Tabellenverlauf · 03 alle Spiele mit Team Score · 04 Kennzahlen mit Ligarang
        05 Spielphasen · 06 xG-Bilanz · 07 Torschützen und Vorlagen · 08 Torhüter (mit xG verhindert)
        09 HPI-Ranking · 10 Vergleich zur Vorsaison · 11 Highlights
Spielerzahlen von der HBL (wie in den Spielerbilanzen), Phasen aus Sportradar, xG aus data/xg.json.
"""
import argparse, base64, json, os, re, sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
G = '#22c55e'; RED = '#ef4444'
ap = argparse.ArgumentParser()
ap.add_argument('--team', default='Hannover')
ap.add_argument('--out', required=True)
ap.add_argument('--spiele', type=int, default=17, help='Spiele der Hinrunde')
ap.add_argument('--foto', help='Mannschaftsfoto für die Titelseite')
ap.add_argument('--fokusy', type=float, default=8, help='vertikale Bildposition in Prozent')
ap.add_argument('--stand', default=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y'))
A_ = ap.parse_args()
OUT = Path(A_.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT / 'site')

m = json.load(open('data/main.json')); t = json.load(open('data/timeline-stats.json'))
idx = {x['id']: x for x in json.load(open('data/match-reports/index.json'))}
TM = {x['id']: x['name'] for x in m['teams']}
FOC = next(i for i in TM if A_.team.lower() in TM[i].lower())
tm = t['teamMap']; inv = {v: k for k, v in tm.items()}; S = tm[FOC]
icon = Path('icon.svg').read_text()
crest = lambda i: 'data:image/png;base64,' + base64.b64encode(open(f'assets/crests/{i}.png', 'rb').read()).decode()
de = lambda v, d=1: f'{v:.{d}f}'.replace('.', ',')
sg = lambda v: ('+' if v > 0 else ('−' if v < 0 else '±')) + str(abs(v))

# Kurzname aus der Vorschau übernehmen
src = (ROOT / 'scripts/spielvorschau.py').read_text()
exec(src[src.index('SHORT = ['):src.index('focus = [')])
exec(src[src.index("CSS = f'''"):src.index('def page(')])
exec(src[src.index('def cell_color'):src.index('pages = {}')])
SH = lambda i: short(TM[i])

def page(kick_, title, sub, body, extra=''):
    return f'''<html><head><style>{CSS}{extra}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick_}</div><h1>{title}<div class="sub">{sub}</div></h1>{body}
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''

# ------------------------------------------------------------------ Spiele (Sportradar, vollständig)
G_ = []
for gid, g in t['teamScores']['games'].items():
    if gid not in idx: continue
    for side in ('home', 'away'):
        G_.append(dict(gid=gid, date=idx[gid]['date'], side=side, **g[side]))
G_.sort(key=lambda x: x['date'])
mine = [x for x in G_ if x['team'] == S][:A_.spiele]
N = len(mine); END = mine[-1]['date']

def table(until):
    tb = defaultdict(lambda: [0, 0, 0, 0])
    for x in G_:
        if x['date'] > until: continue
        r = tb[x['team']]; gf, ga = x['result']; r[0] += 1; r[2] += gf; r[3] += ga; r[1] += 2 if gf > ga else (1 if gf == ga else 0)
    order = sorted(tb, key=lambda s: (-tb[s][1], -(tb[s][2] - tb[s][3]), -tb[s][2]))
    return tb, order
tb, order = table(END)
pos = order.index(S) + 1; sp, pts, gf, ga = tb[S]
res = lambda x: 'S' if x['result'][0] > x['result'][1] else ('U' if x['result'][0] == x['result'][1] else 'N')
W = sum(res(x) == 'S' for x in mine); D = sum(res(x) == 'U' for x in mine); L = N - W - D
home = [x for x in mine if x['side'] == 'home']; away = [x for x in mine if x['side'] == 'away']
rec = lambda L_: f"{sum(res(x)=='S' for x in L_)}-{sum(res(x)=='U' for x in L_)}-{sum(res(x)=='N' for x in L_)}"
hp = lambda L_: sum(2 if res(x) == 'S' else (1 if res(x) == 'U' else 0) for x in L_)
traj = [table(x['date'][:10] + 'T23:59')[1].index(S) + 1 for x in mine]
tsc = t['teamScores']['teams']; ts_rank = 1 + sum(v['score'] > tsc[S]['score'] for v in tsc.values())
info = {'team': TM[FOC], 'spiele': N, 'platz': pos, 'punkte': f'{pts}:{2*sp-pts}', 'bilanz': f'{W}-{D}-{L}', 'tore': f'{gf}:{ga}',
        'heim': rec(home), 'auswaerts': rec(away), 'teamScore': round(tsc[S]['score'], 1), 'teamScoreRang': ts_rank, 'tabellenverlauf': traj}
pages = {}

# ------------------------------------------------------------------ 01 Titel
poster = f'''.glow{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 45% at 50% 50%,rgba(34,197,94,.30),rgba(34,197,94,0) 70%)}}
.pb{{position:absolute;left:30px;right:30px;text-align:center;font-weight:900;letter-spacing:-6px;line-height:.86;text-transform:uppercase;white-space:nowrap}}
.pk{{position:absolute;top:170px;left:0;right:0;text-align:center;font-size:30px;font-weight:800;letter-spacing:8px;color:{G};text-transform:uppercase}}
.pc0{{position:absolute;top:440px;left:390px;width:300px;height:300px;background:#fff;border-radius:60px;display:flex;align-items:center;justify-content:center;box-shadow:0 30px 80px rgba(0,0,0,.6)}}.pc0 img{{width:236px;height:236px;object-fit:contain}}
.stats{{position:absolute;top:1050px;left:64px;right:64px;display:grid;grid-template-columns:repeat(4,1fr);gap:16px}}
.stats div{{background:#161616;border:1px solid #262626;border-radius:20px;padding:16px 10px;text-align:center}}.stats b{{display:block;font-size:46px;font-weight:900;letter-spacing:-1px}}.stats small{{font-size:19px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}}'''
pages['01_titel'] = f'''<html><head><style>{CSS}{poster}</style></head><body><div class="glow"></div>
<div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="pk">Saison 2026/27 · Halbzeitbilanz</div><div class="pb" style="top:250px;font-size:176px">Hinrunde</div>
<div class="pc0"><img src="{crest(FOC)}"></div><div class="pb" style="top:820px;font-size:170px;color:{G}">{SH(FOC)}</div>
<div class="stats"><div><b>{pos}.</b><small>Platz</small></div><div><b>{pts}:{2*sp-pts}</b><small>Punkte</small></div><div><b>{W}-{D}-{L}</b><small>S-U-N</small></div><div><b>{sg(gf-ga)}</b><small>Tore</small></div></div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div>
<script>document.querySelectorAll('.pb').forEach(e=>{{let f=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth&&f>60){{f-=4;e.style.fontSize=f+'px'}}}})</script></body></html>'''

if A_.foto:
    import mimetypes
    fp = Path(A_.foto).resolve(); mime = mimetypes.guess_type(str(fp))[0] or 'image/png'
    photo = f'data:{mime};base64,' + base64.b64encode(fp.read_bytes()).decode()
    tcss = (f'body{{background:#0a0a0a}}.ph{{position:absolute;left:0;top:0;width:1080px;height:880px;object-fit:cover;object-position:50% {A_.fokusy}%}}'
            '.fade{position:absolute;left:0;right:0;top:470px;height:420px;background:linear-gradient(180deg,rgba(10,10,10,0),rgba(10,10,10,.85) 65%,#0a0a0a)}'
            '.topfade{position:absolute;left:0;right:0;top:0;height:200px;background:linear-gradient(180deg,rgba(10,10,10,.8),rgba(10,10,10,0))}'
            f'.tk{{position:absolute;left:64px;top:745px;font-size:28px;font-weight:800;letter-spacing:6px;color:{G};text-transform:uppercase}}'
            '.nm{position:absolute;left:58px;right:40px;top:790px;font-size:120px;font-weight:900;letter-spacing:-5px;line-height:.92;text-transform:uppercase;white-space:nowrap}'
            f'.nm span{{color:{G}}}.ps{{position:absolute;left:64px;top:1015px;font-size:30px;color:#cfcfcf;display:flex;align-items:center;gap:14px}}.ps img{{width:44px;height:44px;background:#fff;border-radius:10px;padding:3px}}'
            '.stats{position:absolute;top:1085px;left:64px;right:64px;display:grid;grid-template-columns:repeat(4,1fr);gap:14px}'
            '.stats div{background:#161616;border:1px solid #262626;border-radius:20px;padding:14px 8px;text-align:center}.stats b{display:block;font-size:44px;font-weight:900;letter-spacing:-1px}.stats small{font-size:17px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}')
    pages['01_titel'] = f'''<html><head><style>{CSS}{tcss}</style></head><body><img class="ph" src="{photo}"><div class="topfade"></div><div class="fade"></div>
<div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="tk">Saison 2026/27 · Halbzeitbilanz</div><div class="nm">Hinrunde<br><span>{SH(FOC)}</span></div>
<div class="ps"><img src="{crest(FOC)}">{TM[FOC]} · {N} Spiele · Heim {rec(home)} · Auswärts {rec(away)}</div>
<div class="stats"><div><b>{pos}.</b><small>Platz</small></div><div><b>{pts}:{2*sp-pts}</b><small>Punkte</small></div><div><b>{W}-{D}-{L}</b><small>S-U-N</small></div><div><b>{sg(gf-ga)}</b><small>Tore</small></div></div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div>
<script>const e=document.querySelector('.nm');let f=120;while(e.scrollWidth>e.clientWidth&&f>60){{f-=4;e.style.fontSize=f+'px'}}</script></body></html>'''

# ------------------------------------------------------------------ 02 Bilanz + Tabellenverlauf
w, h, x0, y0 = 952, 330, 40, 20
X = lambda k: x0 + k * (w - x0 - 20) / max(1, N - 1); Y = lambda p: y0 + (p - 1) * (h - y0 - 30) / 17
poly = ' '.join(f'{X(k):.0f},{Y(p):.0f}' for k, p in enumerate(traj))
grid = ''.join(f'<line x1="{x0}" x2="{w-10}" y1="{Y(p):.0f}" y2="{Y(p):.0f}" stroke="#262626"/><text x="{x0-12}" y="{Y(p)+6:.0f}" fill="#7a7a7a" font-size="17" text-anchor="end">{p}</text>' for p in (1, 6, 12, 18))
dots = ''.join(f'<circle cx="{X(k):.0f}" cy="{Y(p):.0f}" r="7" fill="{ {"S": G, "U": "#9a9a9a", "N": RED}[res(mine[k])] }"/><text x="{X(k):.0f}" y="{h-2}" fill="#7a7a7a" font-size="16" text-anchor="middle">{k+1}</text>' for k, p in enumerate(traj))
chart = f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{grid}<polyline points="{poly}" fill="none" stroke="#e8e8e8" stroke-width="3"/>{dots}</svg>'
box = lambda lab, v, sub: f'<div class="hh" style="padding:18px 8px"><small>{lab}</small><b style="font-size:40px">{v}</b><small>{sub}</small></div>'
body = f'''<div style="position:absolute;top:380px;left:64px;right:64px;display:grid;grid-template-columns:repeat(4,1fr);gap:14px">
{box('Platz', f'{pos}.', f'{pts}:{2*sp-pts} Punkte')}{box('Tore', f'{gf}:{ga}', f'Ø {de(gf/N)} : {de(ga/N)}')}{box('Heim', rec(home), f'{hp(home)} von {2*len(home)} Punkten')}{box('Auswärts', rec(away), f'{hp(away)} von {2*len(away)} Punkten')}</div>
<div class="sec" style="top:610px">Tabellenplatz nach jedem Spiel · Punkt = Ergebnis (grün S, grau U, rot N)</div>
<div style="position:absolute;top:660px;left:64px">{chart}</div>
<div class="note" style="top:1030px;font-size:26px;color:#d6d6d6">Bester Platz: <b style="color:#fff">{min(traj)}.</b> (nach Spiel {traj.index(min(traj))+1}) · schlechtester: <b style="color:#fff">{max(traj)}.</b> (nach Spiel {len(traj)-traj[::-1].index(max(traj))}). Ø Team Score {de(tsc[S]['score'])}, Platz {ts_rank} der Liga.</div>'''
pages['02_bilanz'] = page('Hinrunde · Bilanz', 'Die Halbzeitbilanz', f'{N} Spiele · {W} Siege · {D} Remis · {L} Niederlagen', body)

# ------------------------------------------------------------------ 03 alle Spiele
COL = {'S': G, 'U': '#9a9a9a', 'N': RED}
rows = ''
for k, x in enumerate(mine):
    o = inv[x['opp']]; r = res(x); bg, fg = cell_color((x['score'] - x['season']) / 12)
    rows += f'''<div class="gr"><span class="nr">{k+1}</span><span class="chip" style="background:{COL[r]};width:34px;height:34px;font-size:19px">{r}</span>
<span class="opp"><img src="{crest(o)}">{'vs.' if x['side']=='home' else 'in'} {SH(o)}</span><b>{x['result'][0]}:{x['result'][1]}</b><span class="ts" style="background:{bg};color:{fg}">{de(x['score'])}</span></div>'''
gcss = '''.gr{display:grid;grid-template-columns:40px 46px 1fr 110px 96px;align-items:center;background:#161616;border-radius:12px;padding:5px 16px;margin-bottom:6px;font-size:23px}
.gr .nr{color:#7a7a7a;font-size:19px}.gr .opp{color:#ddd;display:flex;align-items:center;gap:12px}.gr .opp img{width:30px;height:30px;background:#fff;border-radius:7px;padding:2px;object-fit:contain}
.gr b{text-align:right;font-variant-numeric:tabular-nums}.gr .ts{justify-self:end;border-radius:9px;padding:2px 10px;font-weight:800;font-size:20px}'''
body = f'''<div style="position:absolute;top:340px;left:64px;right:64px">{rows}</div>
<div class="note" style="top:1222px;font-size:18px">Rechts: Team Score des Spiels (0–100), grün = über, rot = unter dem Saisonschnitt ({de(tsc[S]['score'])}).</div>'''
pages['03_spiele'] = page('Hinrunde · Ergebnisse', 'Alle Spiele', 'Ergebnis und Team Score je Spiel', body, gcss).replace('top:212px', 'top:200px')

# ------------------------------------------------------------------ 04 Kennzahlen
MET = [('Team Score', None, True, 1), ('Tore pro Spiel', 'goals', True, 1), ('Gegentore pro Spiel', 'conceded', False, 1),
       ('Wurfquote', 'shootPct', True, 1), ('Paradenquote', 'savePct', True, 1), ('Technische Fehler / Spiel', 'errors', False, 1),
       ('Ballgewinne / Spiel', 'steals', True, 1), ('Gegenstoßtore / Spiel', 'fastGoals', True, 1), ('7-Meter-Quote', 'sevenPct', True, 1),
       ('Zeitstrafen / Spiel', 'suspensions', False, 1)]
pct = {'shootPct', 'savePct', 'sevenPct'}
val = lambda s, k: tsc[s]['score'] if k is None else t['teams'][s]['metrics'][k]
rows = ''; info['kennzahlen'] = {}
for lab, k, hi, dd in MET:
    allv = [val(s, k) for s in t['teams']]; v = val(S, k); r = 1 + sum((w_ > v) if hi else (w_ < v) for w_ in allv); bg, fg = rank_col(r)
    avg = sum(allv) / len(allv); u = ' %' if k in pct else ''
    rows += f'<tr><td class="lab">{lab}</td><td><b>{de(v, dd)}{u}</b></td><td style="color:#8a8a8a">{de(avg, dd)}{u}</td><td class="rk" style="background:{bg};color:{fg}">{r}.</td></tr>'
    info['kennzahlen'][lab] = [round(v, 1), r]
body = f'''<table class="kt" style="top:370px"><tr><th></th><th>{SH(FOC)}</th><th>Liga Ø</th><th>Rang</th></tr>{rows}</table>
<div class="note" style="top:1150px">Rang unter 18 Teams. Grün: oberes Drittel, hell: Mittelfeld, rot: unteres Drittel.</div>'''
pages['04_kennzahlen'] = page('Hinrunde · Kennzahlen', 'Die Hinrunde in Zahlen', 'Werte pro Spiel und Ligarang', body)

# ------------------------------------------------------------------ 05 Spielphasen
PH = ['0–10', '10–20', '20–30', '30–40', '40–50', '50–60']
diff = lambda s, j: t['teams'][s]['phaseGoals'][j] - t['teams'][s]['phaseAgainst'][j]
cells = ''; info['phasen'] = {}
for j, p in enumerate(PH):
    v = diff(S, j); r = 1 + sum(diff(s, j) > v for s in t['teams']); bg, fg = rank_col(r)
    gf_, ga_ = t['teams'][S]['phaseGoals'][j], t['teams'][S]['phaseAgainst'][j]
    cells += f'<td style="background:{bg};color:{fg}"><b>{sg(v)}</b><small>{gf_}:{ga_}<br>Platz {r}</small></td>'
    info['phasen'][p] = [v, r]
best = max(range(6), key=lambda j: diff(S, j)); worst = min(range(6), key=lambda j: diff(S, j))
h1 = sum(diff(S, j) for j in range(3)); h2 = sum(diff(S, j) for j in range(3, 6))
body = f'''<table class="pt" style="top:400px"><tr>{''.join(f'<th>{p}<br><small>Min.</small></th>' for p in PH)}</tr><tr>{cells}</tr></table>
<div class="note" style="top:760px;font-size:30px;color:#d6d6d6;line-height:1.6">Stärkste Phase: <b style="color:{G}">Minute {PH[best]}</b> ({sg(diff(S,best))}).<br>
Schwächste Phase: <b style="color:{RED}">Minute {PH[worst]}</b> ({sg(diff(S,worst))}).<br>
Erste Halbzeit: <b style="color:#fff">{sg(h1)}</b> · zweite Halbzeit: <b style="color:#fff">{sg(h2)}</b>.</div>
<div class="note" style="top:1150px;font-size:20px">Tordifferenz aller {N} Spiele je 10-Minuten-Abschnitt, darunter Tore:Gegentore. Platz = Rang unter 18 Teams.</div>'''
pages['05_phasen'] = page('Hinrunde · Spielphasen', 'Wann {} trifft'.format(SH(FOC)), 'Tordifferenz je Spielphase', body, '.pt td{padding:30px 4px}.pt td b{font-size:50px}.pt td small{font-size:20px}')

# ------------------------------------------------------------------ 06 xG-Bilanz
XGD = json.load(open('data/xg.json')); xt = {x['id']: x for x in XGD['teams']}
XM = [('Tore pro Spiel', lambda x: x['goals'] / x['games'], True, False), ('xG pro Spiel', lambda x: x['xg'] / x['games'], True, False),
      ('Tore − xG pro Spiel', lambda x: (x['goals'] - x['xg']) / x['games'], True, True), ('xGOT pro Spiel', lambda x: x['xgot'] / x['otGames'], True, False),
      ('Gegentore pro Spiel', lambda x: x['ga'] / x['gaGames'], False, False), ('xG gegen pro Spiel', lambda x: x['xga'] / x['gaGames'], False, False),
      ('Gegentore − xG gegen', lambda x: (x['ga'] - x['xga']) / x['gaGames'], False, True), ('xGOT gegen pro Spiel', lambda x: x['xgota'] / x['otGames'], False, False)]
fsg = lambda v: (('+' if v > 0 else '') + de(v, 2)).replace('-', '−')
rows = ''; info['xg'] = {}
for lab, f, hi, sgn in XM:
    allv = [f(x) for x in xt.values()]; v = f(xt[FOC]); r = 1 + sum((w_ > v + 1e-9) if hi else (w_ < v - 1e-9) for w_ in allv); bg, fg = rank_col(r)
    av = sum(allv) / len(allv)
    rows += f'<tr><td class="lab">{lab}</td><td><b>{fsg(v) if sgn else de(v)}</b></td><td style="color:#8a8a8a">{fsg(av) if sgn else de(av)}</td><td class="rk" style="background:{bg};color:{fg}">{r}.</td></tr>'
    info['xg'][lab] = [round(v, 2), r]
xp = sorted([x for x in XGD['players'] if x['team'] == FOC and x['shots'] >= 30], key=lambda x: -x['diff'])
def xrow(x):
    c = G if x['diff'] > 0 else RED
    return (f'<div class="ap" style="grid-template-columns:1fr auto"><span>{x["name"]}<br><i style="font-size:19px">{x["goals"]} Tore bei {de(x["xg"])} xG · {x["shots"]} Würfe</i></span>'
            f'<span style="font-size:32px;font-weight:900;color:{c}">{(("+" if x["diff"] > 0 else "") + de(x["diff"])).replace("-", "−")}</span></div>')
up = [x for x in xp if x['diff'] > 0][:3]; dn = [x for x in xp if x['diff'] < 0][-3:][::-1]
info['xgSpieler'] = {'ueber': [(x['name'], x['diff']) for x in up], 'unter': [(x['name'], x['diff']) for x in dn]}
body = (f'<table class="kt" style="top:350px;font-size:25px;border-spacing:0 7px"><tr><th></th><th>{SH(FOC)}</th><th>Liga Ø</th><th>Rang</th></tr>{rows}</table>'
        f'<div style="position:absolute;top:850px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:26px">'
        f'<div><div class="sec2">Besser als erwartet</div>{"".join(xrow(x) for x in up)}</div><div><div class="sec2">Schlechter als erwartet</div>{"".join(xrow(x) for x in dn)}</div></div>'
        f'<div class="note" style="top:1222px;font-size:17px">xG = erwartete Tore aus allen Würfen je Abschlussart (Ligaquoten 2023/24–2026/27), xGOT = nur Würfe aufs Tor. Spieler ab 30 Würfen; Wert = Tore − xG.</div>')
pages['06_xg'] = page('Hinrunde · Expected Goals', 'Chancen und Verwertung', 'Tore gegen xG, vorne und hinten', body, '.kt td{padding:8px 18px}.kt td.rk{width:96px;padding:5px 8px}')

# ------------------------------------------------------------------ 07 Torschützen + Vorlagen (HBL)
PN = {x['id']: re.sub(r'\s+', ' ', x['name']) for x in m['players']}
P = {r['player']: r['stats'] for r in m['field'] if r['team'] == FOC and r.get('player')}
nm = lambda k: PN.get(k, '?')
n0 = lambda v: v or 0
gl = lambda k: n0(P[k].get('goalsScored')); sh = lambda k: n0(P[k].get('shots')); asn = lambda k: n0(P[k].get('assists'))
def lst(key, fmt, n=6):
    top = sorted([k for k in P if key(k) > 0], key=lambda k: -key(k))[:n]
    return ''.join(f'''<div class="ap" style="grid-template-columns:44px 1fr auto"><b>{i+1}</b><span>{nm(k)}<br><i style="font-size:19px">{fmt(k)}</i></span>
<span style="font-size:34px;font-weight:900">{key(k)}</span></div>''' for i, k in enumerate(top)), top
lg, tg = lst(gl, lambda k: f'{sh(k)} Würfe · {round(100*gl(k)/max(1,sh(k)))} % · {n0(P[k].get("sevenMetreGoalsScored"))} per 7 m')
la, ta = lst(asn, lambda k: f'{gl(k)} eigene Tore · Ø {de(asn(k)/max(1, n0(P[k].get("games"))))} pro Spiel')
body = f'''<div style="position:absolute;top:370px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:26px">
<div><div class="sec2">Tore</div>{lg}</div><div><div class="sec2">Vorlagen</div>{la}</div></div>
<div class="note" style="top:1190px;font-size:19px">HBL-Statistik aller {N} Spiele (wie in den Spielerbilanzen).</div>'''
pages['07_scorer'] = page('Hinrunde · Spieler', 'Tore und Vorlagen', 'Die Top 6 im Team', body)
info['torschuetzen'] = [(nm(k), gl(k)) for k in tg]; info['vorlagen'] = [(nm(k), asn(k)) for k in ta]

# ------------------------------------------------------------------ 07 Torhüter
def gk(k): v = t['players'][k]; s_ = sum(v['phaseSaves']); g_ = sum(x['goals'] for x in v.get('asKeeper', {}).values()); return s_, g_
pool = {k: gk(k) for k, v in t['players'].items() if v.get('goalkeeper') and sum(gk(k)) >= 100}
q = lambda k: 100 * pool[k][0] / sum(pool[k])
srh = {v: k for k, v in t['playerMap'].items()}; XK = {x['id']: x for x in XGD['keepers']}
kpool = [x for x in XGD['keepers'] if x['faced'] >= 100]
def xkp(k):
    x = XK.get(srh.get(k))
    if not x: return ''
    r2 = 1 + sum(y['prevented'] > x['prevented'] for y in kpool); b2, f2 = rank_col(r2, len(kpool))
    v = (('+' if x['prevented'] > 0 else '') + de(x['prevented'])).replace('-', '−')
    return f'<span><b class="pill" style="background:{b2};color:{f2}">{v}</b><small>xG verh. · {r2}./{len(kpool)}</small></span>'
kp = ''; info['torhueter'] = []
for k in sorted([k for k in pool if t['players'][k]['team'] == S], key=lambda k: -pool[k][0]):
    r = 1 + sum(q(j) > q(k) for j in pool); bg, fg = rank_col(r, len(pool)); ph = t['players'][k]['phaseSaves']
    bars = ''.join(f'<div style="flex:1;text-align:center"><div style="height:{6*v_}px;background:{G};border-radius:6px 6px 0 0;margin:0 6px"></div><small style="font-size:16px;color:#8a8a8a">{PH[j]}</small><br><b style="font-size:20px">{v_}</b></div>' for j, v_ in enumerate(ph))
    kp += f'''<div class="card" style="position:relative;left:0;right:0;background:#161616;padding:22px 26px;margin-bottom:18px">
<div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:32px">{' '.join(reversed(t['players'][k]['name'].split(', ')))}</b>
<div class="nums"><span><b>{pool[k][0]}</b><small>Paraden</small></span><span><b class="pill" style="background:{bg};color:{fg}">{de(q(k))} %</b><small>Quote · {r}./{len(pool)}</small></span>{xkp(k)}</div></div>
<div style="display:flex;align-items:flex-end;height:190px;margin-top:16px">{bars}</div></div>'''
    info['torhueter'].append({'name': t['players'][k]['name'], 'paraden': pool[k][0], 'quote': round(q(k), 1), 'rang': f'{r}/{len(pool)}'})
body = f'''<div style="position:absolute;top:370px;left:64px;right:64px">{kp}</div>
<div class="note" style="top:1140px;font-size:17px">Paradenquote = Paraden / (Paraden + Gegentore) als Torhüter, inkl. 7 m. xG verh. = erwartete minus tatsächliche Gegentore (Ligaquote je Wurfart). Rang unter allen Torhütern mit mind. 100 Würfen aufs Tor. Balken: Paraden je Spielphase.</div>'''
pages['08_torhueter'] = page('Hinrunde · Torhüter', 'Zwischen den Pfosten', 'Paraden, Quote und Ligarang', body)

# ------------------------------------------------------------------ 08 HPI-Ranking
POS = {'Left Wing': 'LA', 'Right Wing': 'RA', 'Left Back': 'RL', 'Right Back': 'RR', 'Centre Back': 'RM', 'Pivot': 'KM', 'Goalkeeper': 'TW'}
hp_ = [x for x in m['hpi'] if x['index']['events'] > 0 and x['index']['matchdays'] >= 5]
mine_h = sorted([x for x in hp_ if x['team']['dc_id'] == FOC], key=lambda x: -x['index']['avg'])[:8]
rows = ''; info['hpi'] = []
for i, x in enumerate(mine_h):
    same = [y['index']['avg'] for y in hp_ if y['position'] == x['position']]; r = 1 + sum(v > x['index']['avg'] for v in same); bg, fg = rank_col(r, len(same))
    rows += f'''<div class="pl"><div><b>{i+1}. {x['firstname']} {x['lastname']} <span style="color:#8a8a8a;font-weight:600">{POS.get(x['position'],'')}</span></b><small>{x['index']['matchdays']} Spieltage mit Wertung</small></div>
<div class="nums"><span><b>{de(x['index']['avg'])}</b><small>Ø HPI</small></span><span><b class="pill" style="background:{bg};color:{fg}">{r}.</b><small>von {len(same)} {POS.get(x['position'],'')}</small></span></div></div>'''
    info['hpi'].append((f"{x['firstname']} {x['lastname']}", POS.get(x['position']), round(x['index']['avg'], 1), f'{r}/{len(same)}'))
body = f'''<div style="position:absolute;top:370px;left:64px;right:64px">{rows}</div>
<div class="note" style="top:1150px;font-size:20px">HPI = Handball Performance Index der HBL (0–100), Schnitt aller Spieltage. Rang innerhalb derselben Position (mind. 5 Spieltage).</div>'''
pages['09_hpi'] = page('Hinrunde · HPI', 'Die Besten nach HPI', 'Ø HPI und Rang auf der Position', body, '.pl{padding:12px 22px;margin-bottom:9px}')

# ------------------------------------------------------------------ 10 Vorsaison
H = json.load(open('data/history/2025-26.json'))
ptb = defaultdict(lambda: [0, 0, 0, 0])
for x in H['matches']:
    if int(x['spieltag']) > N or x.get('heimtore') is None: continue
    for a, b_, ga_, gb_ in ((x['heim_id'], x['gast_id'], x['heimtore'], x['gasttore']), (x['gast_id'], x['heim_id'], x['gasttore'], x['heimtore'])):
        r = ptb[a]; r[0] += 1; r[2] += ga_; r[3] += gb_; r[1] += 2 if ga_ > gb_ else (1 if ga_ == gb_ else 0)
porder = sorted(ptb, key=lambda s: (-ptb[s][1], -(ptb[s][2] - ptb[s][3]), -ptb[s][2]))
prv = next((x for x in H['team'] if x.get('team_id') == FOC), None)
now = next(x['stats'] for x in m['team'] if x['team'] == FOC)
if prv and FOC in ptb:
    pp = ptb[FOC]; ppos = porder.index(FOC) + 1
    pg_ = lambda s, k: (s.get(k) or 0) / max(1, s.get('games') or 1)
    VC = [(f'Platz nach {N} Spieltagen', ppos, pos, False, 0, 'p'), (f'Punkte nach {N} Spieltagen', pp[1], pts, True, 0, ''),
          ('Tordifferenz', pp[2] - pp[3], gf - ga, True, 0, 's'),
          ('Tore pro Spiel', pg_(prv, 'goalsScored'), pg_(now, 'goalsScored'), True, 1, ''),
          ('Gegentore pro Spiel', pg_(prv, 'goalKeeperGoalsAgainst'), pg_(now, 'goalKeeperGoalsAgainst'), False, 1, ''),
          ('Wurfquote', prv['shootingAccuracy'], now['shootingAccuracy'], True, 1, ' %'),
          ('Paradenquote', prv['goalKeeperSaveAccuracy'], now['goalKeeperSaveAccuracy'], True, 1, ' %'),
          ('Techn. Fehler pro Spiel', pg_(prv, 'technicalFaults'), pg_(now, 'technicalFaults'), False, 1, ''),
          ('Ballgewinne pro Spiel', pg_(prv, 'steals'), pg_(now, 'steals'), True, 1, ''),
          ('Gegenstoßtore pro Spiel', pg_(prv, 'fastBreakGoalsScored'), pg_(now, 'fastBreakGoalsScored'), True, 1, ''),
          ('7-Meter-Quote', prv['sevenMetreShootingAccuracy'], now['sevenMetreShootingAccuracy'], True, 1, ' %'),
          ('Zeitstrafen pro Spiel', pg_(prv, 'twoMinuteSuspensions'), pg_(now, 'twoMinuteSuspensions'), False, 1, '')]
    def fmt(v, dd, u):
        if u == 'p': return f'{v}.'
        if u == 's': return sg(v)
        return de(v, dd) + u
    rows = ''; info['vorsaison'] = {}
    for i, (lab, a, b_, hi, dd, u) in enumerate(VC):
        d_ = b_ - a; good = None if abs(d_) < (0.05 if dd else 0.5) else ((d_ > 0) == hi)
        c = '#9a9a9a' if good is None else (G if good else RED)
        fd = (('+' if d_ > 0 else ('±' if abs(d_) < 0.05 else '')) + de(d_, dd)).replace('-', '−')
        sep = ' style="border-top:2px solid #2a2a2a"' if i == 3 else ''
        rows += f'<tr{sep}><td class="lab">{lab}</td><td style="color:#8a8a8a">{fmt(a, dd, u)}</td><td><b>{fmt(b_, dd, u)}</b></td><td style="color:{c};font-weight:800">{fd}</td></tr>'
        info['vorsaison'][lab] = [round(a, 1), round(b_, 1)]
    body = (f'<table class="kt" style="top:350px;font-size:25px;border-spacing:0 7px"><tr><th></th><th>2025/26</th><th>2026/27</th><th>Δ</th></tr>{rows}</table>'
            f'<div class="note" style="top:1150px;font-size:19px">Platz, Punkte und Tordifferenz: jeweils nach {N} Spieltagen. Übrige Werte 2025/26: ganze Saison (34 Spiele), 2026/27: Hinrunde. Grün = besser, rot = schlechter.</div>')
    pages['10_vorsaison'] = page('Hinrunde · Vorsaison', 'Gegen die Vorsaison', f'{SH(FOC)} 2025/26 im Vergleich zur Hinrunde 2026/27', body, '.kt td{padding:9px 18px}')

# ------------------------------------------------------------------ 11 Highlights
bestg = max(mine, key=lambda x: x['score']); worstg = min(mine, key=lambda x: x['score'])
wins = [x for x in mine if res(x) == 'S']; losses = [x for x in mine if res(x) == 'N']
big = max(wins, key=lambda x: x['result'][0] - x['result'][1]) if wins else None
close = [x for x in losses if x['result'][1] - x['result'][0] <= 2]
top6 = set(order[:6]); vs6 = [x for x in mine if x['opp'] in top6]; rest = [x for x in mine if x['opp'] not in top6]
seq = ''.join(res(x) for x in mine); unb = max(len(s) for s in re.split('N', seq)); lose = max(len(s) for s in re.split('[SU]', seq))
o = lambda x: f"{'vs.' if x['side']=='home' else 'in'} {SH(inv[x['opp']])} {x['result'][0]}:{x['result'][1]}"
bk = min(info['kennzahlen'], key=lambda k: info['kennzahlen'][k][1])
hl = [('Bestes Spiel', f"{o(bestg)}", f"Team Score {de(bestg['score'])}"),
      ('Höchster Sieg', o(big) if big else '–', f"{sg(big['result'][0]-big['result'][1])} Tore" if big else ''),
      ('Knapp daneben', f'{len(close)} Niederlagen', 'mit höchstens 2 Toren Abstand'),
      ('Gegen die Top 6', f'{hp(vs6)} von {2*len(vs6)} Punkten', f'gegen den Rest: {hp(rest)} von {2*len(rest)}'),
      ('Längste Serie', f'{unb} Spiele ungeschlagen', f'längste Niederlagenserie: {lose}'),
      ('Schwächstes Spiel', o(worstg), f"Team Score {de(worstg['score'])}"),
      ('Toptorschütze', f'{nm(tg[0])}', f'{gl(tg[0])} Tore, davon {n0(P[tg[0]].get("sevenMetreGoalsScored"))} per 7 m'),
      ('Stärkster Ligawert', f"{bk} {de(info['kennzahlen'][bk][0])}{' %' if 'quote' in bk.lower() else ''}", f"Platz {info['kennzahlen'][bk][1]} von 18")]
cards = ''.join(f'<div class="hlc"><small>{a}</small><b>{b}</b><span>{c}</span></div>' for a, b, c in hl)
hcss = f'''.hlc{{background:#161616;border:1px solid #262626;border-radius:22px;padding:22px 26px}}.hlc small{{display:block;font-size:19px;color:{G};letter-spacing:2px;text-transform:uppercase;font-weight:700}}
.hlc b{{display:block;font-size:31px;font-weight:850;margin:10px 0 6px;line-height:1.15}}.hlc span{{font-size:21px;color:#9a9a9a}}'''
body = f'<div style="position:absolute;top:370px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:18px">{cards}</div>'
pages['11_highlights'] = page('Hinrunde · Highlights', 'Hoch und Tief', 'Die Hinrunde in acht Momenten', body, hcss)
info['highlights'] = [(a, b, c) for a, b, c in hl]

# ------------------------------------------------------------------ Rendern
PRE = f'7scouting_hinrunde_{SH(FOC).lower()}'
files = []
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350})
    for k, html in pages.items():
        pg.set_content(html); pg.wait_for_timeout(250); f = OUT / f'{PRE}_{k}.png'; pg.screenshot(path=str(f)); files.append(str(f))
    b.close()
info['dateien'] = files
print(json.dumps(info, ensure_ascii=False, indent=1))
