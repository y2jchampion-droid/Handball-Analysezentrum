"""Sammelgrafik „Weitere Einsätze“ (7Scouting-Design, 1080×1350) für Spieler mit sehr wenig Einsatzzeit.

    python3 scripts/weitere_einsaetze.py --team Hannover --out <Ordner> \
        --spieler "Kjell Kothe=<foto>" "Bendix Dietzsch=<foto>" ... [--fokusy "Kjell Kothe=10"]

Je Spieler eine Karte: Foto, Trikotnummer, Position, Spiele im Kader, Spiele mit Spielzeit, Minuten,
Tore/Würfe bzw. Paraden und die Gegner (grün = mit Spielzeit, grau = im Kader ohne Spielzeit).
"""
import argparse, base64, json, mimetypes, os, re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
G = '#22c55e'
ap = argparse.ArgumentParser()
ap.add_argument('--team', default='Hannover')
ap.add_argument('--out', required=True)
ap.add_argument('--spieler', nargs='+', required=True, help='"Name=Foto"')
ap.add_argument('--fokusy', nargs='*', default=[], help='"Name=Prozent" vertikale Bildposition (Standard 15)')
ap.add_argument('--titel', default='Hinrunde 2026/27')
ap.add_argument('--stand', default=datetime.now(ZoneInfo('Europe/Berlin')).strftime('%d.%m.%Y'))
A_ = ap.parse_args()
OUT = Path(A_.out).resolve(); OUT.mkdir(parents=True, exist_ok=True)
os.chdir(ROOT / 'site')

m = json.load(open('data/main.json'))
TM = {x['id']: x['name'] for x in m['teams']}
TEAM = next(i for i in TM if A_.team.lower() in TM[i].lower())
icon = Path('icon.svg').read_text()
crest = lambda i: 'data:image/png;base64,' + base64.b64encode(open(f'assets/crests/{i}.png', 'rb').read()).decode()
de = lambda v, d=1: f'{v:.{d}f}'.replace('.', ',')
src = (ROOT / 'scripts/spielvorschau.py').read_text()
exec(src[src.index('SHORT = ['):src.index('focus = [')])
exec(src[src.index("CSS = f'''"):src.index('def page(')])

norm = lambda s: re.sub(r'\s+', ' ', s).strip()
PL = {norm(p['name']): p for p in m['players']}
RO = {r['player']: r for r in m['roster'] if r['team'] == TEAM}
POSN = {'G': 'Torwart', 'LW': 'Linksaußen', 'RW': 'Rechtsaußen', 'LB': 'Rückraum links', 'RB': 'Rückraum rechts', 'CB': 'Rückraum Mitte', 'P': 'Kreisläufer'}
FY = dict(x.split('=', 1) for x in A_.fokusy)


def mins(s):
    t = s.get('timeOnPlayingField') or ''
    a = re.findall(r'(\d+)M', t); b = re.findall(r'([\d.]+)S', t)
    return (int(a[0]) if a else 0) + (float(b[0]) / 60 if b else 0)


ROUNDS = {nr: json.loads(Path(f'data/round-{nr}.json').read_text()) for nr in m.get('rounds', []) if Path(f'data/round-{nr}.json').exists()}
info = []; cards = ''
for arg in A_.spieler:
    name, foto = arg.split('=', 1)
    p = PL[norm(name)]; pid = p['id']; ro = RO.get(pid, {}); pos = ro.get('position', '')
    keeper = pos == 'G'
    apps = []
    for nr, rd in sorted(ROUNDS.items()):
        r = next((x for x in rd.get('keeper' if keeper else 'field', []) if x['player'] == pid), None)
        if not r or not (r['stats'].get('games') or 0):
            continue
        mt = next((x for x in m['matches'] if x['spieltag'] == nr and TEAM in (x['homeId'], x['awayId'])), None)
        if not mt:
            continue
        home = mt['homeId'] == TEAM
        apps.append(dict(nr=nr, opp=mt['awayId'] if home else mt['homeId'], home=home, min=mins(r['stats']), s=r['stats']))
    played = [a for a in apps if a['min'] > 0]; tot = sum(a['min'] for a in apps)
    sm = lambda k: sum(a['s'].get(k) or 0 for a in apps)
    if keeper:
        faced = sm('goalKeeperShotsSaved') + sm('goalKeeperGoalsAgainst')
        act = f"{sm('goalKeeperShotsSaved')} Paraden / {faced} Würfe aufs Tor" if faced else 'kein Wurf aufs Tor'
    else:
        act = f"{sm('goalsScored')} Tore / {sm('shots')} Würfe" + (f" · {sm('assists')} Assists" if sm('assists') else '')
    b = datetime.fromisoformat(p['dob']) if p.get('dob') else None
    age = (datetime.now().year - b.year - ((datetime.now().month, datetime.now().day) < (b.month, b.day))) if b else None
    fp = Path(foto).resolve()
    im = Image.open(fp); cut = im.mode in ('RGBA', 'LA') and im.getpixel((2, 2))[-1] == 0
    ph = f'data:{mimetypes.guess_type(str(fp))[0] or "image/png"};base64,' + base64.b64encode(fp.read_bytes()).decode()
    chips = ''.join(f'''<span class="op{' on' if a['min'] > 0 else ''}"><img src="{crest(a['opp'])}"><small>{a['nr']}.</small></span>''' for a in apps)
    mtxt = ((de(tot, 1) if tot < 10 else de(tot, 0)) + ' Min.') if tot > 0 else '–'
    cards += f'''<div class="pc"><div class="pf{' cut' if cut else ''}"><div class="bib"><small>#</small>{ro.get('bib', '')}</div><img src="{ph}" style="object-position:50% {FY.get(name, '15')}%"><div class="pfade"></div><div class="pn">{name.split(' ', 1)[0]}<br><span>{name.split(' ', 1)[-1]}</span></div></div>
<div class="pi">{POSN.get(pos, pos)}{f' · {age} Jahre' if age else ''}</div>
<div class="nums"><div><b>{len(apps)}</b><small>im Kader</small></div><div><b>{len(played)}</b><small>mit Spielzeit</small></div><div><b>{mtxt}</b><small>Einsatzzeit</small></div></div>
<div class="act">{act}</div><div class="ops">{chips}</div></div>'''
    info.append(dict(name=name, nummer=ro.get('bib'), position=POSN.get(pos, pos), imKader=len(apps), mitSpielzeit=len(played), minuten=round(tot, 1), bilanz=act,
                     spieltage=[(a['nr'], short(TM[a['opp']]), round(a['min'], 1)) for a in apps]))

css = f'''.grid{{position:absolute;left:52px;right:52px;top:352px;display:grid;grid-template-columns:1fr 1fr;gap:22px}}
.pc{{background:#141414;border:1px solid #262626;border-radius:24px;overflow:hidden;height:418px;position:relative}}
.pf{{position:relative;height:216px;overflow:hidden}}.pf>img{{position:relative;z-index:1;width:100%;height:100%;object-fit:cover}}.pf.cut{{background:radial-gradient(ellipse 70% 90% at 50% 30%,rgba(34,197,94,.55),rgba(21,80,45,.55) 45%,#141414 85%);background-position:40% 0}}.pf.cut>img{{position:absolute;right:-34px;top:4px;height:235%;width:auto;filter:drop-shadow(0 8px 18px rgba(0,0,0,.55))}}.pf.cut .bib{{z-index:0;right:auto;left:22px;top:10px;font-size:96px;color:rgba(255,255,255,.07);-webkit-text-stroke:2.5px rgba(34,197,94,.9);text-shadow:none}}
.pfade{{position:absolute;inset:0;z-index:2;background:linear-gradient(180deg,rgba(20,20,20,0) 35%,rgba(20,20,20,.95))}}
.bib{{position:absolute;z-index:3;right:18px;top:12px;font-size:78px;font-weight:900;letter-spacing:-3px;color:rgba(10,10,10,.35);-webkit-text-stroke:2.5px {G};text-shadow:0 4px 18px rgba(0,0,0,.6)}}.bib small{{font-size:42px;letter-spacing:0}}
.pn{{position:absolute;z-index:4;left:22px;bottom:10px;font-size:40px;font-weight:900;line-height:.95;text-transform:uppercase;letter-spacing:-1px}}.pn span{{color:{G}}}
.pi{{padding:8px 22px 0;font-size:19px;color:#bdbdbd}}
.nums{{display:grid;grid-template-columns:1fr 1fr 1.3fr;gap:8px;padding:10px 18px 0}}.nums div{{background:#1d1d1d;border-radius:12px;text-align:center;padding:7px 4px}}
.nums b{{display:block;font-size:27px;font-weight:900}}.nums small{{font-size:13px;color:#9a9a9a;letter-spacing:1px;text-transform:uppercase}}
.act{{padding:9px 22px 0;font-size:18px;color:#d6d6d6}}
.ops{{position:absolute;left:18px;right:18px;bottom:10px;display:flex;flex-wrap:wrap;gap:6px}}
.op{{display:flex;flex-direction:column;align-items:center;opacity:.45}}.op img{{width:30px;height:30px;background:#fff;border-radius:7px;padding:2px;object-fit:contain;border:2px solid transparent}}
.op small{{font-size:11px;color:#9a9a9a}}.op.on{{opacity:1}}.op.on img{{border-color:{G}}}'''
html = f'''<html><head><style>{CSS}{css}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{A_.titel} · {short(TM[TEAM])}</div><h1>Weitere Einsätze<div class="sub">Kurzeinsätze und Kaderplätze der Hinrunde</div></h1>
<div class="grid">{cards}</div>
<div class="note" style="top:1228px;font-size:16px">Im Kader = auf dem Spielberichtsbogen · Wappen = Gegner und Spieltag, grün umrandet = mit Spielzeit, blass = nur im Kader</div>
<div class="foot"><span>Daten: Sportradar, HBL · Stand {A_.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''
f = OUT / f'7scouting_weitere_einsaetze_{short(TM[TEAM]).lower()}.png'
with sync_playwright() as pw:
    b_ = pw.chromium.launch(); pg = b_.new_page(viewport={'width': 1080, 'height': 1350})
    pg.set_content(html); pg.wait_for_timeout(300); pg.screenshot(path=str(f)); b_.close()
print(json.dumps({'spieler': info, 'datei': str(f)}, ensure_ascii=False, indent=1))
