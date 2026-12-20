"""Hinrunden-/Saisonbilanz eines Spielers (7Scouting-Design) als Instagram-Serie (1080×1350).

    python3 scripts/spielerbilanz.py --spieler "August Pedersen" --foto bild.jpg --out <Ordner> [--fokus 45]

Bilder: 01 Titel mit Foto · 02 Saison in Zahlen (Rang auf der Position) · 03 Spiel für Spiel · 04 xG im Saisonverlauf
        05 Abschlussarten bzw. Paraden nach Wurfart · 06 Spielphasen · 07 Vergleich zur Vorsaison · 08 Positionsradar
        09 Rückrunden-Check (Gegner und Hinspiel) · optional 10 Stärken, Schwächen, Ausblick (--fazit)
xG: Trefferquoten je Abschlussart aus der laufenden und den drei vorherigen Spielzeiten (scripts/xg.py).
"""
import argparse, base64, json, mimetypes, os, re, subprocess, sys, time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import xg as XG  # noqa: E402

G = '#22c55e'; RED = '#ef4444'
ap = argparse.ArgumentParser()
ap.add_argument('--spieler', required=True)
ap.add_argument('--foto', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--fokus', type=float, default=50, help='horizontale Bildmitte des Fotos in Prozent')
ap.add_argument('--fokusy', type=float, default=25, help='vertikale Bildposition in Prozent')
ap.add_argument('--titel', default='Hinrunde 2026/27')
ap.add_argument('--stand', default=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y'))
ap.add_argument('--port', type=int, default=8766)
ap.add_argument('--kurz', action='store_true', help='Kurzbilanz für Spieler mit wenig Einsatzzeit: absolute Zahlen ohne Ränge, nur Titel, Zahlen, Spiele, Rückrunde')
ap.add_argument('--seiten', help='nur diese Seiten erzeugen, z. B. 03_spiele,01_titel')
ap.add_argument('--fazit', action='store_true', help='Seite Stärken, Schwächen, Ausblick mit ausgeben')
A_ = ap.parse_args()
OUT = Path(A_.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)
FOTO = Path(A_.foto).resolve()
os.chdir(ROOT / 'site')
DATA = Path('data')

m = json.load(open(DATA / 'main.json')); t = json.load(open(DATA / 'timeline-stats.json')); A = json.load(open(DATA / 'assist-network.json'))
rates, _ = XG.league_rates(m, DATA, '2026/27')
PL = {p['id']: p for p in m['players']}
pid = next((p['id'] for p in m['players'] if re.sub(r'\s+', ' ', p['name']).strip().lower() == A_.spieler.lower()), None) \
    or next(p['id'] for p in m['players'] if A_.spieler.lower() in p['name'].lower())
ros = next(r for r in m['roster'] if r['player'] == pid)
TEAM, POS, BIB = ros['team'], ros['position'], ros.get('bib')
TM = {x['id']: x['name'] for x in m['teams']}
NAME = re.sub(r'\s+', ' ', PL[pid]['name']).strip()
KEEPER = POS == 'G'
POSN = {'G': 'Torwart', 'LW': 'Linksaußen', 'RW': 'Rechtsaußen', 'LB': 'Rückraum links', 'CB': 'Rückraum Mitte', 'RB': 'Rückraum rechts', 'P': 'Kreisläufer'}
PLUR = {'G': 'Torhütern', 'LW': 'Linksaußen', 'RW': 'Rechtsaußen', 'LB': 'Spielern im linken Rückraum', 'CB': 'Spielmachern', 'RB': 'Spielern im rechten Rückraum', 'P': 'Kreisläufern'}
POSS = {'G': 'Torhüter', 'LW': 'Linksaußen', 'RW': 'Rechtsaußen', 'LB': 'Rückraum links', 'CB': 'Rückraum Mitte', 'RB': 'Rückraum rechts', 'P': 'Kreisläufer'}
src = (ROOT / 'scripts/spielvorschau.py').read_text()
exec(src[src.index('SHORT = ['):src.index('focus = [')])
exec(src[src.index("CSS = f'''"):src.index('def page(')])
exec(src[src.index('def cell_color'):src.index('pages = {}')])
icon = Path('icon.svg').read_text()
crest = lambda i: 'data:image/png;base64,' + base64.b64encode(open(f'assets/crests/{i}.png', 'rb').read()).decode()
de = lambda v, d=1: '–' if v is None else f'{v:.{d}f}'.replace('.', ',')
sg = lambda v, d=1: '–' if v is None else ('+' if v > 0.05 else ('−' if v < -0.05 else '±')) + de(abs(v), d)
n_ = lambda v: float(v or 0)


def secs(s):
    mm = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?', s or 'PT0S')
    return int(mm.group(1) or 0) * 3600 + int(mm.group(2) or 0) * 60 + float(mm.group(3) or 0)


def page(kick_, title, sub, body, extra=''):
    return f'''<html><head><style>{CSS}{extra}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick_}</div><h1>{title}<div class="sub">{sub}</div></h1>{body}
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''


# ------------------------------------------------------------------ Grunddaten und Vergleichsgruppe
rows = m['keeper'] if KEEPER else m['field']
ROW = next(r for r in rows if r['player'] == pid and r['team'] == TEAM)['stats']
HPI = {x['dc_id']: x['index'] for x in m['hpi']}
posof = {r['player']: r['position'] for r in m['roster']}
mins = lambda s: secs(s.get('timeOnPlayingField')) / 60
if KEEPER:
    peers = [r for r in m['keeper'] if posof.get(r['player']) == 'G' and sum(f for f, _ in XG.faced(r['stats']).values()) >= 100]
else:
    peers = [r for r in m['field'] if posof.get(r['player']) == POS and mins(r['stats']) >= 300]
if not any(r['player'] == pid for r in peers):
    peers.append({'player': pid, 'team': TEAM, 'stats': ROW})
MIN = mins(ROW); GAMES = int(n_(ROW.get('games')))


def per60(s, v):
    mi = mins(s); return v / mi * 60 if mi else None


def xg_of(s):
    return sum(a * rates[k]['conv'] for k, (a, g) in XG.attempts(s).items())


def kstats(s):
    fc = XG.faced(s); tot = sum(f for f, _ in fc.values())
    xga = sum(f * rates[k]['goalOnTarget'] for k, (f, _) in fc.items())
    return tot, xga, xga - n_(s.get('goalKeeperGoalsAgainst'))


if KEEPER:
    MET = [('Paraden', lambda s: n_(s.get('goalKeeperShotsSaved')), 1, 0, ''),
           ('Paradenquote', lambda s: n_(s.get('goalKeeperSaveAccuracy')), 1, 1, ' %'),
           ('xG verhindert', lambda s: kstats(s)[2], 1, 1, ''),
           ('xG verhindert /60', lambda s: per60(s, kstats(s)[2]), 1, 2, ''),
           ('Erwartete Quote', lambda s: 100 * (1 - kstats(s)[1] / kstats(s)[0]) if kstats(s)[0] else None, 0, 1, ' %'),
           ('7-m-Paraden', lambda s: n_(s.get('goalKeeperSevenMetreShotsSaved')), 1, 0, ''),
           ('Würfe aufs Tor /60', lambda s: per60(s, kstats(s)[0]), 0, 1, ''),
           ('Einsatzzeit pro Spiel', lambda s: mins(s) / max(1, n_(s.get('games'))), 1, 0, ' Min.'),
           ('Ø HPI', lambda s: None, 1, 1, '')]
else:
    MET = [('Tore', lambda s: n_(s.get('goalsScored')), 1, 0, ''),
           ('Tore /60', lambda s: per60(s, n_(s.get('goalsScored'))), 1, 2, ''),
           ('Wurfquote', lambda s: n_(s.get('shootingAccuracy')) if s.get('shootingAccuracy') is not None else None, 1, 1, ' %'),
           ('xG', lambda s: xg_of(s), 1, 1, ''),
           ('Tore − xG', lambda s: n_(s.get('goalsScored')) - xg_of(s), 1, 1, ''),
           ('Assists /60', lambda s: per60(s, n_(s.get('assists'))), 1, 2, ''),
           ('Steals /60', lambda s: per60(s, n_(s.get('steals'))), 1, 2, ''),
           ('Techn. Fehler /60', lambda s: per60(s, n_(s.get('technicalFaults'))), -1, 2, ''),
           ('Zeitstrafen /60', lambda s: per60(s, n_(s.get('twoMinuteSuspensions'))), -1, 2, ''),
           ('Ø HPI', lambda s: None, 1, 1, '')]


def metric_value(lab, f, r):
    if lab == 'Ø HPI':
        h = HPI.get(r['player']); return h['avg'] if h and h.get('events') else None
    return f(r['stats'])


info = {'spieler': NAME, 'team': TM[TEAM], 'position': POSN[POS], 'spiele': GAMES, 'minuten': round(MIN), 'kennzahlen': {}}
table_rows = ''
for lab, f, direction, dd, unit in MET:
    me = metric_value(lab, f, {'player': pid, 'stats': ROW})
    vals = [v for v in (metric_value(lab, f, r) for r in peers) if v is not None]
    if me is None:
        continue
    avg = sum(vals) / len(vals) if vals else None
    if direction:
        rk = 1 + sum((v > me + 1e-9) if direction > 0 else (v < me - 1e-9) for v in vals); bg, fg = rank_col(rk, len(vals))
        rcell = f'<td class="rk" style="background:{bg};color:{fg}">{rk}.<small style="display:block;font-size:14px;font-weight:600;opacity:.8">von {len(vals)}</small></td>'
    else:
        rk = None; rcell = '<td class="rk" style="color:#8a8a8a">–</td>'
    val = sg(me, dd) if lab.startswith(('Tore − xG', 'xG verhindert')) else de(me, dd) + unit
    table_rows += f'<tr><td class="lab">{lab}</td><td><b>{val}</b></td><td style="color:#8a8a8a">{de(avg, dd)}{unit if not lab.startswith(("Tore − xG", "xG verhindert")) else ""}</td>{rcell}</tr>'
    info['kennzahlen'][lab] = [round(me, 2), rk, len(vals)]

pages = {}
age = None
if PL[pid].get('dob'):
    b = datetime.fromisoformat(PL[pid]['dob']); now = datetime.now(); age = now.year - b.year - ((now.month, now.day) < (b.month, b.day))

# ------------------------------------------------------------------ 01 Titel
mime = mimetypes.guess_type(str(FOTO))[0] or 'image/jpeg'
photo = f'data:{mime};base64,' + base64.b64encode(FOTO.read_bytes()).decode()
if KEEPER:
    tot, xga, prev = kstats(ROW)
    chips = [(de(n_(ROW.get('goalKeeperShotsSaved')), 0), 'Paraden'), (de(n_(ROW.get('goalKeeperSaveAccuracy'))) + ' %', 'Quote'),
             (sg(prev), 'xG verhindert'), (de(HPI.get(pid, {}).get('avg')), 'Ø HPI')]
else:
    chips = [(de(n_(ROW.get('goalsScored')), 0), 'Tore'), (de(n_(ROW.get('shootingAccuracy'))) + ' %' if n_(ROW.get('shots')) else '–', 'Wurfquote'),
             (sg(n_(ROW.get('goalsScored')) - xg_of(ROW)), 'Tore − xG'), (de(HPI.get(pid, {}).get('avg')), 'Ø HPI')]
tcss = f'''body{{background:#0a0a0a}}.ph{{position:absolute;left:0;top:0;width:1080px;height:860px;object-fit:cover;object-position:{A_.fokus}% {A_.fokusy}%}}
.bib{{position:absolute;right:52px;top:500px;font-size:200px;font-weight:900;letter-spacing:-8px;line-height:1;color:rgba(10,10,10,.35);-webkit-text-stroke:4px {G};text-shadow:0 6px 30px rgba(0,0,0,.55)}}.bib small{{font-size:110px;letter-spacing:0;margin-right:6px}}
.fade{{position:absolute;left:0;right:0;top:420px;height:460px;background:linear-gradient(180deg,rgba(10,10,10,0),rgba(10,10,10,.85) 65%,#0a0a0a)}}
.topfade{{position:absolute;left:0;right:0;top:0;height:200px;background:linear-gradient(180deg,rgba(10,10,10,.75),rgba(10,10,10,0))}}
.tk{{position:absolute;left:64px;top:735px;font-size:28px;font-weight:800;letter-spacing:6px;color:{G};text-transform:uppercase}}
.nm{{position:absolute;left:58px;right:40px;top:780px;font-size:120px;font-weight:900;letter-spacing:-5px;line-height:.92;text-transform:uppercase;white-space:nowrap}}
.nm span{{color:{G}}}.ps{{position:absolute;left:64px;top:1010px;font-size:30px;color:#cfcfcf;display:flex;align-items:center;gap:14px}}.ps img{{width:44px;height:44px;background:#fff;border-radius:10px;padding:3px}}
.chips{{position:absolute;left:64px;right:64px;top:1085px;display:grid;grid-template-columns:repeat(4,1fr);gap:14px}}
.chips div{{background:#161616;border:1px solid #262626;border-radius:20px;padding:14px 8px;text-align:center}}.chips b{{display:block;font-size:42px;font-weight:900;letter-spacing:-1px}}.chips small{{font-size:17px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}}'''
parts = NAME.split(' ', 1)
pages['01_titel'] = f'''<html><head><style>{CSS}{tcss}</style></head><body><img class="ph" src="{photo}"><div class="topfade"></div><div class="fade"></div>{'<div class="bib"><small>#</small>' + BIB + '</div>' if BIB else ''}
<div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="tk">{A_.titel} · Spielerbilanz</div><div class="nm">{parts[0]}<br><span>{parts[1] if len(parts) > 1 else ''}</span></div>
<div class="ps"><img src="{crest(TEAM)}">{POSN[POS]} · {short(TM[TEAM])}{' · ' + str(age) + ' Jahre' if age else ''}</div>
<div class="chips">{''.join(f'<div><b>{a}</b><small>{b}</small></div>' for a, b in chips)}</div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div>
<script>const e=document.querySelector('.nm');let f=120;while(e.scrollWidth>e.clientWidth&&f>60){{f-=4;e.style.fontSize=f+'px'}}</script></body></html>'''

# ------------------------------------------------------------------ 02 Saison in Zahlen
kt = '.kt{font-size:25px;border-spacing:0 7px}.kt td{padding:9px 18px}.kt td.rk{width:96px;padding:5px 8px}'
body = f'''<div class="note" style="top:345px;font-size:22px;color:#cfcfcf">{GAMES} Spiele · {round(MIN)} Minuten ({de(MIN / max(1, GAMES), 0)} pro Spiel) · Rang unter allen {PLUR[POS]} {"ab 100 Würfen aufs Tor" if KEEPER else "ab 300 Minuten"}</div>
<table class="kt" style="top:390px"><tr><th></th><th>{parts[-1]}</th><th>Ø {POSS[POS]}</th><th>Rang</th></tr>{table_rows}</table>
<div class="note" style="top:1200px;font-size:18px">{"xG verhindert = erwartete − tatsächliche Gegentore; erwartet aus den Würfen aufs Tor je Abschlussart und der Ligaquote (2023/24–2026/27)." if KEEPER else "xG = erwartete Tore aus den eigenen Würfen je Abschlussart (Ligaquoten 2023/24–2026/27). Tore − xG > 0: bessere Verwertung als der Ligaschnitt."} Grün: oberes Drittel, rot: unteres Drittel.</div>'''
if A_.kurz:
    hv = HPI.get(pid) or {}
    tf = n_(ROW.get('technicalFaults'))
    fm = lambda v: de(v, 1) if v < 10 else de(v, 0)
    KR = [('Spiele', str(GAMES)), ('Einsatzzeit', f'{fm(MIN)} Min. (Ø {fm(MIN / max(1, GAMES))} pro Spiel)')]
    if KEEPER:
        tot, xga, prev = kstats(ROW)
        KR += [('Paraden', de(n_(ROW.get('goalKeeperShotsSaved')), 0)), ('Gegentore', de(n_(ROW.get('goalKeeperGoalsAgainst')), 0)),
               ('Paradenquote', de(n_(ROW.get('goalKeeperSaveAccuracy'))) + ' %' if tot else '–'), ('xG verhindert', sg(prev) if tot else '–')]
    else:
        sh_ = n_(ROW.get('shots'))
        KR += [('Tore / Würfe', f"{de(n_(ROW.get('goalsScored')), 0)} / {de(sh_, 0)}"), ('Wurfquote', de(n_(ROW.get('shootingAccuracy'))) + ' %' if sh_ else '–'),
               ('xG', de(xg_of(ROW)) if sh_ else '–'), ('Tore − xG', sg(n_(ROW.get('goalsScored')) - xg_of(ROW)) if sh_ else '–'),
               ('Assists', de(n_(ROW.get('assists')), 0)), ('Ballgewinne', de(n_(ROW.get('steals')), 0)), ('Techn. Fehler', de(tf, 0))]
    KR += [('Zeitstrafen', de(n_(ROW.get('twoMinuteSuspensions')), 0)),
           ('Ø HPI', f"{de(hv['avg'])} ({hv.get('matchdays', '?')} Spieltage mit Wertung)" if hv.get('events') else '–')]
    rows_k = ''.join(f'<tr><td class="lab">{a}</td><td style="text-align:right"><b>{b}</b></td></tr>' for a, b in KR)
    body = f'''<div class="note" style="top:345px;font-size:22px;color:#cfcfcf">{GAMES} Spiele · {fm(MIN)} Minuten Einsatzzeit in der Hinrunde</div>
<table class="kt" style="top:390px"><tr><th></th><th style="text-align:right">{parts[-1]}</th></tr>{rows_k}</table>
<div class="note" style="top:1170px;font-size:18px">Kurzbilanz: Bei weniger als 300 Minuten Einsatzzeit sind Werte pro 60 Minuten und Ränge gegen die Position nicht aussagekräftig. Deshalb nur absolute Zahlen der Hinrunde.</div>'''
    pages['02_zahlen'] = page(f'{A_.titel} · {NAME}', 'Die Saison in Zahlen', f'{POSN[POS]} · {TM[TEAM]}', body, kt)
else:
    pages['02_zahlen'] = page(f'{A_.titel} · {NAME}', 'Die Saison in Zahlen', f'{POSN[POS]} · {TM[TEAM]}', body, kt)

# ------------------------------------------------------------------ 03 Spiel für Spiel
trend = dict((int(r), v) for r, v in m['hpiTrends'].get(pid, []))
games = []
for nr in m.get('rounds', []):
    f = DATA / f'round-{nr}.json'
    if not f.exists():
        continue
    rd = json.loads(f.read_text())
    r = next((x for x in rd.get('keeper' if KEEPER else 'field', []) if x['player'] == pid), None)
    mt = next((x for x in m['matches'] if x['spieltag'] == nr and TEAM in (x['homeId'], x['awayId'])), None)
    if not mt:
        continue
    home = mt['homeId'] == TEAM; opp = mt['awayId'] if home else mt['homeId']
    s = (r or {}).get('stats') or {}
    played = n_(s.get('games')) > 0 and mins(s) > 0
    if KEEPER:
        tot, xga, prev = kstats(s) if played else (0, 0, 0)
        val, sub = (int(n_(s.get('goalKeeperShotsSaved'))), f'{de(n_(s.get("goalKeeperSaveAccuracy")), 0)} %') if played and tot else ((0, 'kein Wurf') if played else (None, ''))
        extra = prev if played and tot else None
    else:
        val = int(n_(s.get('goalsScored'))) if played else None
        sh = n_(s.get('shots')); sub = f'{int(n_(s.get("goalsScored")))}/{int(sh)}' if played else ''
        extra = (n_(s.get('goalsScored')) - xg_of(s)) if played and sh else None
    games.append(dict(nr=nr, opp=opp, home=home, val=val, sub=sub, extra=extra, hpi=trend.get(nr), mins=mins(s) if played else 0, stats=s))
mx = max([g['val'] or 0 for g in games] + [1])
cols = ''
for g in games:
    h = 0 if g['val'] is None else 420 * g['val'] / mx
    ex = '' if g['extra'] is None else f'<div style="font-size:15px;font-weight:800;color:{G if g["extra"] > 0.05 else RED if g["extra"] < -0.05 else "#9a9a9a"}">{sg(g["extra"])}</div>'
    hp = g['hpi']; hb, hf = cell_color(((hp or 70) - 70) / 15)
    cols += f'''<div class="gc"><div class="bar"><b>{'' if g['val'] is None else g['val']}</b><i style="height:{h:.0f}px;{'background:#333' if g['val'] is None else ''}"></i></div>
<small>{g['sub'] or '–'}</small>{ex}<span class="hp" style="background:{hb if hp else '#1d1d1d'};color:{hf if hp else '#666'}">{de(hp, 0) if hp else '–'}</span>
<img src="{crest(g['opp'])}"><em>{'H' if g['home'] else 'A'}</em></div>'''
gcss = f'''.games{{position:absolute;left:52px;right:52px;top:400px;display:flex;gap:6px;align-items:flex-end}}.gc{{flex:1 1 0;min-width:0;text-align:center;font-size:14px;color:#9a9a9a}}
.gc .bar{{height:470px;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}}.gc .bar b{{font-size:26px;color:#fff;margin-bottom:6px}}.gc i{{display:block;width:80%;background:{G};border-radius:8px 8px 0 0}}
.gc small{{display:block;font-size:14px;margin-top:8px;white-space:nowrap}}.gc .hp{{display:block;margin:10px auto 6px;border-radius:8px;font-size:17px;font-weight:800;padding:4px 0;width:90%}}
.gc img{{width:40px;height:40px;background:#fff;border-radius:9px;padding:3px;margin-top:6px}}.gc em{{display:block;font-style:normal;font-size:13px;margin-top:4px}}'''
lab_val, lab_sub, lab_ex = ('Paraden', 'Paradenquote', 'xG verhindert') if KEEPER else ('Tore', 'Tore/Würfe', 'Tore − xG')
best = max([g for g in games if g['hpi']], key=lambda g: g['hpi'], default=None)
body = f'''<div class="games">{cols}</div>
<div class="note" style="top:1080px;font-size:20px;line-height:1.7">Balken: {lab_val} · darunter {lab_sub}, {lab_ex} und HPI des Spieltags (Farbe: grün über, rot unter 70) · – = ohne Einsatz · Wappen: Gegner, H/A = Heim/Auswärts.<br>
{f'Bester Spieltag nach HPI: <b style="color:#fff">{de(best["hpi"])}</b> am {best["nr"]}. Spieltag gegen {short(TM[best["opp"]])}.' if best else ''}</div>'''
pages['03_spiele'] = page(f'{A_.titel} · {NAME}', 'Spiel für Spiel', f'{lab_val}, {lab_ex} und HPI je Spieltag', body, gcss)
info['spiele_detail'] = [(g['nr'], short(TM[g['opp']]), g['val'], g['sub'], None if g['extra'] is None else round(g['extra'], 1), g['hpi']) for g in games]

# ------------------------------------------------------------------ 04 Abschlussarten / Paraden nach Wurfart
LAB = {k: v for k, v in XG.CATS}
bars = ''
if KEEPER:
    fc = XG.faced(ROW)
    for k, _ in XG.CATS:
        f_, sv = fc.get(k, (0, 0))
        if f_ < 3:
            continue
        q = 100 * sv / f_; lq = 100 * (1 - rates[k]['goalOnTarget']); d = q - lq
        bars += f'''<div class="cr"><div class="cl"><b>{LAB[k]}</b><small>{int(round(sv))} Paraden bei {int(round(f_))} Würfen</small></div><div class="ct"><i style="width:{min(100, q):.0f}%"></i><u style="left:{min(100, lq):.0f}%"></u></div>
<div class="cv"><b>{de(q)} %</b><small style="color:{G if d > 0 else RED}">{sg(d)} zur Liga</small></div></div>'''
    sub4, note4 = 'Paradenquote je Abschlussart', 'Weiße Linie: Ligaschnitt der Paradenquote dieser Abschlussart (2023/24–2026/27). Durchbruch/sonstige = Feldwürfe ohne eigene Kategorie, überwiegend Durchbrüche.'
    info['wurfarten'] = {LAB[k]: [round(sv), round(f_)] for k, (f_, sv) in fc.items() if f_ >= 3}
else:
    at = XG.attempts(ROW)
    for k, _ in XG.CATS:
        a, g = at.get(k, (0, 0))
        if a < 3:
            continue
        q = 100 * g / a; lq = 100 * rates[k]['conv']; d = g - a * rates[k]['conv']
        bars += f'''<div class="cr"><div class="cl"><b>{LAB[k]}</b><small>{int(round(g))} Tore bei {int(round(a))} Würfen</small></div><div class="ct"><i style="width:{min(100, q):.0f}%"></i><u style="left:{min(100, lq):.0f}%"></u></div>
<div class="cv"><b>{de(q)} %</b><small style="color:{G if d > 0 else RED}">{sg(d)} Tore zu xG</small></div></div>'''
    sub4, note4 = 'Wurfquote je Abschlussart gegen den Ligaschnitt', 'Weiße Linie: Ligaquote dieser Abschlussart (2023/24–2026/27). Durchbruch/sonstige = Feldwürfe ohne eigene Kategorie, überwiegend Durchbrüche. Würfe einer Art ohne Treffer zählt die HBL dort mit.'
    info['wurfarten'] = {LAB[k]: [round(g), round(a)] for k, (a, g) in at.items() if a >= 3}
ccss = f'''.cr{{display:grid;grid-template-columns:300px 1fr 190px;gap:24px;align-items:center;background:#161616;border-radius:18px;padding:18px 24px;margin-bottom:12px}}
.cl b{{display:block;font-size:28px}}.cl small,.cv small{{font-size:18px;color:#9a9a9a}}.ct{{position:relative;height:26px;background:#262626;border-radius:13px}}.ct i{{position:absolute;left:0;top:0;bottom:0;background:{G};border-radius:13px}}
.ct u{{position:absolute;top:-8px;bottom:-8px;width:4px;background:#fff;border-radius:2px}}.cv{{text-align:right}}.cv b{{display:block;font-size:32px;font-weight:900}}'''
body = f'<div style="position:absolute;top:370px;left:64px;right:64px">{bars}</div><div class="note" style="top:1185px;font-size:19px">{note4}</div>'
pages['05_wurfarten'] = page(f'{A_.titel} · {NAME}', 'Paraden nach Wurfart' if KEEPER else 'Abschlussarten', sub4, body, ccss)

# ------------------------------------------------------------------ 05 Spielphasen
srid = t['playerMap'].get(pid)
PH = ['0–10', '10–20', '20–30', '30–40', '40–50', '50–60']
if KEEPER:
    sv_ph, ga_ph = [0] * 6, [0] * 6
    for fpath in DATA.glob('match-reports/*.json'):
        if fpath.name == 'index.json':
            continue
        rep = json.loads(fpath.read_text())
        for e in rep.get('timeline', []):
            mt_ = e.get('match_time')
            if not mt_:
                continue
            j = min(5, max(0, (int(mt_) - 1) // 10)); ps = e.get('players', [])
            if e['type'] == 'score_change' and any(p.get('id') == srid and p.get('type') == 'goalkeeper' for p in ps):
                ga_ph[j] += 1
            elif e['type'] in ('shot_saved', 'seven_m_missed') and any(p.get('id') == srid and p.get('type') == 'saved' for p in ps):
                sv_ph[j] += 1
    val_ph = [100 * s / (s + g) if s + g else None for s, g in zip(sv_ph, ga_ph)]
    cnt = [f'{s}/{s + g}' for s, g in zip(sv_ph, ga_ph)]; big = 'Paradenquote'
else:
    rec = t['players'].get(srid, {})
    gl, sh = rec.get('phaseGoals', [0] * 6), rec.get('phaseShots', [0] * 6)
    val_ph = [100 * g / s if s else None for g, s in zip(gl, sh)]; cnt = [f'{g}/{s}' for g, s in zip(gl, sh)]; big = 'Wurfquote'
valid = [v for v in val_ph if v is not None]; avg = sum(valid) / len(valid) if valid else 0
cells = ''.join(f'<td style="background:{cell_color(((v or avg) - avg) / 15)[0]};color:{cell_color(((v or avg) - avg) / 15)[1]}"><b>{de(v, 0) + " %" if v is not None else "–"}</b><small>{c}</small></td>' for v, c in zip(val_ph, cnt))
bj = max(range(6), key=lambda j: val_ph[j] if val_ph[j] is not None else -1); wj = min(range(6), key=lambda j: val_ph[j] if val_ph[j] is not None else 999)
body = f'''<table class="pt" style="top:420px"><tr>{''.join(f'<th>{p}<br><small>Min.</small></th>' for p in PH)}</tr><tr>{cells}</tr></table>
<div class="note" style="top:720px;font-size:30px;color:#d6d6d6;line-height:1.6">Stärkste Phase: <b style="color:{G}">Minute {PH[bj]}</b> ({de(val_ph[bj], 0)} %).<br>Schwächste Phase: <b style="color:{RED}">Minute {PH[wj]}</b> ({de(val_ph[wj], 0)} %).</div>
<div class="note" style="top:1150px;font-size:20px">{big} je 10-Minuten-Abschnitt aus den Sportradar-Ereignisdaten, darunter {'Paraden/Würfe aufs Tor' if KEEPER else 'Tore/Würfe'}. Farbe relativ zum eigenen Schnitt; kleine Stichproben schwanken stark.</div>'''
pages['06_phasen'] = page(f'{A_.titel} · {NAME}', 'Spielphasen', f'{big} je 10 Minuten', body, '.pt td{padding:30px 4px}.pt td b{font-size:42px}.pt td small{font-size:20px}')
info['phasen'] = dict(zip(PH, cnt))

# ------------------------------------------------------------------ 08 xG im Saisonverlauf (kumuliert)
cg, cx_, labels = [0.0], [0.0], ['']
for g in games:
    s_ = g.get('stats') or {}
    if g['val'] is None:
        a_, x_ = 0.0, 0.0
    elif KEEPER:
        tot_, xga_, _ = kstats(s_); a_, x_ = n_(s_.get('goalKeeperGoalsAgainst')) if tot_ else 0.0, xga_
    else:
        a_, x_ = n_(s_.get('goalsScored')), xg_of(s_)
    cg.append(cg[-1] + a_); cx_.append(cx_[-1] + x_); labels.append(str(g['nr']))
season_x = kstats(ROW)[1] if KEEPER else xg_of(ROW)
if cx_[-1] > 0:
    cx_ = [v * season_x / cx_[-1] for v in cx_]
W_, H_, L_, T_ = 952, 560, 70, 30
mxv = max(cg + cx_ + [1])
X_ = lambda i: L_ + i * (W_ - L_ - 30) / max(1, len(cg) - 1); Y_ = lambda v: T_ + (H_ - T_ - 50) * (1 - v / mxv)
grid = ''.join(f'<line x1="{L_}" x2="{W_ - 20}" y1="{Y_(v):.0f}" y2="{Y_(v):.0f}" stroke="#262626"/><text x="{L_ - 12}" y="{Y_(v) + 6:.0f}" fill="#7a7a7a" font-size="17" text-anchor="end">{int(v)}</text>' for v in [mxv * k / 4 for k in range(5)])
xl = ''.join(f'<text x="{X_(i):.0f}" y="{H_ - 18}" fill="#7a7a7a" font-size="15" text-anchor="middle">{l}</text>' for i, l in enumerate(labels) if l)
pa = ' '.join(f'{X_(i):.0f},{Y_(v):.0f}' for i, v in enumerate(cg)); px = ' '.join(f'{X_(i):.0f},{Y_(v):.0f}' for i, v in enumerate(cx_))
gap = ''.join(f'<line x1="{X_(i):.0f}" x2="{X_(i):.0f}" y1="{Y_(a):.0f}" y2="{Y_(b):.0f}" stroke="{(G if (a > b) != KEEPER else RED)}" stroke-width="3" opacity=".35"/>' for i, (a, b) in enumerate(zip(cg, cx_)) if i)
la, lx = ('Gegentore', 'xGOT gegen') if KEEPER else ('Tore', 'xG')
svg = f'<svg width="{W_}" height="{H_}">{grid}{gap}<polyline points="{px}" fill="none" stroke="#9a9a9a" stroke-width="4" stroke-dasharray="10 7"/><polyline points="{pa}" fill="none" stroke="{G}" stroke-width="5"/>{xl}</svg>'
diffs = [(a - b) for a, b in zip(cg, cx_)]
dfin = diffs[-1] if KEEPER is False else -(diffs[-1])
steps = [(labels[i], (cg[i] - cg[i - 1]) - (cx_[i] - cx_[i - 1])) for i in range(1, len(cg))]
best_ = (min if KEEPER else max)(steps, key=lambda z: z[1]); worst_ = (max if KEEPER else min)(steps, key=lambda z: z[1])
ng = lambda nr: next(g for g in games if str(g['nr']) == nr)
txt = (f'Nach {GAMES} Spielen: <b style="color:#fff">{int(cg[-1])}</b> {la} bei <b style="color:#fff">{de(cx_[-1])}</b> {lx} '
       f'(<b style="color:{G if dfin > 0 else RED}">{sg(dfin)}</b> {"verhinderte Tore" if KEEPER else "Tore über Erwartung"}).<br>'
       f'Bestes Spiel: {best_[0]}. Spieltag gegen {short(TM[ng(best_[0])["opp"]])} ({sg(-best_[1] if KEEPER else best_[1])}) · '
       f'schwächstes: {worst_[0]}. Spieltag gegen {short(TM[ng(worst_[0])["opp"]])} ({sg(-worst_[1] if KEEPER else worst_[1])}).')
leg = (f'<span style="display:inline-block;width:34px;height:5px;background:{G};vertical-align:middle;margin-right:8px"></span>{la} '
       f'<span style="display:inline-block;width:34px;height:0;border-top:4px dashed #9a9a9a;vertical-align:middle;margin:0 8px 0 24px"></span>{lx} (erwartet)')
body = f'''<div class="note" style="top:345px;font-size:21px;color:#cfcfcf">{leg}</div><div style="position:absolute;top:390px;left:64px">{svg}</div>
<div class="note" style="top:975px;font-size:23px;color:#d6d6d6;line-height:1.6">{txt}</div>
<div class="note" style="top:1185px;font-size:18px">Aufsummiert je Spieltag (x-Achse). {"xGOT gegen = erwartete Gegentore aus den Würfen aufs Tor." if KEEPER else "xG = erwartete Tore aus allen eigenen Würfen."} Ligaquoten je Abschlussart 2023/24–2026/27. Grün schattiert: {"weniger Gegentore als erwartet" if KEEPER else "mehr Tore als erwartet"}.</div>'''
pages['04_xgverlauf'] = page(f'{A_.titel} · {NAME}', 'xG im Saisonverlauf', f'{la} gegen {lx}, aufsummiert', body)
info['xg_verlauf'] = {'ist': cg[-1], 'erwartet': round(cx_[-1], 1), 'differenz': round(dfin, 1)}

# ------------------------------------------------------------------ 09 Vergleich zur Vorsaison
prevf = DATA / 'history' / '2025-26.json'
if prevf.exists():
    PH_ = json.loads(prevf.read_text())
    prow_ = next((r for r in PH_['keeper' if KEEPER else 'field'] if r.get('spieler_id') == pid), None)
    phpi = next((r for r in PH_.get('hpi', []) if r.get('spieler_id') == pid), None)
    ppos = {r['player']: r['position'] for r in PH_.get('roster', [])}
    if prow_:
        def ppeer_vals(f):
            rr = PH_['keeper'] if KEEPER else PH_['field']
            pool = [r for r in rr if ppos.get(r.get('spieler_id')) == POS and (sum(fv for fv, _ in XG.faced(r).values()) >= 100 if KEEPER else n_(r.get('games')) >= 10)]
            return [v for v in (f(r) for r in pool) if v is not None]
        CMP = ([('Spiele', lambda s: n_(s.get('games')), 0, None), ('Paradenquote', lambda s: n_(s.get('goalKeeperSaveAccuracy')), 1, 1),
                ('Paraden pro Spiel', lambda s: n_(s.get('goalKeeperShotsSaved')) / max(1, n_(s.get('games'))), 1, 1),
                ('xG verhindert pro Spiel', lambda s: kstats(s)[2] / max(1, n_(s.get('games'))), 2, 1), ('Würfe aufs Tor pro Spiel', lambda s: kstats(s)[0] / max(1, n_(s.get('games'))), 1, None)]
               if KEEPER else
               [('Spiele', lambda s: n_(s.get('games')), 0, None), ('Tore pro Spiel', lambda s: n_(s.get('goalsScored')) / max(1, n_(s.get('games'))), 1, 1),
                ('Wurfquote', lambda s: n_(s.get('shootingAccuracy')), 1, 1), ('xG pro Spiel', lambda s: xg_of(s) / max(1, n_(s.get('games'))), 1, 1),
                ('Tore − xG pro Spiel', lambda s: (n_(s.get('goalsScored')) - xg_of(s)) / max(1, n_(s.get('games'))), 2, 1),
                ('Assists pro Spiel', lambda s: n_(s.get('assists')) / max(1, n_(s.get('games'))), 2, 1), ('7-m-Tore pro Spiel', lambda s: n_(s.get('sevenMetreGoalsScored')) / max(1, n_(s.get('games'))), 1, None)])
        rows_ = ''; info['vorjahr'] = {}
        for lab, f, dd, direction in CMP:
            a, b = f(ROW), f(prow_)
            if a is None or b is None:
                continue
            d = a - b
            col = '#bdbdbd' if direction is None or abs(d) < 1e-9 else (G if d * direction > 0 else RED)
            rk = ''
            if direction:
                cv, pv = [metric for metric in [f(r['stats']) for r in peers] if metric is not None], ppeer_vals(f)
                r_now = 1 + sum((v > a + 1e-9) if direction > 0 else (v < a - 1e-9) for v in cv); r_prev = 1 + sum((v > b + 1e-9) if direction > 0 else (v < b - 1e-9) for v in pv)
                rk = f'<td style="color:#9a9a9a">{r_prev}. → <b style="color:#fff">{r_now}.</b></td>'
            else:
                rk = '<td></td>'
            unit = ' %' if 'quote' in lab.lower() else ''
            rows_ += f'<tr><td class="lab">{lab}</td><td style="color:#9a9a9a">{de(b, dd)}{unit}</td><td><b>{de(a, dd)}{unit}</b></td><td style="color:{col};font-weight:800">{sg(d, dd) if direction else ""}</td>{rk}</tr>'
            info['vorjahr'][lab] = [round(b, 2), round(a, 2)]
        hv_now, hv_prev = HPI.get(pid, {}).get('avg'), (phpi or {}).get('avg')
        if hv_now and hv_prev:
            d = hv_now - hv_prev
            rows_ += f'<tr><td class="lab">Ø HPI</td><td style="color:#9a9a9a">{de(hv_prev)}</td><td><b>{de(hv_now)}</b></td><td style="color:{G if d > 0 else RED};font-weight:800">{sg(d)}</td><td></td></tr>'
            info['vorjahr']['Ø HPI'] = [round(hv_prev, 1), round(hv_now, 1)]
        pteam = prow_.get('team') or ''
        body = f'''<table class="kt" style="top:390px"><tr><th></th><th>2025/26</th><th>Hinrunde 26/27</th><th>Δ</th><th>Rang Pos.</th></tr>{rows_}</table>
<div class="note" style="top:1150px;font-size:19px">2025/26: ganze Saison{(" bei " + pteam) if pteam and pteam != TM[TEAM] else ""}. Rang Pos. = Rang unter allen {PLUR[POS]} (Vorsaison → jetzt), {"ab 100 Würfen aufs Tor" if KEEPER else "ab 10 Spielen bzw. 300 Minuten"}. Werte pro Spiel, weil die Einsatzzeiten 2025/26 unvollständig erfasst sind. xG beider Spielzeiten mit denselben Ligaquoten.</div>'''
        pages['07_vorjahr'] = page(f'{A_.titel} · {NAME}', 'Gegen die Vorsaison', 'Saison 2025/26 im Vergleich zur Hinrunde 2026/27', body, '.kt{font-size:25px;border-spacing:0 8px}.kt td{padding:11px 16px}')

# ------------------------------------------------------------------ 10 Rückrunden-Check
done_ = max(g['nr'] for g in games)
rest_ = sorted([x for x in m['matches'] if TEAM in (x['homeId'], x['awayId']) and x['spieltag'] > done_ and x.get('anwurf_utc')], key=lambda x: x['spieltag'])
byopp = {g['opp']: g for g in games}
rr_ = ''
for x in rest_:
    o = x['awayId'] if x['homeId'] == TEAM else x['homeId']; h1 = byopp.get(o)
    kt_ = datetime.fromisoformat(x['anwurf_utc'].replace('Z', '')[:19]).replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo('Europe/Berlin'))
    if h1 and h1['val'] is not None:
        ex = '' if h1['extra'] is None else f' <span style="color:{G if h1["extra"] > 0.05 else RED if h1["extra"] < -0.05 else "#9a9a9a"}">{sg(h1["extra"])}</span>'
        hp_ = h1['hpi']; hb, hf = cell_color(((hp_ or 70) - 70) / 15)
        perf = f'{h1["val"]} {"Par." if KEEPER else ("Tor" if str(h1["val"]) == "1" else "Tore")} <small style="color:#9a9a9a">{h1["sub"]}</small>{ex}'
        hcell = f'<span style="background:{hb};color:{hf};border-radius:7px;padding:1px 8px;font-weight:800">{de(hp_, 0) if hp_ else "–"}</span>'
    else:
        perf, hcell = '<span style="color:#6b6b6b">ohne Einsatz</span>', ''
    rr_ += f'''<div class="rr"><span class="n">{x["spieltag"]}.</span><span class="d">{kt_:%d.%m.}</span><span class="o"><img src="{crest(o)}">{"vs." if x["homeId"] == TEAM else "in"} {short(TM[o])}</span><span class="p">{perf}</span><span class="h">{hcell}</span></div>'''
rcss = '''.rr{display:grid;grid-template-columns:54px 86px 1fr 250px 70px;align-items:center;background:#161616;border-radius:11px;padding:3px 14px;margin-bottom:5px;font-size:19px}
.rr .n{color:#7a7a7a}.rr .d{color:#bdbdbd}.rr .o{display:flex;align-items:center;gap:10px;color:#e5e5e5}.rr img{width:28px;height:28px;background:#fff;border-radius:6px;padding:2px}.rr .p{text-align:right}.rr .h{text-align:right}'''
body = f'''<div class="note" style="top:338px;font-size:18px;color:#bdbdbd">Spieltag · Datum · Gegner der Rückrunde · Hinspiel: {"Paraden (Quote) und xG verhindert" if KEEPER else "Tore (Tore/Würfe) und Tore − xG"} · HPI im Hinspiel</div>
<div style="position:absolute;top:372px;left:64px;right:64px">{rr_}</div>'''
pages['09_rueckrunde'] = page(f'{A_.titel} · {NAME}', 'Rückrunden-Check', 'Die Gegner der Rückrunde und das jeweilige Hinspiel', body, rcss)

# ------------------------------------------------------------------ 07 Stärken, Schwächen, Ausblick (rein aus den Daten abgeleitet)
FMT = {lab: (dd, unit) for lab, f, direction, dd, unit in MET}
def kz(lab):
    v, rk, nn = info['kennzahlen'][lab]; dd, unit = FMT[lab]
    return (sg(v, dd) if lab.startswith(('Tore − xG', 'xG verhindert')) else de(v, dd) + unit), rk, nn
strong, weak = [], []
for lab, (v, rk, nn) in info['kennzahlen'].items():
    if rk is None or lab in ('Einsatzzeit pro Spiel',) or (lab in ('Paraden', 'Tore') and rk > round(2 * nn / 3)):
        continue
    txt, _, _ = kz(lab)
    if rk <= max(1, round(nn / 3)):
        strong.append((rk / nn, f'{lab}: {txt}', f'Platz {rk} von {nn} {PLUR[POS]}'))
    elif rk > round(2 * nn / 3):
        weak.append((-(rk / nn), f'{lab}: {txt}', f'Platz {rk} von {nn} {PLUR[POS]}'))
types = []
if KEEPER:
    for k, (f_, sv) in XG.faced(ROW).items():
        if f_ >= 10:
            types.append((sv - f_ * (1 - rates[k]['goalOnTarget']), k, f_, sv))
    for d, k, f_, sv in types:
        line = (f'{LAB[k]}: {de(100 * sv / f_)} % Paraden', f'{sg(d)} Paraden gegenüber dem Ligaschnitt ({int(round(sv))} von {int(round(f_))})')
        if d >= 2: strong.append((-abs(d) / 10, *line))
        elif d <= -2: weak.append((-abs(d) / 10, *line))
else:
    for k, (a, g) in XG.attempts(ROW).items():
        if a >= 10:
            types.append((g - a * rates[k]['conv'], k, a, g))
    for d, k, a, g in types:
        line = (f'{LAB[k]}: {int(round(g))}/{int(round(a))} ({de(100 * g / a)} %)', f'{sg(d)} Tore gegenüber dem Ligaschnitt dieser Abschlussart')
        if d >= 2: strong.append((-abs(d) / 10, *line))
        elif d <= -2: weak.append((-abs(d) / 10, *line))
dedup = lambda L: [x for x in L if not (x[1].startswith('xG verhindert /60') and any(y[1].startswith('xG verhindert:') for y in L))]
strong = dedup(sorted(strong))[:4]; weak = dedup(sorted(weak))[:3]
if len(strong) < 2:  # keine klaren Stärken: die relativ besten Werte zeigen
    have = {a for _, a, _ in strong}
    order = [lab for lab, *_ in MET]
    ranked = sorted([(rk / nn, order.index(lab), lab) for lab, (v, rk, nn) in info['kennzahlen'].items() if rk and lab not in ('Einsatzzeit pro Spiel', 'Paraden', 'Tore')])
    seven = any(a.startswith('7 m') for a in have)
    for q, _, lab in ranked:
        if seven and lab.startswith('7-m'):
            continue
        txt, rk, nn = kz(lab); strong.append((q, f'{lab}: {txt}', f'Bester Rang: Platz {rk} von {nn} {PLUR[POS]}')); break
    if len(strong) < 2:
        for d, k, x_, y_ in sorted(types, reverse=True)[:1]:
            a = f'{LAB[k]}: {de(100 * y_ / x_)} %' + (' Paraden' if KEEPER else '')
            if d > -1 and not any(z.startswith(LAB[k]) for _, z, _ in strong): strong.append((0, a, f'Beste Abschlussart im Vergleich zur Liga ({sg(d)} {"Paraden" if KEEPER else "Tore"})'))
out = []
hp = [g['hpi'] for g in games if g['hpi']]
if len(hp) >= 8:
    last, rest = sum(hp[-5:]) / 5, sum(hp[:-5]) / len(hp[:-5])
    out.append(('Form', f'Ø HPI der letzten fünf Spiele {de(last)} gegenüber {de(rest)} davor ({sg(last - rest)}).'))
neg = sorted(t_ for t_ in types if t_[0] < -1)
if neg:
    d, k, x_, y_ = neg[0]
    out.append(('Größter Hebel', f'{LAB[k]}: Auf Ligaschnitt wären das {de(-d)} {"Paraden" if KEEPER else "Tore"} mehr in der Hinrunde gewesen.'))
elif types:
    d, k, x_, y_ = max(types)
    out.append(('Größte Waffe', f'{LAB[k]}: {sg(d)} {"Paraden" if KEEPER else "Tore"} über Ligaschnitt. Darauf baut die Rückrunde.'))
if KEEPER:
    pm = MIN / max(1, GAMES)
    out.append(('Rolle', f'{de(pm, 0)} Minuten pro Spiel, {"Stammkraft im Tor" if pm >= 30 else "Ergänzung im Torhütergespann"}.'))
done = max(g['nr'] for g in games)
nxt = sorted([x for x in m['matches'] if TEAM in (x['homeId'], x['awayId']) and x.get('anwurf_utc') and x.get('heimtore') is None and x['spieltag'] > done], key=lambda x: x['anwurf_utc'])[:1]
if nxt:
    x = nxt[0]; o = x['awayId'] if x['homeId'] == TEAM else x['homeId']
    kt_ = datetime.fromisoformat(x['anwurf_utc'].replace('Z', '')[:19]).replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo('Europe/Berlin'))
    out.append(('Nächstes Spiel', f'{["Mo","Di","Mi","Do","Fr","Sa","So"][kt_.weekday()]}, {kt_:%d.%m.} {"gegen" if x["homeId"] == TEAM else "in"} {short(TM[o])} ({x["spieltag"]}. Spieltag).'))
def card(title, color, items):
    li = ''.join(f'<li><b>{a}</b><span>{b}</span></li>' for a, b in items) or '<li><span>Keine deutliche Ausprägung.</span></li>'
    return f'<div class="sw" style="border-left-color:{color}"><h3 style="color:{color}">{title}</h3><ul>{li}</ul></div>'
swcss = ('.sw{background:#161616;border:1px solid #262626;border-left:8px solid;border-radius:20px;padding:16px 28px;margin-bottom:14px}.sw h3{margin:0 0 6px;font-size:22px;letter-spacing:3px;text-transform:uppercase}'
         '.sw ul{margin:0;padding:0;list-style:none}.sw li{padding:7px 0;border-top:1px solid #232323}.sw li:first-child{border-top:0}.sw li b{display:block;font-size:25px;font-weight:800}.sw li span{font-size:19px;color:#a8a8a8}')
body = f'<div style="position:absolute;top:375px;left:64px;right:64px">{card("Stärken", G, [(a, b) for _, a, b in strong])}{card("Schwächen", RED, [(a, b) for _, a, b in weak])}{card("Ausblick", "#e8e8e8", out)}</div>'
if A_.fazit:
    pages['10_fazit'] = page(f'{A_.titel} · {NAME}', 'Stärken &amp; Schwächen', 'Und der Ausblick auf die Rückrunde', body, swcss)
info['fazit'] = {'staerken': [(a, b) for _, a, b in strong], 'schwaechen': [(a, b) for _, a, b in weak], 'ausblick': out}

# ------------------------------------------------------------------ Rendern (+ 06 Radar von der Seite, mit xG-Quoten)
PRE = f'7scouting_bilanz_{re.sub(r"[^a-z]+", "_", NAME.lower()).strip("_")}'
files = []
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(A_.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350})
        if A_.kurz:
            pages = {k: v for k, v in pages.items() if k in ('01_titel', '02_zahlen', '03_spiele', '09_rueckrunde')}
        if A_.seiten:
            pages = {k: v for k, v in pages.items() if k in A_.seiten.split(',')}
        for k, html in pages.items():
            pg.set_content(html); pg.wait_for_timeout(300); f = OUT / f'{PRE}_{k}.png'; pg.screenshot(path=str(f)); files.append(str(f))
        if A_.kurz or (A_.seiten and '08_radar' not in A_.seiten.split(',')):
            raise StopIteration
        main_patched = dict(m); main_patched['xgRates'] = {k: {'conv': r['conv'], 'goalOnTarget': r['goalOnTarget']} for k, r in rates.items()}
        body_main = json.dumps(main_patched, ensure_ascii=False)
        sp = b.new_page(viewport={'width': 1300, 'height': 1500}, device_scale_factor=2)
        sp.route('**/data/main.json*', lambda route: route.fulfill(status=200, content_type='application/json', body=body_main))
        sp.goto(f'http://localhost:{A_.port}/#player/{pid}'); sp.wait_for_selector('.radar-graphic svg', timeout=60000); sp.wait_for_timeout(1200)
        sp.locator('.radar-graphic').first.screenshot(path=str(OUT / '_radar.png'))
        rad = base64.b64encode((OUT / '_radar.png').read_bytes()).decode()
        body = f'''<div class="card" style="top:370px;height:820px;padding:0;background:#fff;overflow:hidden;display:flex;align-items:center;justify-content:center"><img src="data:image/png;base64,{rad}" style="height:100%;object-fit:contain"></div>
<div class="note" style="top:1205px;font-size:19px">Weiter außen = besserer Rang unter allen {PLUR[POS]}. Mengen pro 60 Minuten, Quoten in %. Neu: {"xG verhindert" if KEEPER else "xG und Tore − xG"}.</div>'''
        pg.set_content(page(f'{A_.titel} · {NAME}', 'Positionsradar', f'Saison 2026/27 im Vergleich mit allen {PLUR[POS]}', body)); pg.wait_for_timeout(300)
        f = OUT / f'{PRE}_08_radar.png'; pg.screenshot(path=str(f)); files.append(str(f))
        b.close()
except StopIteration:
    pass
finally:
    srv.terminate()
info['dateien'] = files
print(json.dumps(info, ensure_ascii=False, indent=1))
