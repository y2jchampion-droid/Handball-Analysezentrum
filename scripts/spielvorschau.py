"""Statistik-Vorschau (7Scouting-Design) für das nächste Spiel eines HBL-Teams als Instagram-Serie (1080×1350).

    python3 scripts/spielvorschau.py --team Hannover --out <Ordner> [--start "Hannover:LB=Stutzke,RB=Uscins"] [--ptw Theiss]

Bilder (Reihenfolge = Dateinummer):
  01 Titel (plakativ) · 02 Inhalt mit Tabellenplatz und Ø Team Score · 03 Form (neuestes Spiel oben) und direkter Vergleich
  04 Kennzahlen mit Ligarang · 05/06 Tore je Zone gegen Gegentore je Zone · 07 Torhüter · 08/09 Vorlagen (Position → Abschlusszone)
  10 Spielphasen · 11/12 voraussichtliche Starting 7 · 13 Player to Watch (Schlüsselspieler des Gegners)
Keine Prognose, keine Quoten. Ausgabe: JSON mit Spiel, Dateien, Aufstellungen und Kennzahlen für den Post-Text.
"""
import argparse, base64, glob, itertools, json, os, re, statistics as st, subprocess, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'site'
G = '#22c55e'
WD = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']

ap = argparse.ArgumentParser()
ap.add_argument('--team', default='Hannover')
ap.add_argument('--out', required=True)
ap.add_argument('--start', default='', help='Korrekturen der Starting 7, z. B. "Hannover:LB=Stutzke,RB=Uscins;Wetzlar:G=Ravensbergen"')
ap.add_argument('--ptw', default='', help='Player to Watch (Namensteil); sonst bester HPI des Gegners')
ap.add_argument('--stand', default=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y'))
ap.add_argument('--port', type=int, default=8765)
A_ = ap.parse_args()
OUT = Path(A_.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)
os.chdir(SITE)

# ------------------------------------------------------------------ Daten
D = Path('data')
m = json.load(open(D / 'main.json')); t = json.load(open(D / 'timeline-stats.json')); A = json.load(open(D / 'assist-network.json'))
import sys as _s; _s.path.insert(0, str(Path(__file__).resolve().parent)); import role_overrides; role_overrides.apply(m, A, t)  # redaktionelle Rollen wie in der App
ab = json.load(open(D / 'ausfaelle.json'))
sys.path.insert(0, str(ROOT / 'scripts'))
import xg as XG  # noqa: E402
XGR = XG.league_rates(m, D, '2026/27')[0]
XGD = XG.build(m, D)
XGT = {x['id']: x for x in XGD['teams']}; XGK = {x['id']: x for x in XGD['keepers']}; XGP = {x['id']: x for x in XGD['players']}
TM = {x['id']: x['name'] for x in m['teams']}; CODE = {x['id']: x.get('code') or x['name'][:3].upper() for x in m['teams']}
icon = Path('icon.svg').read_text()
crest = lambda i: 'data:image/png;base64,' + base64.b64encode(open(f'assets/crests/{i}.png', 'rb').read()).decode()
de = lambda v, d=1: f'{v:.{d}f}'.replace('.', ',')
sg = lambda v, d=1: ('+' if v > 0.05 else ('−' if v < -0.05 else '±')) + de(abs(v), d)
SHORT = [('Hannover', 'Hannover'), ('Wetzlar', 'Wetzlar'), ('Kiel', 'Kiel'), ('Füchse', 'Füchse'), ('Fuchse', 'Füchse'), ('Löwen', 'Löwen'), ('Flensburg', 'Flensburg'),
         ('Magdeburg', 'Magdeburg'), ('Melsungen', 'Melsungen'), ('Gummersbach', 'Gummersbach'), ('Lemgo', 'Lemgo'), ('Erlangen', 'Erlangen'), ('Stuttgart', 'Stuttgart'),
         ('Göppingen', 'Göppingen'), ('Goppingen', 'Göppingen'), ('Eisenach', 'Eisenach'), ('Hamburg', 'Hamburg'), ('Bergischer', 'BHC'), ('Bietigheim', 'Bietigheim'),
         ('Balingen', 'Balingen'), ('Minden', 'Minden'), ('Leipzig', 'Leipzig'), ('Potsdam', 'Potsdam'), ('Hüttenberg', 'Hüttenberg'), ('Lübbecke', 'Lübbecke')]
def short(n):
    for k, v in SHORT:
        if n and k in n: return v
    return (n or '').split(' ')[-1]

focus = [i for i in TM if A_.team.lower() in TM[i].lower()]
if not focus:
    sys.exit(f'Team „{A_.team}“ nicht gefunden')
FOC = focus[0]
now = datetime.now(timezone.utc).isoformat()[:19]
nxt = sorted([x for x in m['matches'] if x['status'] != 'CONFIRMED' and FOC in (x['homeId'], x['awayId']) and x.get('anwurf_utc') and x['anwurf_utc'][:19] >= now],
             key=lambda x: x['anwurf_utc'])
if not nxt:
    sys.exit('Kein kommendes Spiel mit Anwurfzeit gefunden')
game = nxt[0]; H, W = game['homeId'], game['awayId']; OPP = W if FOC == H else H
SH = {H: short(TM[H]), W: short(TM[W])}
kick = datetime.fromisoformat(game['anwurf_utc'].replace('Z', '')[:19]).replace(tzinfo=timezone.utc).astimezone(ZoneInfo('Europe/Berlin'))
when = f'{WD[kick.weekday()]}, {kick:%d.%m.%Y} · {kick:%H:%M} Uhr'
when_short = f'{WD[kick.weekday()]}, {kick:%d.%m.} · {kick:%H:%M} Uhr'
ROUND = game.get('spieltag'); HALL = game.get('halle') or ''
PRE = f'7scouting_vorschau_{CODE[H].lower()}_{CODE[W].lower()}'
tm = t['teamMap']; tl = {i: t['teams'][tm[i]] for i in (H, W)}; ts = t['teamScores']['teams']
info = {'spiel': f'{TM[H]} – {TM[W]}', 'anwurf': when, 'halle': HALL, 'spieltag': ROUND, 'dateien': []}

CSS = f'''*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;background:#0a0a0a;color:#fff;font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;position:relative;overflow:hidden}}
.top{{position:absolute;top:56px;left:64px;right:64px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:16px;font-size:38px;font-weight:800;letter-spacing:-1px}}.brand svg{{width:64px;height:64px}}.brand em{{font-style:normal;color:{G}}}
.tag{{font-size:22px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}}
.kick{{position:absolute;top:170px;left:64px;color:{G};font-size:28px;font-weight:700;letter-spacing:3px;text-transform:uppercase}}
h1{{position:absolute;top:212px;left:64px;right:64px;font-size:78px;line-height:1.02;font-weight:850;letter-spacing:-2.5px}}
.sub{{font-size:30px;color:#bdbdbd;margin-top:14px;font-weight:500;letter-spacing:0}}
.foot{{position:absolute;bottom:44px;left:64px;right:64px;display:flex;justify-content:space-between;font-size:20px;color:#7a7a7a;border-top:1px solid #262626;padding-top:22px}}
.mini{{width:34px;height:34px;background:#fff;border-radius:8px;padding:3px;vertical-align:middle;margin-right:12px;object-fit:contain}}
.sec{{position:absolute;left:64px;right:64px;font-size:21px;letter-spacing:2px;text-transform:uppercase;color:#9a9a9a}}
.sec2{{font-size:20px;letter-spacing:2px;text-transform:uppercase;color:#9a9a9a;margin-bottom:12px;display:flex;align-items:center;gap:14px}}.sec2 img{{width:40px;height:40px;background:#fff;border-radius:10px;padding:4px;object-fit:contain}}
.note{{position:absolute;left:64px;right:64px;font-size:22px;color:#8f8f8f;line-height:1.5}}
.crest{{width:150px;height:150px;background:#fff;border-radius:30px;display:flex;align-items:center;justify-content:center;margin-bottom:20px}}.crest img{{width:118px;height:118px;object-fit:contain}}
.big{{width:190px;height:190px;border-radius:38px}}.big img{{width:150px;height:150px}}.vs{{font-size:40px;font-weight:900;color:#5a5a5a;margin-top:70px}}
.toc{{font-size:24px;color:#e6e6e6;background:#141414;border-radius:14px;padding:10px 18px;display:flex;gap:16px}}.toc span{{color:{G};font-weight:800}}
.tm{{min-height:80px;font-size:36px;font-weight:800;line-height:1.1}}.meta{{font-size:25px;color:#a8a8a8;margin-top:12px;line-height:1.5}}
.tsb{{display:inline-block;margin-top:18px;background:#161616;border:1px solid #262626;border-radius:16px;padding:12px 20px;text-align:left}}.tsb small{{display:block;font-size:17px;color:#9a9a9a;letter-spacing:1px;text-transform:uppercase}}.tsb b{{font-size:44px;font-weight:900;color:{G};margin-right:12px}}.tsb span{{font-size:19px;color:#bdbdbd}}
.fr{{display:flex;align-items:center;gap:16px;background:#161616;border-radius:16px;padding:14px 18px;margin-bottom:10px;font-size:25px}}.fr .opp{{flex:1;color:#ddd}}
.chip{{width:40px;height:40px;border-radius:10px;color:#0a0a0a;font-weight:900;display:flex;align-items:center;justify-content:center;font-size:22px;flex:none}}
.rec{{font-size:23px;color:#bdbdbd;margin-top:12px}}
.hh{{background:#161616;border-radius:16px;padding:16px 8px;text-align:center}}.hh b{{display:block;font-size:34px;font-weight:900;margin:6px 0}}.hh small{{font-size:19px;color:#8a8a8a}}
table{{position:absolute;left:64px;right:64px;width:952px;border-collapse:separate;border-spacing:0 8px}}
.kt{{font-size:26px}}.kt th{{font-size:22px;color:#cfcfcf;font-weight:700;text-align:center;padding-bottom:6px}}.kt th img{{width:38px;height:38px;background:#fff;border-radius:9px;padding:3px;vertical-align:middle;margin-right:10px;object-fit:contain}}
.kt td{{background:#161616;padding:12px 18px;text-align:right;font-variant-numeric:tabular-nums}}.kt td.lab{{text-align:left;border-radius:14px 0 0 14px;color:#ddd}}.kt td.rk{{width:74px;text-align:center;font-weight:800;font-size:23px}}.kt td:last-child{{border-radius:0 14px 14px 0}}
.pt{{font-size:24px;border-spacing:8px 10px;left:56px;width:968px}}.pt th{{font-size:22px;color:#cfcfcf;font-weight:700;text-align:center}}.pt th small{{font-size:17px;color:#8a8a8a;font-weight:500}}
.pt td{{text-align:center;padding:16px 4px;border-radius:12px}}.pt td b{{display:block;font-size:32px;font-weight:900}}.pt td small{{font-size:17px;opacity:.85}}.pt td.lab{{background:none;text-align:left;font-weight:800;font-size:25px;width:220px}}.pt td.lab img{{width:44px;height:44px;background:#fff;border-radius:10px;padding:4px;vertical-align:middle;margin-right:12px;object-fit:contain}}
.pl{{display:flex;justify-content:space-between;align-items:center;background:#161616;border-radius:18px;padding:8px 22px;margin-bottom:7px}}.pl>div>b{{display:block;font-size:25px;font-weight:800}}.pl>div>small{{font-size:20px;color:#8a8a8a}}
.nums{{display:flex;gap:26px}}.nums span{{text-align:center;min-width:72px}}.nums b{{display:block;font-size:26px;font-weight:900}}.nums small{{font-size:17px;color:#8a8a8a;letter-spacing:1px}}
.pill{{display:inline-block;border-radius:10px;padding:2px 12px}}
.ap{{display:grid;grid-template-columns:64px 1fr auto;align-items:center;background:#161616;border-radius:14px;padding:7px 20px;margin-bottom:7px;font-size:25px}}.ap b{{font-size:32px;font-weight:900;color:{G}}}.ap i{{color:#7a7a7a;font-style:normal}}.ap small{{color:#8a8a8a;font-size:19px}}
.card{{position:absolute;left:64px;right:64px;border-radius:24px}}'''


def page(kick_, title, sub, body, extra=''):
    return f'''<html><head><style>{CSS}{extra}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick_}</div><h1>{title}<div class="sub">{sub}</div></h1>{body}
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''


def cell_color(s):
    s = max(-1.0, min(1.0, s)); a = min(1.0, abs(s) * 1.35) ** 0.6
    n, e = (236, 236, 232), ((6, 120, 50) if s > 0 else (170, 18, 38))
    rgb = tuple(round(x + (y - x) * a) for x, y in zip(n, e))
    return 'rgb(%d,%d,%d)' % rgb, ('#fff' if a > 0.62 else '#0a0a0a')
rank_col = lambda r, n=18: cell_color(((n + 1) / 2 - r) / ((n - 1) / 2))

pages = {}
KIND = 'Statistik-Vorschau'

# ------------------------------------------------------------------ Tabelle, Form
c = sorted([x for x in m['matches'] if x['status'] == 'CONFIRMED' and x.get('heimtore') is not None], key=lambda x: x['anwurf_utc'])
tab = {i: [0, 0, 0, 0] for i in TM}
for x in c:
    for s_, gf, ga in ((x['homeId'], x['heimtore'], x['auswaertstore']), (x['awayId'], x['auswaertstore'], x['heimtore'])):
        r = tab[s_]; r[0] += 1; r[2] += gf; r[3] += ga; r[1] += 2 if gf > ga else (1 if gf == ga else 0)
order = sorted(TM, key=lambda i: (-tab[i][1], -(tab[i][2] - tab[i][3]), -tab[i][2]))
ts_rank = lambda i: 1 + sum(v['score'] > ts[tm[i]]['score'] for v in ts.values())


def res(x, i):
    gf, ga = (x['heimtore'], x['auswaertstore']) if x['homeId'] == i else (x['auswaertstore'], x['heimtore'])
    return ('S' if gf > ga else ('U' if gf == ga else 'N')), gf, ga, (x['awayId'] if x['homeId'] == i else x['homeId']), x['homeId'] == i


def record(i, home):
    L = [res(x, i) for x in c if (x['homeId'] if home else x['awayId']) == i]
    return [sum(r[0] == k for r in L) for k in 'SUN']


# ------------------------------------------------------------------ 01 Titel
poster_css = f'''body{{background:#0a0a0a}}.glow{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 45% at 50% 46%,rgba(34,197,94,.30),rgba(34,197,94,0) 70%)}}
.stripe{{position:absolute;left:-200px;right:-200px;top:540px;height:300px;background:linear-gradient(90deg,rgba(34,197,94,0),rgba(34,197,94,.10) 30%,rgba(34,197,94,.10) 70%,rgba(34,197,94,0));transform:rotate(-8deg)}}
.pb{{position:absolute;left:30px;right:30px;text-align:center;font-weight:900;letter-spacing:-6px;line-height:.86;text-transform:uppercase;white-space:nowrap}}
.pcs{{position:absolute;top:470px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:46px}}
.pc0{{width:300px;height:300px;background:#fff;border-radius:60px;display:flex;align-items:center;justify-content:center;box-shadow:0 30px 80px rgba(0,0,0,.6)}}.pc0 img{{width:236px;height:236px;object-fit:contain}}
.pvs{{width:120px;height:120px;border-radius:50%;background:{G};color:#0a0a0a;font-size:48px;font-weight:900;display:flex;align-items:center;justify-content:center;letter-spacing:-2px}}
.pk{{position:absolute;top:170px;left:0;right:0;text-align:center;font-size:30px;font-weight:800;letter-spacing:8px;color:{G};text-transform:uppercase}}
.pi{{position:absolute;top:1118px;left:0;right:0;text-align:center;font-size:36px;font-weight:700;color:#e8e8e8;letter-spacing:1px}}.pi span{{color:{G}}}'''
fs = lambda name: max(96, min(182, int(1500 / max(1, len(name)))))
pages['01_titel'] = f'''<html><head><style>{CSS}{poster_css}</style></head><body><div class="glow"></div><div class="stripe"></div>
<div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="pk">{KIND} · {ROUND}. Spieltag</div><div class="pb" style="top:250px;font-size:{fs(SH[H])}px">{SH[H]}</div>
<div class="pcs"><div class="pc0"><img src="{crest(H)}"></div><div class="pvs">VS</div><div class="pc0"><img src="{crest(W)}"></div></div>
<div class="pb" style="top:920px;font-size:{fs(SH[W])}px;color:{G}">{SH[W]}</div>
<div class="pi">{WD[kick.weekday()]}, {kick:%d.%m.} <span>·</span> {kick:%H:%M} Uhr{(' <span>·</span> ' + HALL) if HALL else ''}</div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div>
<script>document.querySelectorAll('.pb').forEach(e=>{{let f=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth&&f>60){{f-=4;e.style.fontSize=f+'px'}}}})</script></body></html>'''


# ------------------------------------------------------------------ 02 Inhalt
def side(i, align):
    pos = order.index(i) + 1; sp, pts = tab[i][0], tab[i][1]
    return f'''<div style="text-align:{align}"><div class="crest big" style="{'margin-left:auto' if align=='right' else ''}"><img src="{crest(i)}"></div>
<div class="tm">{TM[i]}</div><div class="meta">Platz {pos} · {pts}:{2*sp-pts} Punkte<br>Tore {tab[i][2]}:{tab[i][3]} ({sg(tab[i][2]-tab[i][3],0)})</div>
<div class="tsb"><small>Ø Team Score</small><b>{de(ts[tm[i]]['score'])}</b><span>Platz {ts_rank(i)} der Liga</span></div></div>'''
items = ['Form & direkter Vergleich', 'Das Duell in Zahlen', 'Tore & Gegentore nach Zone', 'Torhüter', 'Vorlagen-Netzwerke', 'Spielphasen', 'Voraussichtliche Starting 7', 'Player to Watch']
toc = ''.join(f'<div class="toc"><span>●</span>{x}</div>' for x in items)
body = f'''<div style="position:absolute;top:400px;left:64px;right:64px;display:grid;grid-template-columns:1fr auto 1fr;gap:30px;align-items:start">{side(H,'left')}<div class="vs">vs.</div>{side(W,'right')}</div>
<div class="sec" style="top:940px">In dieser Vorschau</div><div style="position:absolute;top:980px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:12px 28px">{toc}</div>'''
pages['02_inhalt'] = page(f'{KIND} · {ROUND}. Spieltag', f'{SH[H]} – {SH[W]}', f'{when}{(" · " + HALL) if HALL else ""}', body)
info['tabelle'] = {SH[i]: {'platz': order.index(i) + 1, 'punkte': tab[i][1], 'tore': f'{tab[i][2]}:{tab[i][3]}', 'teamScore': round(ts[tm[i]]['score'], 1), 'teamScoreRang': ts_rank(i)} for i in (H, W)}

# ------------------------------------------------------------------ 03 Form
COL = {'S': G, 'U': '#9a9a9a', 'N': '#ef4444'}
def formrow(i):
    rows = ''
    for x in reversed([x for x in c if i in (x['homeId'], x['awayId'])][-5:]):
        r, gf, ga, opp, home = res(x, i)
        rows += f'''<div class="fr"><span class="chip" style="background:{COL[r]}">{r}</span><span class="opp">{'vs.' if home else 'in'} {short(TM[opp])}</span><b>{gf}:{ga}</b></div>'''
    return rows
hr, ar = record(H, True), record(W, False)
h2h = []
for fp in glob.glob('data/history/*.json'):
    for x in json.load(open(fp)).get('matches', []):
        if {x.get('heim_id'), x.get('gast_id')} == {H, W} and x.get('heimtore') is not None:
            h2h.append((x['datum_utc'][:10], x['heim_id'], x['heimtore'], x['gasttore']))
for x in c:
    if {x['homeId'], x['awayId']} == {H, W}:
        h2h.append((x['anwurf_utc'][:10], x['homeId'], x['heimtore'], x['auswaertstore']))
h2h = sorted(set(h2h))[-6:]
hh, seq = '', []
for dt, hid, hg, ag in h2h:
    a_, b_ = (hg, ag) if hid == H else (ag, hg)
    r = 'S' if a_ > b_ else ('U' if a_ == b_ else 'N'); seq.append(r)
    hh += f'''<div class="hh"><small>{dt[8:10]}.{dt[5:7]}.{dt[2:4]}</small><b style="color:{COL[r]}">{a_}:{b_}</b><small>{'Heim' if hid==H else 'Ausw.'}</small></div>'''
if h2h:
    wins = seq.count('S'); streak = len(seq) - len(''.join(seq).rstrip(seq[-1])) if seq else 0
    sw = {'S': 'gewonnen', 'N': 'verloren', 'U': 'unentschieden gespielt'}[seq[-1]]
    h2h_text = f'{SH[H]} hat {wins} der letzten {len(seq)} Duelle gewonnen, {seq.count("N")} verloren.' + (f' Die letzten {streak} Duelle hat {SH[H]} {sw}.' if streak >= 2 else '')
    h2h_block = f'''<div class="sec" style="top:900px">Direkter Vergleich · letzte {len(h2h)} Ligaspiele aus Sicht von {SH[H]}</div>
<div style="position:absolute;top:944px;left:64px;right:64px;display:grid;grid-template-columns:repeat({len(h2h)},1fr);gap:14px">{hh}</div><div class="note" style="top:1105px">{h2h_text}</div>'''
else:
    h2h_text = 'Erstes Ligaduell seit 2018/19.'; h2h_block = f'<div class="note" style="top:920px">{h2h_text}</div>'
body = f'''<div style="position:absolute;top:390px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:28px">
<div><div class="sec2">{SH[H]} · letzte 5</div>{formrow(H)}<div class="rec">Heimbilanz: {hr[0]} S · {hr[1]} U · {hr[2]} N</div></div>
<div><div class="sec2">{SH[W]} · letzte 5</div>{formrow(W)}<div class="rec">Auswärtsbilanz: {ar[0]} S · {ar[1]} U · {ar[2]} N</div></div></div>{h2h_block}'''
pages['03_form'] = page(f'{KIND} · Form', 'Formcheck', 'S = Sieg · U = Unentschieden · N = Niederlage', body)
info['form'] = {'heimbilanz': hr, 'auswaertsbilanz': ar, 'direkt': h2h_text}

# ------------------------------------------------------------------ 04 Kennzahlen
MET = [('Team Score', None, True, 1), ('Tore pro Spiel', 'goals', True, 1), ('Gegentore pro Spiel', 'conceded', False, 1),
       ('Wurfquote', 'shootPct', True, 1), ('Paradenquote', 'savePct', True, 1), ('Technische Fehler / Spiel', 'errors', False, 1),
       ('Ballgewinne / Spiel', 'steals', True, 1), ('Gegenstoßtore / Spiel', 'fastGoals', True, 1), ('7-Meter-Quote', 'sevenPct', True, 0),
       ('Zeitstrafen / Spiel', 'suspensions', False, 1), ('xG / Spiel', 'xg', True, 1), ('xGA / Spiel', 'xga', False, 1)]
pct = {'shootPct', 'savePct', 'sevenPct'}
XGV = {'xg': lambda i: XGT[i]['xgPerGame'], 'xga': lambda i: XGT[i]['xgaPerGame']}
val = lambda i, k: ts[tm[i]]['score'] if k is None else XGV[k](i) if k in XGV else tl[i]['metrics'][k]
def rank(i, k, hi):
    allv = [v['score'] for v in ts.values()] if k is None else [XGV[k](j) for j in XGT] if k in XGV else [x['metrics'][k] for x in t['teams'].values()]
    v = val(i, k); return 1 + sum((w > v) if hi else (w < v) for w in allv)
rows = ''; info['kennzahlen'] = {}
for lab, k, hi, dd in MET:
    cells = ''
    for i in (H, W):
        v = val(i, k); r = rank(i, k, hi); bg, fg = rank_col(r)
        cells += f'<td><b>{de(v, dd)}{" %" if k in pct else ""}</b></td><td class="rk" style="background:{bg};color:{fg}">{r}.</td>'
        info['kennzahlen'].setdefault(lab, {})[SH[i]] = [round(v, 1), r]
    rows += f'<tr><td class="lab">{lab}</td>{cells}</tr>'
body = f'''<table class="kt" style="top:380px"><tr><th></th><th colspan="2"><img src="{crest(H)}">{SH[H]}</th><th colspan="2"><img src="{crest(W)}">{SH[W]}</th></tr>{rows}</table>
<div class="note" style="top:1192px;font-size:18px">Zahl rechts = Rang in der Liga (1–18). Grün: oberes Drittel, hell: Mittelfeld, rot: unteres Drittel. xG = erwartete Tore aus den Würfen je Abschlussart (Ligaquoten 2023/24–2026/27), xGA = erwartete Gegentore.</div>'''
pages['04_kennzahlen'] = page(f'{KIND} · Kennzahlen', 'Das Duell in Zahlen', 'Saisonwerte 2026/27 und Ligarang', body, '.kt{font-size:24px;border-spacing:0 6px}.kt td{padding:9px 18px}')

# ------------------------------------------------------------------ 05/06 Zonen
cov = A['game_coverage']
ngames = {x: sum(1 for g in cov.values() if x in (g['home'], g['away'])) for x in A['teams']}
opp = {g: {v['home']: v['away'], v['away']: v['home']} for g, v in cov.items()}
ZONES = ['wing_left', 'six_meter_left', 'six_meter_centre', 'six_meter_right', 'wing_right', 'nine_meter_left', 'nine_meter_centre', 'nine_meter_right']
ZN = {'wing_left': 'Außen links', 'wing_right': 'Außen rechts', 'six_meter_left': '6 m links', 'six_meter_centre': '6 m Mitte', 'six_meter_right': '6 m rechts', 'nine_meter_left': '9 m links', 'nine_meter_centre': '9 m Mitte', 'nine_meter_right': '9 m rechts', 'back_court': 'Eigene Hälfte'}
off = defaultdict(lambda: defaultdict(int)); dfn = defaultdict(lambda: defaultdict(int))
for g in A['goals']:
    z = 'seven' if g['kind'] == 'seven' else g['zone']
    off[g['team']][z] += 1; dfn[opp[g['game']][g['team']]][z] += 1
zval = lambda Dd, x, z: Dd[x][z] / max(1, ngames[x])
def zrank(Dd, x, z, hi):
    v = zval(Dd, x, z); return 1 + sum((zval(Dd, y, z) > v + 1e-9) if hi else (zval(Dd, y, z) < v - 1e-9) for y in A['teams'])
POSZ = {'wing_left': (8, 18), 'six_meter_left': (98, 66), 'six_meter_centre': (188, 78), 'six_meter_right': (278, 66), 'wing_right': (368, 18), 'nine_meter_left': (70, 196), 'nine_meter_centre': (188, 214), 'nine_meter_right': (306, 196)}
COURT_BG = '<rect x="1" y="1" width="466" height="{h}" rx="18" fill="#141414" stroke="#2a2a2a"/><path d="M40 1Q60 160 234 160T428 1" fill="none" stroke="#3a3a3a" stroke-width="2"/><path d="M14 1Q30 250 234 250T454 1" fill="none" stroke="#2c2c2c" stroke-width="2" stroke-dasharray="8 8"/>'
def court(x, Dd, hi):
    boxes = ''
    for z in ZONES:
        bx, by = POSZ[z]; r = zrank(Dd, x, z, hi); bg, fg = rank_col(r)
        boxes += f'''<g transform="translate({bx},{by})"><rect width="92" height="84" rx="12" fill="{bg}"/><text x="46" y="20" fill="{fg}" font-size="13" text-anchor="middle" opacity=".85">{ZN[z]}</text>
<text x="46" y="52" fill="{fg}" font-size="30" font-weight="900" text-anchor="middle">{de(zval(Dd, x, z))}</text><text x="46" y="73" fill="{fg}" font-size="13" text-anchor="middle">Platz {r}</text></g>'''
    r7 = zrank(Dd, x, 'seven', hi); bg, fg = rank_col(r7)
    return f'''<svg viewBox="0 0 468 380" width="100%">{COURT_BG.format(h=378)}{boxes}
<g transform="translate(150,312)"><rect width="168" height="54" rx="12" fill="{bg}"/><text x="18" y="34" fill="{fg}" font-size="15">7 m</text><text x="84" y="37" fill="{fg}" font-size="26" font-weight="900" text-anchor="middle">{de(zval(Dd, x, 'seven'))}</text><text x="152" y="34" fill="{fg}" font-size="13" text-anchor="end">Pl. {r7}</text></g></svg>'''
def zone_text(att, dfe):
    sa, sd = tm[att], tm[dfe]
    best = min(ZONES, key=lambda z: zrank(off, sa, z, True)); weak = max(ZONES, key=lambda z: zrank(dfn, sd, z, False))
    shared = [z for z in ZONES if zrank(off, sa, z, True) <= 9 and zrank(dfn, sd, z, False) >= 10]
    tx = f'<b style="color:#fff">{SH[att]}</b> trifft am stärksten von <b style="color:#fff">{ZN[best]}</b> (Platz {zrank(off, sa, best, True)}). <b style="color:#fff">{SH[dfe]}</b> ist am anfälligsten auf <b style="color:#fff">{ZN[weak]}</b> (Platz {zrank(dfn, sd, weak, False)}).'
    if shared: tx += ' Hier treffen Stärke und Schwäche aufeinander: ' + ', '.join(f'<b style="color:{G}">{ZN[z]}</b>' for z in shared) + '.'
    info.setdefault('zonen', {})[f'{SH[att]} greift an'] = re.sub('<[^>]+>', '', tx)
    return tx
for key, att, dfe in (('05_zonen_' + CODE[H].lower(), H, W), ('06_zonen_' + CODE[W].lower(), W, H)):
    body = f'''<div style="position:absolute;top:380px;left:64px;right:64px;display:grid;grid-template-columns:1fr 1fr;gap:16px">
<div><div class="sec2"><img src="{crest(att)}">{SH[att]} · Tore</div>{court(tm[att], off, True)}</div>
<div><div class="sec2"><img src="{crest(dfe)}">{SH[dfe]} · Gegentore</div>{court(tm[dfe], dfn, False)}</div></div>
<div class="note" style="top:840px;font-size:28px;color:#d6d6d6">{zone_text(att, dfe)}</div>
<div class="note" style="top:1150px;font-size:20px">Tore je Abschlusszone pro Spiel, inkl. Gegenstöße; 7 m separat. Platz = Ligarang (Angriff: viele Tore = gut, Abwehr: wenige Gegentore = gut). Zonen aus Sicht des Angriffs.</div>'''
    pages[key] = page(f'{KIND} · Zonen', f'{SH[att]} greift an', f'{SH[att]}s Tore gegen {SH[dfe]}s Gegentore, je Abschlusszone', body)

# ------------------------------------------------------------------ 07 Torhüter
PN = {pl['id']: re.sub(r'\s+', ' ', pl['name']).strip() for pl in m['players']}
TS_ = {x['team']: x['stats'] for x in m['team'] if not x['player']}
KT = [('Gesamt', 'goalKeeperSaveAccuracy'), ('Rückraum 9 m', 'goalKeeperNineMetreSaveAccuracy'), ('Außen', 'goalKeeperWingSaveAccuracy'), ('Kreis', 'goalKeeperPivotSaveAccuracy'), ('Gegenstoß', 'goalKeeperFastBreakSaveAccuracy')]
def t7(i):
    sv = sum(x['stats'].get('goalKeeperSevenMetreShotsSaved') or 0 for x in m['keeper'] if x['team'] == i)
    at = sum((x['stats'].get('goalKeeperSevenMetreShotsSaved') or 0) / (x['stats']['goalKeeperSevenMetreSaveAccuracy'] / 100) for x in m['keeper'] if x['team'] == i and x['stats'].get('goalKeeperSevenMetreSaveAccuracy'))
    return 100 * sv / at if at else 0
kv = lambda i, k: t7(i) if k == 'seven' else (TS_[i].get(k) or 0)
kr = lambda i, k: 1 + sum(kv(j, k) > kv(i, k) + 1e-9 for j in TS_)
rows = ''
for lab, k in KT + [('7 m', 'seven')]:
    cells = ''
    for i in (H, W):
        r = kr(i, k); bg, fg = rank_col(r)
        cells += f'<td><b>{de(kv(i, k))} %</b></td><td class="rk" style="background:{bg};color:{fg}">{r}.</td>'
    rows += f'<tr><td class="lab">{lab}</td>{cells}</tr>'
def mins(s_):
    mm = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?', s_ or 'PT0S'); return int(mm.group(1) or 0) * 60 + int(mm.group(2) or 0) + float(mm.group(3) or 0) / 60
pool = [x['stats'] for x in m['keeper'] if (x['stats'].get('goalKeeperShotsSaved') or 0) + (x['stats'].get('goalKeeperGoalsAgainst') or 0) >= 100]
kp = ''; info['torhueter'] = []
for i in (H, W):
    for x in sorted([x for x in m['keeper'] if x['team'] == i and (x['stats'].get('goalKeeperShotsSaved') or 0) >= 20], key=lambda x: -x['stats']['goalKeeperShotsSaved'])[:2]:
        s_ = x['stats']; faced = s_['goalKeeperShotsSaved'] + s_['goalKeeperGoalsAgainst']
        r = 1 + sum(p_['goalKeeperSaveAccuracy'] > s_['goalKeeperSaveAccuracy'] for p_ in pool); bg, fg = rank_col(r, len(pool))
        info['torhueter'].append({'name': PN.get(x['player']), 'team': SH[i], 'quote': round(s_['goalKeeperSaveAccuracy'], 1), 'rang': f'{r}/{len(pool)}', 'xgVerhindert': XGK.get(x['player'], {}).get('prevented')})
        kp += f'''<div class="pl"><div><b><img class="mini" src="{crest(i)}" style="width:30px;height:30px">{PN.get(x['player'])}</b><small>{round(mins(s_.get('timeOnPlayingField')))} Minuten · {faced} Würfe aufs Tor</small></div>
<div class="nums"><span><b>{s_['goalKeeperShotsSaved']}</b><small>Paraden</small></span><span><b>{de(s_['goalKeeperSaveAccuracy'])} %</b><small>Quote</small></span><span><b style="color:{G if XGK.get(x['player'], {}).get('prevented', 0) > 0 else '#ef4444'}">{sg(XGK.get(x['player'], {}).get('prevented', 0))}</b><small>xG verh.</small></span><span><b class="pill" style="background:{bg};color:{fg}">{r}.</b><small>von {len(pool)}</small></span></div></div>'''
body = f'''<table class="kt" style="top:370px"><tr><th></th><th colspan="2"><img src="{crest(H)}">{SH[H]}</th><th colspan="2"><img src="{crest(W)}">{SH[W]}</th></tr>{rows}</table>
<div style="position:absolute;top:842px;left:64px;right:64px">{kp}</div>
<div class="note" style="top:1218px;font-size:19px">Team: Platz unter 18. Einzeln: Rang der Paradenquote unter allen Torhütern mit mind. 100 Würfen aufs Tor. xG verh. = erwartete − tatsächliche Gegentore.</div>'''
pages['07_torhueter'] = page(f'{KIND} · Torhüter', 'Wer hält was?', 'Paradenquoten nach Wurfart', body)

# ------------------------------------------------------------------ 08/09 Vorlagen (Karte aus der Seite, Modus Position → Zone, alle Vorlagen)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(A_.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1300, 'height': 1400}, device_scale_factor=2)
        pg.goto(f'http://localhost:{A_.port}/#network'); pg.wait_for_selector('assist-network select', timeout=60000)
        for i in (H, W):
            pg.select_option('assist-network select[data-field=team]', tm[i]); pg.wait_for_timeout(500)
            pg.select_option('assist-network select[data-field=min]', '1'); pg.wait_for_timeout(800)
            pg.locator('assist-network svg').first.screenshot(path=str(OUT / f'_assist_{CODE[i]}.png'))
        b.close()
finally:
    srv.terminate()
from PIL import Image, ImageChops
for i in (H, W):
    f = OUT / f'_assist_{CODE[i]}.png'; im = Image.open(f).convert('RGB')
    im.crop(ImageChops.difference(im, Image.new('RGB', im.size, (255, 255, 255))).getbbox()).save(f)
nm = lambda pid: ' '.join(reversed(A['players'].get(pid, '?').split(', ')))
ROLE = {'LW': 'LA', 'RW': 'RA', 'P': 'Kreis', 'LB': 'RL', 'CB': 'RM', 'RB': 'RR', 'G': 'TW'}
info['vorlagen'] = {}
for key, i in (('08_vorlagen_' + CODE[H].lower(), H), ('09_vorlagen_' + CODE[W].lower(), W)):
    s_ = tm[i]
    pairs = sorted([x for x in A['player_to_zone'] if x['team'] == s_], key=lambda x: -x['count'])[:5]
    lst = ''.join(f'''<div class="ap"><b>{x['count']}</b><span>{nm(x['assist'])} <i>→</i> {ZN.get(x['zone'], 'ohne Zone')}</span><small>{ROLE.get(A['roles'].get(x['assist']), '')}</small></div>''' for x in pairs)
    top_ass = Counter(g['assist'] for g in A['goals'] if g['team'] == s_ and g['assist'])
    tot = sum(top_ass.values()); ta = top_ass.most_common(3)
    info['vorlagen'][SH[i]] = [f"{nm(x['assist'])} → {ZN.get(x['zone'], x['zone'])} ({x['count']})" for x in pairs]
    img64 = base64.b64encode(open(OUT / f'_assist_{CODE[i]}.png', 'rb').read()).decode()
    body = f'''<div class="card" style="top:360px;height:470px;padding:0;background:#fff;overflow:hidden;display:flex;align-items:center;justify-content:center"><img src="data:image/png;base64,{img64}" style="height:100%;object-fit:contain"></div>
<div class="sec" style="top:846px">Top-Verbindungen der Saison</div><div style="position:absolute;top:882px;left:64px;right:64px">{lst}</div>
<div class="note" style="top:1196px;font-size:19px">{tot} Tore mit Vorlage ({de(tot / max(1, ngames[s_]))} pro Spiel). Meiste Vorlagen: {', '.join(f'{nm(p_)} {n_}' for p_, n_ in ta)}. Karte: alle Vorlagen, Position → Abschlusszone, Farbe = Ligavergleich.</div>'''
    pages[key] = page(f'{KIND} · Vorlagen', f'Vorlagen: {SH[i]}', 'Vorlagengeber (Position) → Abschlusszone', body)

# ------------------------------------------------------------------ 10 Spielphasen
PH = ['0–10', '10–20', '20–30', '30–40', '40–50', '50–60']
phase = lambda i, k: (tl[i]['phaseGoals'][k] - tl[i]['phaseAgainst'][k]) / tl[i]['games']
prank = lambda i, k: 1 + sum((x['phaseGoals'][k] - x['phaseAgainst'][k]) / x['games'] > phase(i, k) + 1e-9 for x in t['teams'].values())
head = ''.join(f'<th>{p_}<br><small>Min.</small></th>' for p_ in PH)
rows = ''; txt = ''
for i in (H, W):
    cells = ''
    for k in range(6):
        r = prank(i, k); bg, fg = rank_col(r)
        cells += f'<td style="background:{bg};color:{fg}"><b>{sg(phase(i, k))}</b><small>Platz {r}</small></td>'
    rows += f'<tr><td class="lab"><img src="{crest(i)}">{SH[i]}</td>{cells}</tr>'
    rk = [prank(i, k) for k in range(6)]; bk, wk = rk.index(min(rk)), rk.index(max(rk))
    txt += f'<p style="margin-bottom:22px"><b style="color:{G}">{SH[i]}</b> ist zwischen Minute {PH[bk].replace("–", " und ")} am stärksten (Platz {rk[bk]}), am schwächsten in Minute {PH[wk]} (Platz {rk[wk]}).</p>'
    info.setdefault('phasen', {})[SH[i]] = {PH[k]: rk[k] for k in range(6)}
body = f'''<table class="pt" style="top:400px"><tr><th></th>{head}</tr>{rows}</table>
<div class="sec" style="top:690px">Was auffällt</div><div style="position:absolute;top:735px;left:64px;right:64px;font-size:30px;line-height:1.45;color:#e8e8e8">{txt}</div>
<div class="note" style="top:1150px">Tordifferenz pro Spiel im jeweiligen 10-Minuten-Abschnitt, Saison 2026/27. Platz = Rang der 18 Teams.</div>'''
pages['10_phasen'] = page(f'{KIND} · Spielphasen', 'Wann das Spiel kippt', 'Tordifferenz pro Spiel je Spielphase', body)

# ------------------------------------------------------------------ 11/12 Starting 7
rounds = {int(f.split('-')[-1][:-5]): json.load(open(f)) for f in glob.glob('data/round-*.json')}
pos = {r['player']: r['position'] for r in m['roster']}
F = {x['player']: x['stats'] for x in m['field'] if x['player']}; K = {x['player']: x['stats'] for x in m['keeper'] if x['player']}
HP = {x['dc_id']: x for x in m['hpi']}; srid = {x['dc_id']: 'sr:player:' + str(x['sr_id']) for x in m['hpi']}
sr2dc = {v: k for k, v in srid.items()}
XZ = {'wing_left': -2, 'six_meter_left': -1, 'nine_meter_left': -1, 'six_meter_centre': 0, 'nine_meter_centre': 0, 'six_meter_right': 1, 'nine_meter_right': 1, 'wing_right': 2}
def lateral(pid):
    z = [XZ[g['zone']] for g in A['goals'] if g['scorer'] == srid.get(pid) and g['zone'] in XZ]
    return sum(z) / len(z) if len(z) >= 5 else 0.0
idx = json.load(open('data/match-reports/index.json'))
def early_and_keeper(i):
    """Aktionen in den ersten 8 Minuten und Starttorhüter (zuerst ausgewechselt / durchgespielt) der letzten 6 Spiele."""
    nm_ = TM[i]; games = sorted([g for g in idx if g['home'] == nm_ or g['away'] == nm_ or short(nm_) in g['home'] + g['away']], key=lambda g: g['date'])[-6:]
    early, gk = Counter(), Counter()
    for g in games:
        p_ = Path(f"data/match-reports/{g['id'].split(':')[-1]}.json")
        if not p_.exists(): continue
        r = json.load(open(p_)); side_ = 'home' if (g['home'] == nm_ or short(nm_) in g['home']) else 'away'
        seen = set()
        for e in r['timeline']:
            if e.get('match_time', 99) > 8 or e.get('competitor') != side_: continue
            for pl in e.get('players', []) + [e.get('scorer') or {}, e.get('assist') or {}]:
                if pl.get('id'): seen.add(sr2dc.get(pl['id']))
        early.update(seen)
        sub = [e for e in r['timeline'] if e['type'] == 'substitution' and e.get('competitor') == side_][:1]
        for e in sub:
            for pl in e.get('players', []):
                if pl.get('type') == 'substituted_out': gk[sr2dc.get(pl['id'])] += 1
    return early, gk
OVR = {}
for part in [x for x in A_.start.split(';') if ':' in x]:
    tname, rest = part.split(':', 1)
    tid = [i for i in (H, W) if tname.strip().lower() in TM[i].lower()]
    if tid: OVR[tid[0]] = dict(kv_.split('=') for kv_ in rest.split(',') if '=' in kv_)
code_de = {'G': 'TW', 'LW': 'LA', 'LB': 'RL', 'CB': 'RM', 'RB': 'RR', 'RW': 'RA', 'P': 'KM'}
def lineup(i):
    played = [n for n in sorted(rounds) if any(x['team'] == i and x['stats'].get('games') for x in rounds[n]['field'])]
    last = played[-3:]; mn = defaultdict(float)
    for n in last:
        for x in rounds[n]['field']:
            if x['team'] == i: mn[x['player']] += mins(x['stats'].get('timeOnPlayingField')) / len(last)
    out = {e['player'] for e in ab['entries'] if e['team'] == i and e['status'] == 'fällt aus'}
    early, gk = early_and_keeper(i)
    sc = {p_: mn[p_] + 15 * early.get(p_, 0) for p_ in mn if p_ not in out and pos.get(p_)}
    L = {}
    for code in ('LW', 'RW', 'P'):
        L[code] = max([p_ for p_ in sc if pos[p_] == code], key=lambda p_: sc[p_])
    keepers = [p_ for p_ in sc if pos[p_] == 'G']
    L['G'] = max(keepers, key=lambda p_: (gk.get(p_, 0), mn[p_]))
    backs = sorted([p_ for p_ in sc if pos[p_] in ('LB', 'CB', 'RB')], key=lambda p_: -sc[p_])[:7]
    ok = {'LB': lambda x: x <= 0.1, 'CB': lambda x: -0.55 <= x <= 0.55, 'RB': lambda x: x >= -0.1}
    combos = [cb for cb in itertools.permutations(backs, 3) if all(ok[k](lateral(p_)) for k, p_ in zip(('LB', 'CB', 'RB'), cb))] or [tuple(backs[:3])]
    L['LB'], L['CB'], L['RB'] = max(combos, key=lambda cb: sum(sc[p_] for p_ in cb) + 15 * (lateral(cb[2]) - lateral(cb[0]) - abs(lateral(cb[1]))))
    rev = {'TW': 'G', 'LA': 'LW', 'RL': 'LB', 'RM': 'CB', 'RR': 'RB', 'RA': 'RW', 'KM': 'P', 'KREIS': 'P'}
    for k, name in OVR.get(i, {}).items():
        k = rev.get(k.upper(), k.upper()); hit = [p_ for p_ in mn if name.strip().lower() in PN.get(p_, '').lower()]
        if hit: L[k] = hit[0]
    smin = {p_: mins(s_.get('timeOnPlayingField')) for p_, s_ in {**F, **K}.items()}
    roster_i = {r['player'] for r in m['roster'] if r['team'] == i}
    cand = {p_ for p_ in roster_i | set(mn) if p_ not in L.values() and p_ not in out and pos.get(p_) and (mn.get(p_, 0) > 0 or smin.get(p_, 0) >= 10)}
    bench = sorted(cand, key=lambda p_: (-mn.get(p_, 0), -smin.get(p_, 0)))
    lastg = {x['player'] for x in rounds[last[-1]]['field'] if x['team'] == i and mins(x['stats'].get('timeOnPlayingField')) > 0}
    reg = [p_ for p_, s_ in {**F, **K}.items() if any(r['player'] == p_ and r['team'] == i for r in m['roster']) and s_.get('games')
           and mins(s_.get('timeOnPlayingField')) / s_['games'] >= 22 and p_ not in lastg and p_ not in out]
    return L, mn, bench, last, out, reg
def pcard(pid, code, mn):
    h = HP.get(pid); hpi = de(h['index']['avg']) if h and h['index']['events'] else '–'
    if code == 'G':
        s_ = K.get(pid, {}); nums = [(str(s_.get('goalKeeperShotsSaved', 0)), 'Paraden'), (f"{de(s_.get('goalKeeperSaveAccuracy') or 0)} %", 'Quote'), (hpi, 'Ø HPI')]
    else:
        s_ = F.get(pid, {}); nums = [(str(s_.get('goalsScored', 0)), 'Tore'), (f"{round(s_.get('shootingAccuracy') or 0)} %", 'Wurfq.'), (str(s_.get('assists', 0)), 'Vorl.'), (hpi, 'Ø HPI')]
    nh = ''.join(f'<span><b>{a}</b><small>{b_}</small></span>' for a, b_ in nums)
    return f'''<div class="pc"><div class="pt2"><em>{code_de[code]}</em><b>{PN.get(pid)}</b></div><div class="pn">{nh}</div><div class="pm">{round(mn[pid])} Min. pro Spiel (letzte 3)</div></div>'''
S7 = f'''.court{{position:absolute;left:64px;right:64px;top:368px;height:566px;border-radius:24px;background:#101010;border:1px solid #232323;overflow:hidden}}
.court::before{{content:"";position:absolute;left:50%;top:-330px;width:640px;height:560px;margin-left:-320px;border:2px solid #2c2c2c;border-radius:50%}}
.court::after{{content:"";position:absolute;left:50%;top:-430px;width:860px;height:760px;margin-left:-430px;border:2px dashed #262626;border-radius:50%}}
.row{{position:absolute;left:84px;right:84px;display:flex;justify-content:space-between;gap:14px}}.r1{{top:384px;justify-content:center}}.r2{{top:578px}}.r3{{top:782px}}
.pc{{width:292px;background:#181818;border:1px solid #2e2e2e;border-radius:18px;padding:12px 14px 10px}}.r2 .pc:nth-child(2){{margin-top:-30px}}
.pt2{{display:flex;align-items:center;gap:10px}}.pt2 em{{font-style:normal;background:{G};color:#0a0a0a;font-weight:900;font-size:16px;border-radius:7px;padding:2px 7px}}.pt2 b{{font-size:22px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.pn{{display:flex;justify-content:space-between;margin-top:8px}}.pn span{{text-align:center;min-width:54px}}.pn b{{display:block;font-size:26px;font-weight:900}}.pn small{{font-size:14px;color:#8a8a8a}}
.pm{{font-size:14px;color:#8a8a8a;margin-top:6px}}
.s7f{{position:absolute;left:64px;right:64px;top:946px;display:flex;flex-direction:column;gap:10px}}.s7n{{font-size:14px;color:#8a8a8a;line-height:1.35}}
.bench{{background:#161616;border-radius:16px;padding:10px 18px;font-size:17px;line-height:1.4;color:#d6d6d6}}.bench b{{display:block;color:{G};font-size:14px;letter-spacing:2px;text-transform:uppercase}}
.abs{{background:#1c1212;border:1px solid #3a1f1f;border-radius:16px;padding:9px 18px;font-size:17px;line-height:1.4;color:#d6d6d6}}.abs b{{display:block;color:#f87171;font-size:14px;letter-spacing:2px;text-transform:uppercase}}.abs .out{{color:#fca5a5}}.abs .q{{color:#fcd34d}}'''
info['starting7'] = {}
for key, i in (('11_start7_' + CODE[H].lower(), H), ('12_start7_' + CODE[W].lower(), W)):
    L, mn, bench, last, out, reg = lineup(i)
    grid = f'''<div class="row r1">{pcard(L['G'], 'G', mn)}</div><div class="row r2">{pcard(L['LW'], 'LW', mn)}{pcard(L['P'], 'P', mn)}{pcard(L['RW'], 'RW', mn)}</div>
<div class="row r3">{pcard(L['LB'], 'LB', mn)}{pcard(L['CB'], 'CB', mn)}{pcard(L['RB'], 'RB', mn)}</div>'''
    bl = ' · '.join(f'{PN.get(p_)} ({code_de.get(pos[p_], "")}' + (f', {round(mn[p_])}′)' if mn.get(p_, 0) >= 0.5 else ')') for p_ in bench)
    miss = [e['name'] for e in ab['entries'] if e['team'] == i and e['status'] == 'fällt aus']
    frag = [e['name'] for e in ab['entries'] if e['team'] == i and e['status'] == 'fraglich']
    abs_html = ('<div class="abs"><b>Ausfälle</b>' + (f'<span class="out">Fällt aus: {", ".join(miss)}</span>' if miss else '<span>Keine gemeldeten Ausfälle</span>')
                + (f'<br><span class="q">Fraglich: {", ".join(frag)}</span>' if frag else '') + '</div>')
    body = f'''<div class="court"></div>{grid}
<div class="s7f"><div class="bench"><b>Rotation</b> {bl}{('<br><span style="color:#f5a3a3">Zuletzt ohne Einsatz: ' + ', '.join(PN.get(p_) for p_ in reg) + '</span>') if reg else ''}</div>
{abs_html}
<div class="s7n">Abgeleitet aus Einsatzzeiten (Spieltag {last[0]}–{last[-1]}), frühen Aktionen und Torhüterwechseln · Minuten = Ø der letzten 3 Spiele · Ausfälle laut Ausfallliste</div></div>'''
    pages[key] = page(f'{KIND} · Aufstellung', f'Starting 7: {SH[i]}', f'<img class="mini" src="{crest(i)}">{TM[i]} · voraussichtliche Startformation', body, S7)
    info['starting7'][SH[i]] = {code_de[k]: PN.get(v) for k, v in L.items()} | {'Rotation': [PN.get(p_) for p_ in bench], 'zuletzt ohne Einsatz': [PN.get(p_) for p_ in reg], 'Ausfälle': miss}

# ------------------------------------------------------------------ 13 Player to Watch (bester Feldspieler des Gegners nach HPI)
cand = [x for x in m['hpi'] if x['team']['dc_id'] == OPP and x['index']['events'] > 0 and x['index']['matchdays'] >= 5 and x['position'] != 'Goalkeeper'
        and x['dc_id'] not in {e.get('player') for e in ab['entries'] if e['status'] == 'fällt aus'}]
if A_.ptw:
    cand = [x for x in m['hpi'] if A_.ptw.lower() in (x['firstname'] + ' ' + x['lastname']).lower()] or cand
h = max(cand, key=lambda x: x['index']['avg']); pid = h['dc_id']; sr = srid[pid]
s_ = F[pid]; tp = t['players'].get(sr, {})
Gl = [g for g in A['goals'] if g['scorer'] == sr]; AS = [g for g in A['goals'] if g['assist'] == sr]
allF = [x['stats'] for x in m['field']]
rg = 1 + sum((x.get('goalsScored') or 0) > s_['goalsScored'] for x in allF)
hp_pool = [x['index']['avg'] for x in m['hpi'] if x['index']['matchdays'] >= 7]; rh = 1 + sum(v > h['index']['avg'] for v in hp_pool)
mins_p = mins(s_['timeOnPlayingField'])
POSL = {'Pivot': 'Kreis', 'Left Wing': 'Linksaußen', 'Right Wing': 'Rechtsaußen', 'Right Back': 'Rückraum rechts', 'Left Back': 'Rückraum links', 'Centre Back': 'Rückraum Mitte'}
kpi = [('Tore', str(s_['goalsScored']), f'Platz {rg} der Liga'), ('Vorlagen', str(s_['assists']), f'{de(s_["assists"]/s_["games"])} pro Spiel'),
       ('Wurfquote', f'{round(s_["shootingAccuracy"] or 0)} %', f'{s_["shots"]} Würfe'), ('Einsatzzeit', f'{round(mins_p/s_["games"])}′', 'Minuten pro Spiel'),
       ('Tore − xG', sg(XGP.get(pid, {}).get('diff') or 0), f"xG {de(XGP.get(pid, {}).get('xg') or 0)}")]
kh = ''.join(f'<div class="k"><small>{a}</small><b>{b_}</b><span>{c_}</span></div>' for a, b_, c_ in kpi)
zc = Counter(g['zone'] for g in Gl); mx = max(zc.values()) if zc else 1
LBL = {'wing_left': 'Außen links', 'six_meter_left': '6 m links', 'six_meter_centre': '6 m Mitte', 'six_meter_right': '6 m rechts', 'wing_right': 'Außen rechts', 'nine_meter_left': '9 m links', 'nine_meter_centre': '9 m Mitte', 'nine_meter_right': '9 m rechts'}
boxes = ''
for z, (bx, by) in POSZ.items():
    n = zc.get(z, 0); a = (n / mx) ** 0.7
    bg = f'rgba(34,197,94,{0.12 + 0.88 * a:.2f})' if n else '#1c1c1c'; fg = '#0a0a0a' if a > 0.55 else '#fff'
    boxes += f'<g transform="translate({bx},{by})"><rect width="92" height="84" rx="12" fill="{bg}"/><text x="46" y="20" fill="{fg}" font-size="13" text-anchor="middle" opacity=".85">{LBL[z]}</text><text x="46" y="60" fill="{fg}" font-size="34" font-weight="900" text-anchor="middle">{n}</text></g>'
pcourt = f'<svg viewBox="0 0 468 310" width="100%">{COURT_BG.format(h=308)}{boxes}</svg>'
gt = tp.get('goalTypes', {})
def shots_of(goals, acc):
    return round(goals / (acc / 100)) if goals and acc else 0
nine_sh = shots_of(s_.get('nineMetreGoalsScored'), s_.get('nineMetreShootingAccuracy'))
fast_sh = shots_of(s_.get('fastBreakGoalsScored'), s_.get('fastBreakShootingAccuracy'))
wing_sh = shots_of(s_.get('wingGoalsScored'), s_.get('wingShootingAccuracy'))
seven_sh = shots_of(s_.get('sevenMetreGoalsScored'), s_.get('sevenMetreShootingAccuracy'))
close_g = gt.get('breakthrough', 0) + gt.get('six', 0); close_sh = max(close_g, s_['shots'] - nine_sh - fast_sh - wing_sh - seven_sh)
lg9 = sum(x['metrics']['ninePct'] for x in t['teams'].values()) / len(t['teams'])
types = [('Rückraum 9 m', gt.get('nine', 0), f'{round(s_.get("nineMetreShootingAccuracy") or 0)} % · Liga Ø {round(lg9)} %' if gt.get('nine') else ''),
         ('Durchbruch', gt.get('breakthrough', 0), ''), ('Nahwurf 6 m', gt.get('six', 0), ''),
         ('Gegenstoß', gt.get('fast', 0), f'{round(s_.get("fastBreakShootingAccuracy") or 0)} %' if gt.get('fast') else ''), ('Außen', gt.get('wing', 0), ''),
         ('Siebenmeter', gt.get('seven', 0), f'{round(s_.get("sevenMetreShootingAccuracy") or 0)} %' if gt.get('seven') else '')]
types = [x for x in types if x[1] > 0][:6]; tmax = max([v for _, v, _ in types] or [1])
th = ''.join(f'<div class="tr"><span>{a}{(" <small>" + c_ + "</small>") if c_ else ""}</span><i><s style="display:block;height:100%;width:{100*v/tmax:.0f}%;background:{G}"></s></i><b>{v}</b></div>' for a, v, c_ in types)
if close_g >= 5 and close_sh:
    th += f'<div class="hint">Durchbruch + Nahwurf: <b>{close_g} Tore aus {close_sh} Würfen ({round(100*close_g/close_sh)} %)</b>.{" Siebenmeter wirft er nicht." if not gt.get("seven") else ""}</div>'
pg_, ps_ = tp.get('phaseGoals', [0] * 6), tp.get('phaseShots', [1] * 6); pmx = max(pg_) or 1
phh = ''.join(f'<div class="ph"><b>{g}</b><i><s style="display:block;width:100%;height:{100*g/pmx:.0f}%;background:{G}"></s></i><span>{round(100*g/sh) if sh else 0} %</span><small>{p_}</small></div>' for g, sh, p_ in zip(pg_, ps_, PH))
tr = m['hpiTrends'].get(pid, [])
hh_ = ''.join(f'<div class="hb"><i><s style="display:block;width:100%;height:{v:.0f}%;background:{G if v >= 80 else ("#9a9a9a" if v >= 65 else "#ef4444")}"></s></i><small>{d}</small></div>' for d, v in tr)
rc = Counter(A['players'][g['scorer']] for g in AS).most_common(2); wing_as = sum(1 for g in AS if g['kind'] == 'wing')
nm2 = lambda x: ' '.join(reversed(x.split(', ')))
as_txt = (f'Vorlagen vor allem an {nm2(rc[0][0])} ({rc[0][1]})' + (f' und {nm2(rc[1][0])} ({rc[1][1]})' if len(rc) > 1 else '') + f': {wing_as} seiner {len(AS)} Vorlagen gehen nach Außen.') if rc else ''
tot_g = sum(zc.values()) or 1
zc_c = [z for z in zc if z in POSZ and zc[z] / tot_g >= 0.15]
topz = max(zc_c, key=lambda z: zrank(dfn, tm[FOC], z, False)) if zc_c else None
okph = [k for k in range(6) if ps_[k] >= 8] or list(range(6))
bph = max(okph, key=lambda k: pg_[k] / ps_[k] if ps_[k] else 0)
watch = ''
if topz:
    zr_ = zrank(dfn, tm[FOC], topz, False)
    watch += f'{zc[topz]} seiner Tore fallen aus {LBL.get(topz, topz)}. ' + (f'Genau dort kassiert {SH[FOC]} {de(zval(dfn, tm[FOC], topz))} Gegentore pro Spiel (Platz {zr_}). ' if zr_ >= 10 else f'{SH[FOC]} verteidigt diese Zone ordentlich (Platz {zr_}). ')
watch += f'Am treffsichersten ist {h["lastname"]} in Minute {PH[bph]} ({pg_[bph]} Tore, {round(100*pg_[bph]/ps_[bph]) if ps_[bph] else 0} %); {SH[FOC]} belegt in dieser Phase nur Platz {prank(FOC, bph)}.' if prank(FOC, bph) >= 10 else f'Am treffsichersten ist {h["lastname"]} in Minute {PH[bph]} ({pg_[bph]} Tore, {round(100*pg_[bph]/ps_[bph]) if ps_[bph] else 0} %).'
PTW_CSS = f'''.kpis{{position:absolute;top:378px;left:64px;right:64px;display:grid;grid-template-columns:repeat(5,1fr);gap:12px}}.k{{background:#161616;border:1px solid #262626;border-radius:18px;padding:16px 18px}}.k small{{display:block;font-size:17px;color:#9a9a9a;letter-spacing:1px;text-transform:uppercase}}.k b{{display:block;font-size:46px;font-weight:900;letter-spacing:-1px;margin:4px 0 2px}}.k span{{font-size:17px;color:#bdbdbd}}
.tr{{display:grid;grid-template-columns:1fr 150px 40px;align-items:center;gap:12px;font-size:23px;margin-bottom:12px}}.tr span small{{display:block;font-size:16px;color:#8a8a8a}}.tr i{{display:block;height:22px;background:#1e1e1e;border-radius:6px;overflow:hidden}}.tr b{{text-align:right;font-size:24px}}
.hint{{margin-top:10px;font-size:19px;color:#cfcfcf;background:#11301c;border-radius:12px;padding:10px 14px}}
.phs{{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}}.ph{{text-align:center}}.ph b{{font-size:24px;font-weight:900}}.ph i{{display:flex;align-items:flex-end;height:70px;background:#161616;border-radius:8px;overflow:hidden;margin:4px 0}}.ph span{{display:block;font-size:17px;color:#cfcfcf}}.ph small{{font-size:14px;color:#8a8a8a}}
.hbs{{display:grid;grid-template-columns:repeat({max(1, len(tr))},1fr);gap:5px}}.hb i{{display:flex;align-items:flex-end;height:96px;background:#161616;border-radius:6px;overflow:hidden}}.hb small{{display:block;text-align:center;font-size:14px;color:#8a8a8a;margin-top:4px}}
.as{{font-size:17px;color:#bdbdbd;margin-top:8px;line-height:1.35}}
.watch{{position:absolute;left:64px;right:64px;top:1118px;background:#161616;border-left:6px solid {G};border-radius:14px;padding:12px 22px;font-size:19px;line-height:1.45;color:#e2e2e2}}.watch b{{display:block;color:{G};font-size:18px;letter-spacing:2px;text-transform:uppercase;margin-bottom:4px}}'''
body = f'''<div class="kpis">{kh}</div>
<div style="position:absolute;top:548px;left:64px;width:468px"><div class="sec2">Tore nach Zone</div>{pcourt}</div>
<div style="position:absolute;top:548px;left:556px;right:64px"><div class="sec2">Tore nach Wurfart</div>{th}</div>
<div style="position:absolute;top:895px;left:64px;width:468px"><div class="sec2">Tore je Spielphase · Wurfquote</div><div class="phs">{phh}</div></div>
<div style="position:absolute;top:895px;left:556px;right:64px"><div class="sec2">HPI je Spieltag <span style="text-transform:none;letter-spacing:0;font-size:16px">· grün ab 80, rot unter 65</span></div><div class="hbs">{hh_}</div><div class="as">{as_txt}</div></div>
<div class="watch"><b>Darauf muss {SH[FOC]} achten</b>{watch}</div>'''
pname = f'{h["firstname"]} {h["lastname"]}'
pages['13_player_to_watch'] = page(f'{KIND} · Player to Watch', pname, f'<img class="mini" src="{crest(OPP)}">{TM[OPP]} · {POSL.get(h["position"], h["position"])} · Ø HPI {de(h["index"]["avg"])} (Platz {rh} von {len(hp_pool)})', body, PTW_CSS)
info['playerToWatch'] = {'xg': XGP.get(pid, {}).get('xg'), 'toreMinusXg': XGP.get(pid, {}).get('diff'), 'name': pname, 'team': SH[OPP], 'tore': s_['goalsScored'], 'vorlagen': s_['assists'], 'wurfquote': round(s_['shootingAccuracy'] or 0),
                         'nahwurf': f'{close_g}/{close_sh}', 'staerksteZone': LBL.get(topz), 'staerkstePhase': PH[bph], 'hinweis': watch}

# ------------------------------------------------------------------ Rendern
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350})
    for k in sorted(pages):
        pg.set_content(pages[k]); pg.wait_for_timeout(250)
        f = OUT / f'{PRE}_{k}.png'; pg.screenshot(path=str(f)); info['dateien'].append(str(f))
    b.close()
for f in OUT.glob('_assist_*.png'):
    f.unlink()
print(json.dumps(info, ensure_ascii=False, indent=1))
