"""Instagram-Grafiken automatisch nach einem abgeschlossenen Spieltag (Ergebnisse und HPI-Mannschaft des Spieltags).

Aufruf: python scripts/social_auto.py --out <ordner> [--round N] [--force]
Ohne --round: der neueste Spieltag, dessen Spiele alle beendet sind und für den es noch keine Grafiken gibt.
Schreibt <ordner>/social/spieltag-NN/ mit PNG-Dateien und post_*.txt. Nur öffentliche Statistikdaten, keine Quoten.
"""
import argparse, base64, json, re
from pathlib import Path
from playwright.sync_api import sync_playwright
R = Path(__file__).resolve().parent.parent; D = R / 'site' / 'data'
ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); ap.add_argument('--round', type=int); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
m = json.loads((D / 'main.json').read_text(encoding='utf-8'))
TM = {t['id']: t['name'] for t in m['teams']}
rounds = {}
for x in m['matches']: rounds.setdefault(x['spieltag'], []).append(x)
done = [r for r, L in rounds.items() if L and all(x['status'] == 'CONFIRMED' for x in L)]
base = Path(a.out) / 'social'
rd = a.round or next((r for r in sorted(done, reverse=True) if a.force or not (base / f'spieltag-{r:02d}' / 'post_ergebnisse.txt').exists()), None)
if rd is None or (not a.round and max(done) != rd):
    print('social: kein neuer abgeschlossener Spieltag'); raise SystemExit(0)
if not (D / f'round-{rd}.json').exists(): print(f'social: round-{rd}.json fehlt'); raise SystemExit(0)
out = base / f'spieltag-{rd:02d}'; out.mkdir(parents=True, exist_ok=True)
G = '#22c55e'
icon = (R / 'site' / 'icon.svg').read_text(encoding='utf-8')
b64 = lambda p, mime: f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode() if p.exists() else ''
crest = lambda i: b64(R / 'site' / 'assets' / 'crests' / f'{i}.png', 'image/png')
SHORT = [('Hannover', 'Hannover'), ('Wetzlar', 'Wetzlar'), ('Kiel', 'Kiel'), ('Füchse', 'Füchse'), ('Fuchse', 'Füchse'), ('Löwen', 'Löwen'), ('Lowen', 'Löwen'), ('Flensburg', 'Flensburg'),
         ('Magdeburg', 'Magdeburg'), ('Melsungen', 'Melsungen'), ('Gummersbach', 'Gummersbach'), ('Lemgo', 'Lemgo'), ('Erlangen', 'Erlangen'), ('Bergischer', 'Bergischer HC'),
         ('Stuttgart', 'Stuttgart'), ('Eisenach', 'Eisenach'), ('Leipzig', 'Leipzig'), ('Balingen', 'Balingen'), ('Bietigheim', 'Bietigheim'), ('Minden', 'Minden'), ('Hamburg', 'Hamburg'), ('Potsdam', 'Potsdam'), ('Göppingen', 'Göppingen')]
short = lambda n: next((s for k, s in SHORT if k in n), n)
de = lambda v, d=1: f'{v:.{d}f}'.replace('.', ',')
WD = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
import datetime as dt
games = sorted(rounds[rd], key=lambda x: x['anwurf_utc'])
d0 = dt.date.fromisoformat(games[0]['anwurf_utc'][:10]); d1 = dt.date.fromisoformat(games[-1]['anwurf_utc'][:10])
span = f'{WD[d0.weekday()]} {d0:%d.%m.}' + (f' bis {WD[d1.weekday()]} {d1:%d.%m.%Y}' if d1 != d0 else f'{d0:%Y}'[0:0] + f'{d0:%Y}')
stand = dt.date.today().strftime('%d.%m.%Y')
CSS = f'''*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;background:#0a0a0a;color:#fff;font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;position:relative;overflow:hidden}}
.top{{position:absolute;top:56px;left:64px;right:64px;display:flex;align-items:center;justify-content:space-between}}.brand{{display:flex;align-items:center;gap:16px;font-size:38px;font-weight:800;letter-spacing:-1px}}.brand svg{{width:64px;height:64px}}.brand em{{font-style:normal;color:{G}}}
.tag{{font-size:22px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}}.kick{{position:absolute;top:170px;left:64px;color:{G};font-size:28px;font-weight:700;letter-spacing:3px;text-transform:uppercase}}
h1{{position:absolute;top:212px;left:64px;right:64px;font-size:70px;line-height:1.02;font-weight:850;letter-spacing:-2.5px}}.sub{{font-size:28px;color:#bdbdbd;margin-top:12px;font-weight:500;letter-spacing:0}}
.foot{{position:absolute;bottom:44px;left:64px;right:64px;display:flex;justify-content:space-between;font-size:20px;color:#7a7a7a;border-top:1px solid #262626;padding-top:22px}}'''
page = lambda kick, title, sub, body, extra='': f'''<html><head><style>{CSS}{extra}</style></head><body><div class="top"><div class="brand">{icon}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick}</div><h1>{title}<div class="sub">{sub}</div></h1>{body}<div class="foot"><span>Daten: Sportradar, HBL · Stand {stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''
# 1) Ergebnisse
tl = json.loads((D / 'timeline-stats.json').read_text(encoding='utf-8')) if (D / 'timeline-stats.json').exists() else {}
idx = {(x['home'], x['away']): x['id'] for x in (json.loads((D / 'match-reports' / 'index.json').read_text(encoding='utf-8')) if (D / 'match-reports' / 'index.json').exists() else [])}
ts = (tl.get('teamScores') or {}).get('games', {})
n = len(games); rh = min(118, int(820 / max(1, n)) - 10)
rows = ''
for x in games:
    h, aw = x['homeId'], x['awayId']; hg, ag = x['heimtore'], x['auswaertstore']; hv = x.get('halves') or {}
    g = ts.get(idx.get((x['heimteam'], x['auswaertsteam'])), {})
    tsh, tsa = (g.get('home') or {}).get('score'), (g.get('away') or {}).get('score')
    w = lambda me, ot: '#fff' if me > ot else '#7a7a7a'
    t0 = dt.datetime.fromisoformat(x['anwurf_utc'][:19]) + dt.timedelta(hours=1)
    rows += f'''<div class="r" style="height:{rh}px"><div class="tm"><img src="{crest(h)}"><span style="color:{w(hg, ag)}">{short(x['heimteam'])}</span></div>
<div class="sc"><b><span style="color:{w(hg, ag)}">{hg}</span>:<span style="color:{w(ag, hg)}">{ag}</span></b><small>{WD[t0.weekday()]} {t0:%H:%M} · HZ {hv.get('home1', '–')}:{hv.get('away1', '–')}</small></div>
<div class="tm r2"><span style="color:{w(ag, hg)}">{short(x['auswaertsteam'])}</span><img src="{crest(aw)}"></div></div>'''
css = '''.r{display:grid;grid-template-columns:1fr 300px 1fr;align-items:center;background:#161616;border:1px solid #262626;border-radius:20px;padding:0 22px;margin-bottom:10px}
.tm{display:flex;align-items:center;gap:14px;font-size:27px;font-weight:800}.tm.r2{justify-content:flex-end;text-align:right}.tm img{width:56px;height:56px;background:#fff;border-radius:12px;padding:4px}
.sc{text-align:center}.sc b{display:block;font-size:50px;font-weight:900;letter-spacing:-2px;line-height:1}.sc small{display:block;font-size:15px;color:#9a9a9a;line-height:1.25}.sc small.ts{font-size:13px;color:#6f6f6f}'''
posts = {'ergebnisse': page(f'{rd}. Spieltag · Opel HBL', 'Alle Ergebnisse', f'{span} · {n} Spiele', f'<div style="position:absolute;top:340px;left:64px;right:64px">{rows}</div>', css)}
# 2) HPI-Mannschaft des Spieltags
rj = json.loads((D / f'round-{rd}.json').read_text(encoding='utf-8')); best = rj.get('best7') or {}
FS = {x['player']: x['stats'] for x in rj.get('field', [])}; KS = {x['player']: x['stats'] for x in rj.get('keeper', [])}
POS = {'leftWing': ('Linksaußen', 19, 18), 'rightWing': ('Rechtsaußen', 81, 18), 'pivot': ('Kreis', 50, 35), 'leftBack': ('Rückraum links', 21, 51), 'rightBack': ('Rückraum rechts', 79, 51), 'centreBack': ('Rückraum Mitte', 50, 68), 'goalkeeper': ('Tor', 50, 1)}
KEYMAP = {k.lower().replace('_', ''): k for k in POS}
cards = ''; team = []
for k, p in best.items():
    kk = KEYMAP.get(k.lower().replace('_', '')); 
    if not kk or not p: continue
    lab, x, y = POS[kk]; pid = p['dc_id']; hpi = p['index']['avg']; nm = f"{p['firstname']} {p['lastname']}".strip(); tn = p['team']['name']
    photo = b64(R / 'site' / 'assets' / 'players' / f'{pid}.webp', 'image/webp')
    s = KS.get(pid, {}) if kk == 'goalkeeper' else FS.get(pid, {})
    line = f"{s.get('goalKeeperShotsSaved', 0)} Paraden" if kk == 'goalkeeper' else f"{s.get('goalsScored', 0)} Tore · {s.get('assists', 0)} Assists"
    team.append((lab, nm, short(tn), hpi, line))
    cards += f'''<div style="position:absolute;left:{x}%;top:{y}%;transform:translate(-50%,0);width:260px;text-align:center"><div style="font-size:16px;letter-spacing:2px;text-transform:uppercase;color:#9adbb3;margin-bottom:2px">{lab}</div>
{f'<img src="{photo}" style="height:110px;width:110px;object-fit:cover;object-position:center top;display:block;margin:0 auto -6px">' if photo else '<div style="height:104px"></div>'}
<div style="background:#fff;color:#0a0a0a;border-radius:16px;padding:9px 10px 8px;position:relative"><div style="font-size:22px;font-weight:800;line-height:1.1">{nm}</div><div style="font-size:17px;color:#555;margin-top:4px">{short(tn)} · {line}</div></div>
<div style="margin-top:6px;font-size:19px;color:#ccc">HPI <b style="color:{G};font-size:30px">{de(hpi)}</b></div></div>'''
if team:
    pitch = f'''<div style="position:absolute;top:372px;left:64px;right:64px;bottom:110px;border-radius:28px;overflow:hidden;background:radial-gradient(ellipse at 50% 20%,#14532d 0%,#0f2a1a 55%,#0b0b0b 100%);border:1px solid #1f3d2a">
<svg viewBox="0 0 100 100" preserveAspectRatio="none" style="position:absolute;inset:0;width:100%;height:100%"><path d="M38 0V3H62V0" fill="none" stroke="#3f6b52" stroke-width=".4"/><path d="M8 0 Q12 34 50 34 T92 0" fill="none" stroke="#3f6b52" stroke-width=".35"/><path d="M0 8 Q8 52 50 52 T100 8" fill="none" stroke="#3f6b52" stroke-width=".35" stroke-dasharray="1.4 1.2"/></svg>{cards}</div>'''
    posts['hpi_mannschaft'] = page(f'{rd}. Spieltag · Opel HBL', 'HPI-Mannschaft', 'Die Besten jeder Position nach HPI', pitch)
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1350})
    for k, h in posts.items():
        pg.set_content(h); pg.wait_for_timeout(300); pg.screenshot(path=str(out / f'7scouting_st{rd:02d}_{k}.png'))
    b.close()
FOOT = 'Daten: Sportradar, HBL · Inoffizielle Fan-Analyse'
TAGS = '#HBL #Handball #OpelHBL #7Scouting'
res = '\n'.join(f"{short(x['heimteam'])} – {short(x['auswaertsteam'])} {x['heimtore']}:{x['auswaertstore']}" for x in games)
big = max(games, key=lambda x: abs(x['heimtore'] - x['auswaertstore']))
(out / 'post_ergebnisse.txt').write_text(f"📊 Alle Ergebnisse vom {rd}. Spieltag\n\n{res}\n\n🔥 Höchster Sieg: {short(big['heimteam'])} – {short(big['auswaertsteam'])} {big['heimtore']}:{big['auswaertstore']}\n\nWelches Spiel war für dich das Highlight? 👇\n\n{FOOT}\n{TAGS}\n", encoding='utf-8')
if team:
    top = max(team, key=lambda t: t[3])
    lines = '\n'.join(f"{lab}: {nm} ({tm}) · HPI {de(h)}" for lab, nm, tm, h, _ in team)
    (out / 'post_hpi_mannschaft.txt').write_text(f"⭐ HPI-Mannschaft des {rd}. Spieltags\n\nDie Besten jeder Position nach dem Leistungsindex der HBL:\n\n{lines}\n\n🏆 Höchster HPI: {top[1]} mit {de(top[3])}\n\nWer fehlt dir in der Auswahl? 👇\n\n{FOOT}\n{TAGS}\n", encoding='utf-8')
print(f'social: Spieltag {rd}, {len(posts)} Grafik(en) in {out}')
