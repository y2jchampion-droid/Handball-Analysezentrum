"""Spielanalyse eines Teams als Grafikserie im 7Scouting-Design.

    python3 scripts/spielanalyse.py                       # letztes Spiel von Hannover-Burgdorf
    python3 scripts/spielanalyse.py --team Kiel           # letztes Spiel eines anderen Teams
    python3 scripts/spielanalyse.py --spiel sr:sport_event:72473294 --out /tmp/analyse

Erzeugt im Ausgabeordner 1080×1350-PNGs und post.txt:
  01 Überblick · 02 Phasenprofil · 03 Spielverlauf und Läufe · 04 Auszeiten · 05 Über-/Unterzahl
  06 Wurfbild und Torhüter · 07 Spieler · 08–10 Spieltags-Radare der drei HPI-stärksten Spieler
Daten: site/data (Sportradar-Spielberichte, HBL, HPI). Prüft Tore gegen den Endstand und meldet Datenlücken.
"""
import argparse
import base64
import functools
import http.server
import json
import statistics as st
import sys
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'site'
DATA = SITE / 'data'
sys.path.insert(0, str(ROOT / 'scripts'))
import xg as XG  # noqa: E402
G = '#22c55e'
PHASES = ['0–10', '10–20', '20–30', '30–40', '40–50', '50–60']
SHOT = ('score_change', 'shot_saved', 'shot_off_target', 'shot_blocked', 'seven_m_missed')
FAULT = ('technical_ball_fault', 'technical_rule_fault')
WEEKDAY = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']


# ---------------------------------------------------------------- Hilfen
def de(v, d=1):
    return f'{v:.{d}f}'.replace('.', ',')


def pct(a, b):
    return 100 * a / b if b else None


def clock(e):
    c = e.get('match_clock')
    if not c:
        return None
    m, s = c.split(':')
    return int(m) + int(s) / 60


def phase(t):
    return min(5, int(t // 10))


def short(name):
    """'Pedersen, August Baskar' -> 'Pedersen'."""
    return (name or '').split(',')[0].strip()


def initial(name):
    """'Pedersen, August Baskar' -> 'A. Pedersen'."""
    if ',' in (name or ''):
        last, first = [x.strip() for x in name.split(',', 1)]
        return f'{first[:1]}. {last}'
    return name or ''


def full(name):
    if ',' in (name or ''):
        last, first = [x.strip() for x in name.split(',', 1)]
        return f'{first} {last}'
    return name or ''


def load(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


def b64(path, mime='image/png'):
    return f'data:{mime};base64,' + base64.b64encode(Path(path).read_bytes()).decode()


def shot_kind(e):
    if e['type'] == 'seven_m_missed' or e.get('method') == 'penalty':
        return '7m'
    return {'pivot': 'kreis', 'breakthrough': 'durchbruch', 'fast_break': 'gegenstoss', 'direct_free_throw': 'freiwurf'}.get(e.get('shot_type'), 'position')


KIND_LABEL = {'position': 'Rückraum / Außen', 'durchbruch': 'Durchbruch', 'kreis': 'Abschluss vom Kreis', 'gegenstoss': 'Gegenstoß', '7m': 'Siebenmeter', 'freiwurf': 'Freiwurf'}


def _names():
    try:
        main = load('main.json')
        tl = load('timeline-stats.json')
    except FileNotFoundError:
        return {}
    hbl = {t['id']: t['name'] for t in main['teams']}
    return {sr: hbl.get(h) for h, sr in (tl.get('teamMap') or {}).items()}


NAMES = _names()


# ---------------------------------------------------------------- Daten eines Spiels
class Game:
    def __init__(self, report, team_name):
        self.r = report
        ev = report['sport_event']
        self.id = ev['id']
        self.start = ev['start_time']
        self.round = ((ev.get('sport_event_context') or {}).get('round') or {}).get('number')
        comps = {c['qualifier']: c for c in ev['competitors']}
        self.side = next(q for q, c in comps.items() if team_name.lower() in c['name'].lower())
        self.opp = 'away' if self.side == 'home' else 'home'
        self.comp = comps
        self.status = report['sport_event_status']
        self.events = [e for e in report.get('timeline', []) if clock(e) is not None]
        for e in self.events:
            e['_t'] = clock(e)
        self.events.sort(key=lambda e: (e['_t'], e['time']))
        self.stats = {c['qualifier']: c for c in report['statistics']['totals']['competitors']}
        self.names = NAMES

    def name(self, q):
        return self.names.get(self.comp[q]['id']) or self.comp[q]['name']

    def abbr(self, q):
        return self.comp[q].get('abbreviation') or self.name(q)[:3].upper()

    def final(self, q):
        return self.status.get(f'{q}_score')

    def goals(self, q):
        return [e for e in self.events if e['type'] == 'score_change' and e.get('competitor') == q]

    def shots(self, q):
        return [e for e in self.events if e['type'] in SHOT and e.get('competitor') == q]

    def saves_against(self, q):
        """Paraden des Torhüters von q (Würfe des Gegners, die gehalten wurden)."""
        o = 'away' if q == 'home' else 'home'
        return [e for e in self.events if e.get('competitor') == o and (
            e['type'] == 'shot_saved' or (e['type'] == 'seven_m_missed' and any(p.get('type') == 'saved' for p in e.get('players', []))))]

    def faults(self, q):
        return [e for e in self.events if e['type'] in FAULT and e.get('competitor') == q]

    def timeouts(self, q):
        return [e for e in self.events if e['type'] == 'timeout' and e.get('competitor') == q]

    def gaps(self):
        return {q: self.final(q) - len(self.goals(q)) for q in ('home', 'away')}

    def phase_profile(self, q):
        o = 'away' if q == 'home' else 'home'
        gf, ga, sh, sv, fl = [0] * 6, [0] * 6, [0] * 6, [0] * 6, [0] * 6
        for e in self.goals(q):
            gf[phase(e['_t'])] += 1
        for e in self.goals(o):
            ga[phase(e['_t'])] += 1
        for e in self.shots(q):
            sh[phase(e['_t'])] += 1
        for e in self.saves_against(q):
            sv[phase(e['_t'])] += 1
        for e in self.faults(q):
            fl[phase(e['_t'])] += 1
        return {'gf': gf, 'ga': ga, 'shots': sh, 'saves': sv, 'faults': fl}


# ---------------------------------------------------------------- Auswertungen
def season_baseline(games, q_of):
    """Mittelwerte je Phase über frühere Spiele: Tordifferenz/Spiel, Wurfquote, Paradenquote, Fehler/Spiel."""
    acc = {k: [0] * 6 for k in ('gf', 'ga', 'shots', 'saves', 'faults')}
    for g in games:
        p = g.phase_profile(q_of(g))
        for k in acc:
            acc[k] = [a + b for a, b in zip(acc[k], p[k])]
    n = len(games) or 1
    return {'n': len(games), 'diff': [(a - b) / n for a, b in zip(acc['gf'], acc['ga'])],
            'shoot': [pct(a, b) for a, b in zip(acc['gf'], acc['shots'])],
            'save': [pct(a, a + b) for a, b in zip(acc['saves'], acc['ga'])],
            'faults': [a / n for a in acc['faults']]}


def runs(game, min_len=3):
    """Serien aufeinanderfolgender Tore eines Teams."""
    out, cur = [], []
    for e in [e for e in game.events if e['type'] == 'score_change']:
        if cur and cur[-1].get('competitor') != e.get('competitor'):
            if len(cur) >= min_len:
                out.append(cur)
            cur = []
        cur.append(e)
    if len(cur) >= min_len:
        out.append(cur)
    res = []
    for run in out:
        q = run[0]['competitor']
        o = 'away' if q == 'home' else 'home'
        prev = [e for e in game.events if e['type'] == 'score_change' and e['_t'] < run[0]['_t']]
        start = prev[-1]['_t'] if prev else 0.0
        win = [e for e in game.events if start <= e['_t'] <= run[-1]['_t']]
        ctx = Counter()
        for e in win:
            c = e.get('competitor')
            if e['type'] in FAULT and c == o:
                ctx['Fehler ' + game.abbr(o)] += 1
            elif (e['type'] == 'shot_saved' or e['type'] == 'seven_m_missed') and c == o:
                ctx['Paraden/Fehlwürfe ' + game.abbr(o)] += 1
            elif e['type'] in ('shot_off_target', 'shot_blocked') and c == o:
                ctx['Paraden/Fehlwürfe ' + game.abbr(o)] += 1
            elif e['type'] == 'suspension' and c == o:
                ctx['Zeitstrafe ' + game.abbr(o)] += 1
            elif e['type'] == 'timeout':
                ctx['Auszeit ' + game.abbr(c)] += 1
            elif e['type'] == 'steal' and c == q:
                ctx['Ballgewinn ' + game.abbr(q)] += 1
        res.append({'team': q, 'len': len(run), 'from': start, 'to': run[-1]['_t'],
                    'score_from': (prev[-1]['home_score'], prev[-1]['away_score']) if prev else (0, 0),
                    'score_to': (run[-1]['home_score'], run[-1]['away_score']), 'context': ctx,
                    'scorers': Counter(short((e.get('scorer') or {}).get('name')) for e in run)})
    return sorted(res, key=lambda r: (-r['len'], r['from']))


def window(game, q, a, b):
    o = 'away' if q == 'home' else 'home'
    gf = sum(1 for e in game.goals(q) if a <= e['_t'] < b)
    ga = sum(1 for e in game.goals(o) if a <= e['_t'] < b)
    return gf, ga


def score_at(game, t):
    prev = [e for e in game.events if e['type'] == 'score_change' and e['_t'] <= t]
    return (prev[-1]['home_score'], prev[-1]['away_score']) if prev else (0, 0)


def manpower(game):
    """Intervalle mit Zeitstrafen je Team: Liste (start, ende)."""
    iv = {'home': [], 'away': []}
    for e in game.events:
        if e['type'] in ('suspension', 'red_card') and e.get('competitor') in iv:
            mins = e.get('suspension_minutes') or 2
            iv[e['competitor']].append((e['_t'], min(60.0, e['_t'] + mins)))
    return iv


def state_at(iv, t):
    return {q: sum(1 for a, b in iv[q] if a <= t < b) for q in iv}


def power_play(game, q):
    o = 'away' if q == 'home' else 'home'
    iv = manpower(game)
    res = {'ueber': [0, 0, 0.0], 'unter': [0, 0, 0.0], 'gleich': [0, 0, 0.0]}
    for e in game.events:
        if e['type'] != 'score_change':
            continue
        s = state_at(iv, e['_t'] - 1e-6)
        key = 'ueber' if s[o] > s[q] else 'unter' if s[q] > s[o] else 'gleich'
        res[key][0 if e.get('competitor') == q else 1] += 1
    step = 1 / 60
    t = 0.0
    while t < 60:
        s = state_at(iv, t)
        key = 'ueber' if s[o] > s[q] else 'unter' if s[q] > s[o] else 'gleich'
        res[key][2] += step
        t += step
    return res


# ---------------------------------------------------------------- Darstellung
ICON = (SITE / 'icon.svg').read_text(encoding='utf-8')
CSS = f'''*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;background:#0a0a0a;color:#fff;font-family:Inter,-apple-system,"Segoe UI",Roboto,sans-serif;position:relative;overflow:hidden}}
.top{{position:absolute;top:56px;left:64px;right:64px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:16px;font-size:38px;font-weight:800;letter-spacing:-1px}}.brand svg{{width:64px;height:64px}}.brand em{{font-style:normal;color:{G}}}
.tag{{font-size:22px;color:#9a9a9a;letter-spacing:2px;text-transform:uppercase}}
.kick{{position:absolute;top:170px;left:64px;color:{G};font-size:26px;font-weight:700;letter-spacing:3px;text-transform:uppercase}}
h1{{position:absolute;top:210px;left:64px;right:300px;font-size:54px;line-height:1.04;font-weight:850;letter-spacing:-2px}}
.sub{{font-size:27px;color:#bdbdbd;margin-top:12px;font-weight:500;letter-spacing:0}}
.foot{{position:absolute;bottom:44px;left:64px;right:64px;display:flex;justify-content:space-between;font-size:20px;color:#7a7a7a;border-top:1px solid #262626;padding-top:22px}}
.crests{{position:absolute;top:196px;right:64px;display:flex;gap:12px}}.crests div{{width:96px;height:96px;background:#fff;border-radius:22px;display:flex;align-items:center;justify-content:center}}.crests img{{width:76px;height:76px;object-fit:contain}}
.note{{position:absolute;left:64px;right:64px;font-size:21px;color:#a3a3a3;line-height:1.5}}
.sec{{font-size:20px;letter-spacing:2px;text-transform:uppercase;color:#9a9a9a;margin-bottom:12px}}
table.t{{width:100%;border-collapse:separate;border-spacing:0 8px;font-size:25px}}
table.t th{{white-space:nowrap;font-size:17px;color:#8a8a8a;letter-spacing:1.5px;text-transform:uppercase;font-weight:600;text-align:right;padding:0 16px}}table.t th:first-child{{text-align:left}}
table.t td{{background:#161616;padding:11px 14px;text-align:right;font-variant-numeric:tabular-nums}}table.t td:first-child{{text-align:left;font-weight:700;border-radius:14px 0 0 14px}}table.t td:last-child{{border-radius:0 14px 14px 0}}
.pos{{color:{G};font-weight:800}}.neg{{color:#f87171;font-weight:800}}
.hm{{display:grid;grid-template-columns:180px repeat(6,1fr);gap:8px;align-items:center}}
.hm .h{{font-size:18px;color:#8a8a8a;text-align:center}}.hm .h.l{{text-align:left}}
.hm .n{{font-size:23px;font-weight:800;line-height:1.15}}.hm .n small{{display:block;font-size:15px;color:#8a8a8a;font-weight:500;margin-top:3px}}
.hm .c{{height:104px;border-radius:14px;display:flex;flex-direction:column;align-items:center;justify-content:center;font-variant-numeric:tabular-nums}}
.hm .c b{{font-size:32px;font-weight:900;line-height:1}}.hm .c span{{font-size:15px;margin-top:8px;opacity:.8}}
.lg{{display:inline-block;width:16px;height:16px;border-radius:4px;vertical-align:-2px;margin:0 6px 0 0}}'''


def cell_color(s):
    """Neutral hell, deutlich besser dunkelgrün, deutlich schlechter dunkelrot."""
    s = max(-1.0, min(1.0, s))
    a = min(1.0, abs(s) * 1.35) ** 0.6
    n, e = (236, 236, 232), ((6, 120, 50) if s > 0 else (170, 18, 38))
    rgb = tuple(round(x + (y - x) * a) for x, y in zip(n, e))
    return 'rgb(%d,%d,%d)' % rgb, ('#fff' if a > 0.62 else '#0a0a0a')


class Deck:
    def __init__(self, game, stand):
        self.g = game
        self.stand = stand
        self.pages = {}
        tl = load('timeline-stats.json')
        self.team_map = {sr: hbl for hbl, sr in (tl.get('teamMap') or {}).items()}

    def crest(self, q):
        hbl = self.team_map.get(self.g.comp[q]['id'])
        p = SITE / 'assets' / 'crests' / f'{hbl}.png'
        return b64(p) if hbl and p.exists() else ''

    def crests(self):
        g = self.g
        return '<div class="crests">' + ''.join(f'<div><img src="{self.crest(q)}"></div>' for q in ('home', 'away')) + '</div>'

    def add(self, key, kick, title, sub, body, notes=''):
        self.pages[key] = f'''<html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="top"><div class="brand">{ICON}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="kick">{kick}</div><h1>{title}<div class="sub">{sub}</div></h1>{self.crests()}{body}{notes}
<div class="foot"><span>Daten: Sportradar, HBL, HPI · Stand {self.stand}</span><span>Inoffizielle Fan-Analyse</span></div></body></html>'''

    def render(self, out, extra=None):
        from playwright.sync_api import sync_playwright
        out.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            pg = b.new_page(viewport={'width': 1080, 'height': 1350})
            for k, h in self.pages.items():
                pg.set_content(h)
                pg.wait_for_timeout(250)
                pg.screenshot(path=str(out / f'{k}.png'))
            b.close()


# ---------------------------------------------------------------- Radar-Screenshots von der Seite
def radar_images(player_ids, rnd, out):
    """Spieltags-Radar je Spieler über die lokale Seite rendern; gibt {id: Pfad} zurück."""
    from playwright.sync_api import sync_playwright
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(SITE))
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    res = {}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            pg = b.new_page(viewport={'width': 1100, 'height': 1600}, device_scale_factor=2)
            for pid in player_ids:
                try:
                    pg.goto(f'http://127.0.0.1:{port}/#player/{pid}')
                    pg.wait_for_selector('select[data-radar-period]', timeout=20000)
                    sel = pg.locator('select[data-radar-period]').first
                    values = sel.evaluate('s=>[...s.options].map(o=>o.value)')
                    if str(rnd) not in values:
                        continue
                    sel.select_option(str(rnd))
                    pg.wait_for_timeout(1500)
                    el = pg.locator('.radar-graphic').first
                    path = out / f'_radar_{pid[:8]}.png'
                    el.screenshot(path=str(path))
                    res[pid] = path
                except Exception as exc:  # Radar ist optional
                    print('Radar nicht erzeugt:', pid, exc, file=sys.stderr)
            b.close()
    finally:
        srv.shutdown()
    return res


# ---------------------------------------------------------------- Folien
def build(team, spiel, out):
    reports = []
    for p in sorted((DATA / 'match-reports').glob('*.json')):
        if p.stem == 'index':
            continue
        r = json.loads(p.read_text(encoding='utf-8'))
        if r.get('sport_event_status', {}).get('status') in ('closed', 'ended') and any(
                team.lower() in c['name'].lower() for c in r['sport_event']['competitors']):
            reports.append(r)
    if not reports:
        sys.exit(f'Kein beendetes Spiel für "{team}" gefunden.')
    reports.sort(key=lambda r: r['sport_event']['start_time'])
    rep = next((r for r in reports if r['sport_event']['id'] == spiel), None) if spiel else reports[-1]
    if rep is None:
        sys.exit(f'Spiel {spiel} nicht gefunden.')
    g = Game(rep, team)
    others = [Game(r, team) for r in reports if r['sport_event']['id'] != g.id]
    base = season_baseline(others, lambda x: x.side)
    q, o = g.side, g.opp
    A, B = g.abbr(q), g.abbr(o)
    main = load('main.json')
    tl = load('timeline-stats.json')
    start = datetime.fromisoformat(g.start.replace('Z', '+00:00')) + timedelta(hours=1)
    when = f'{WEEKDAY[start.weekday()]}, {start:%d.%m.%Y} · {g.round}. Spieltag'
    title = f'{g.name("home")} – {g.name("away")}'
    res = f'{g.final("home")}:{g.final("away")}'
    ps = g.status.get('period_scores') or []
    ht = f'{ps[0]["home_score"]}:{ps[0]["away_score"]}' if ps else '–'
    deck = Deck(g, datetime.now().strftime('%d.%m.%Y'))
    # ---------- 00 Titelbild (plakativ, Heim oben weiß, Gast unten grün, Ergebnis zwischen den Wappen)
    KW = ['Hannover', 'Wetzlar', 'Kiel', 'Füchse', 'Löwen', 'Flensburg', 'Magdeburg', 'Melsungen', 'Gummersbach', 'Lemgo', 'Erlangen', 'Stuttgart',
          'Göppingen', 'Eisenach', 'Hamburg', 'Bietigheim', 'Balingen', 'Minden', 'Leipzig', 'Potsdam']
    tshort = lambda n: next((k for k in KW if k.lower() in n.lower().replace('fuchse', 'füchse').replace('goppingen', 'göppingen')), 'BHC' if 'Bergischer' in n else n.split()[-1])
    venue = (rep['sport_event'].get('venue') or {}).get('name', '')
    tcss = (f'body{{background:#0a0a0a}}.glow{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 45% at 50% 46%,rgba(34,197,94,.30),rgba(34,197,94,0) 70%)}}'
            f'.stripe{{position:absolute;left:-200px;right:-200px;top:540px;height:300px;background:linear-gradient(90deg,rgba(34,197,94,0),rgba(34,197,94,.10) 30%,rgba(34,197,94,.10) 70%,rgba(34,197,94,0));transform:rotate(-8deg)}}'
            f'.big{{position:absolute;left:30px;right:30px;text-align:center;font-weight:900;letter-spacing:-6px;line-height:.86;text-transform:uppercase;white-space:nowrap}}'
            f'.cr{{position:absolute;top:470px;left:0;right:0;display:flex;justify-content:center;align-items:center;gap:46px}}'
            f'.c{{width:300px;height:300px;background:#fff;border-radius:60px;display:flex;align-items:center;justify-content:center;box-shadow:0 30px 80px rgba(0,0,0,.6)}}.c img{{width:236px;height:236px;object-fit:contain}}'
            f'.sc{{height:120px;padding:0 34px;border-radius:60px;background:{G};color:#0a0a0a;font-size:70px;font-weight:900;display:flex;align-items:center;justify-content:center;letter-spacing:-2px}}'
            f'.k2{{position:absolute;top:170px;left:0;right:0;text-align:center;font-size:30px;font-weight:800;letter-spacing:8px;color:{G};text-transform:uppercase}}'
            f'.info{{position:absolute;top:1118px;left:0;right:0;text-align:center;font-size:36px;font-weight:700;color:#e8e8e8;letter-spacing:1px}}.info span{{color:{G}}}')
    deck.pages['00_titel'] = f'''<html><head><meta charset="utf-8"><style>{CSS}{tcss}</style></head><body><div class="glow"></div><div class="stripe"></div>
<div class="top"><div class="brand">{ICON}<span><em>7</em>Scouting</span></div><div class="tag">Opel HBL · 2026/27</div></div>
<div class="k2">Spielanalyse · {g.round}. Spieltag</div><div class="big" style="top:250px;font-size:176px">{tshort(g.name("home"))}</div>
<div class="cr"><div class="c"><img src="{deck.crest("home")}"></div><div class="sc">{res}</div><div class="c"><img src="{deck.crest("away")}"></div></div>
<div class="big" style="top:920px;font-size:176px;color:{G}">{tshort(g.name("away"))}</div>
<div class="info">{WEEKDAY[start.weekday()]}, {start:%d.%m.} <span>·</span> Halbzeit {ht}{(" <span>·</span> " + venue) if venue else ""}</div>
<div class="foot"><span>Daten: Sportradar, HBL, HPI · Stand {deck.stand}</span><span>Inoffizielle Fan-Analyse</span></div>
<script>document.querySelectorAll('.big').forEach(e=>{{let f=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth&&f>60){{f-=4;e.style.fontSize=f+'px'}}}});const i=document.querySelector('.info');let f2=36;while(i.scrollWidth>i.clientWidth&&f2>22){{f2-=2;i.style.fontSize=f2+'px'}}</script></body></html>'''
    gaps = g.gaps()
    gap_note = ''
    if any(gaps.values()):
        parts = [f'{g.abbr(x)}: {n} Tor{"e" if n > 1 else ""}' for x, n in gaps.items() if n]
        gap_note = ' · Datenlücke: ' + ', '.join(parts) + ' ohne Ereignis in den Spielberichten (nicht in den Phasen enthalten)'

    # Team Score
    ts = ((tl.get('teamScores') or {}).get('games') or {}).get(g.id) or {}
    # xG aus der HBL-Spieltagsstatistik (Quoten je Abschlussart, 2023/24–2026/27)
    XR = XG.league_rates(main, DATA, '2026/27')[0]
    inv = {v: k for k, v in (tl.get('teamMap') or {}).items()}
    hb = {x: inv.get(g.comp[x]['id']) for x in ('home', 'away')}
    rdp = DATA / f'round-{g.round}.json'
    rd = json.loads(rdp.read_text(encoding='utf-8')) if rdp.exists() else {}
    xg_team, xg_keep, xg_play = {}, {}, {}
    for row in rd.get('team', []):
        st_ = row.get('stats', row)
        for x in ('home', 'away'):
            if row.get('team') == hb[x] and (st_.get('games') or 0):
                xg_team[x] = sum(a * XR[k]['conv'] for k, (a, gg) in XG.attempts(st_).items())
    for row in rd.get('keeper', []):
        st_ = row.get('stats', row); fc = XG.faced(st_); tot = sum(f for f, _ in fc.values())
        if tot >= 1 and row.get('team') in hb.values():
            xa_ = sum(f * XR[k]['goalOnTarget'] for k, (f, _) in fc.items())
            xg_keep[row['player']] = (xa_ - (st_.get('goalKeeperGoalsAgainst') or 0), row['team'], xa_)
    for row in rd.get('field', []):
        st_ = row.get('stats', row)
        if (st_.get('shots') or 0) and row.get('team') in hb.values():
            xg_play[row['player']] = sum(a * XR[k]['conv'] for k, (a, gg) in XG.attempts(st_).items())
    prev_team = {x: sum(v[0] for v in xg_keep.values() if v[1] == hb[x]) for x in ('home', 'away') if any(v[1] == hb[x] for v in xg_keep.values())}
    xgot_team = {x: sum(v[2] for v in xg_keep.values() if v[1] == hb['away' if x == 'home' else 'home']) for x in ('home', 'away')}
    p = g.phase_profile(q)
    po = g.phase_profile(o)
    diff = [a - b for a, b in zip(p['gf'], p['ga'])]
    shoot = [pct(a, b) for a, b in zip(p['gf'], p['shots'])]
    save = [pct(a, a + b) for a, b in zip(p['saves'], p['ga'])]
    rn = runs(g)
    pp = power_play(g, q)

    # ---------- 01 Überblick
    best = max(range(6), key=lambda i: diff[i])
    worst = min(range(6), key=lambda i: diff[i])
    facts = [f'Beste Phase: {PHASES[best]}. Minute ({"+" if diff[best] > 0 else ""}{diff[best]})',
             f'Schwächste Phase: {PHASES[worst]}. Minute ({"+" if diff[worst] > 0 else ""}{diff[worst]})']
    if rn:
        r0 = rn[0]
        facts.append(f'Längste Serie: {r0["len"]}:0 für {g.abbr(r0["team"])} ({de(r0["from"], 0)}.–{de(r0["to"], 0)}. Min.)')
    bal = pp['ueber'][0] - pp['ueber'][1] + pp['unter'][0] - pp['unter'][1]
    facts.append(f'Über-/Unterzahl gesamt: {"+" if bal > 0 else ""}{bal} Tor{"" if abs(bal) == 1 else "e"}')
    sq, so = g.stats[q]['statistics'], g.stats[o]['statistics']

    def kpi(label, a, b, fmt=str):
        return f'<tr><td>{label}</td><td>{fmt(a)}</td><td>{fmt(b)}</td></tr>'
    shp = lambda s: pct(s['goals_scored'], s['shots'])
    svp = lambda s, other: pct(s['saves'], s['saves'] + other['goals_scored'])
    rows = (kpi('Team Score', ts.get(q, {}).get('score', '–'), ts.get(o, {}).get('score', '–'), lambda v: de(v) if isinstance(v, (int, float)) else v)
            + kpi('Wurfquote', shp(sq), shp(so), lambda v: de(v) + ' %')
            + kpi('Paradenquote', svp(sq, so), svp(so, sq), lambda v: de(v) + ' %')
            + kpi('Techn. Fehler (Ball + Regel)', len(g.faults(q)), len(g.faults(o)))
            + kpi('Ballgewinne', sq.get('steals', 0), so.get('steals', 0))
            + kpi('Zeitstrafen', sq.get('suspensions', 0), so.get('suspensions', 0))
            + (kpi('xG (alle Würfe)', xg_team[q], xg_team[o], lambda v: de(v)) if q in xg_team and o in xg_team else '')
            + (kpi('xGOT (Würfe aufs Tor)', xgot_team[q], xgot_team[o], lambda v: de(v)) if prev_team else '')
            + (kpi('xG verhindert (Torhüter)', prev_team.get(q), prev_team.get(o), lambda v: '–' if v is None else ('+' if v > 0.05 else '−' if v < -0.05 else '±') + de(abs(v))) if prev_team else ''))
    season_ts = ts.get(q, {}).get('season')
    body = f'''<div style="position:absolute;top:400px;left:64px;right:64px;display:flex;align-items:baseline;gap:28px">
<div style="font-size:150px;font-weight:900;letter-spacing:-6px;line-height:1">{res}</div><div style="font-size:28px;color:#bdbdbd">Halbzeit {ht}</div></div>
<div style="position:absolute;top:{590 if 'xG (' not in rows else 560}px;left:64px;right:64px"><table class="t"{' style="border-spacing:0 4px"' if 'xG (' in rows else ''}><tr><th></th><th>{A}</th><th>{B}</th></tr>{rows}</table></div>
<div class="note" style="top:{1040 if 'xG (' not in rows else 1122}px;font-size:{24 if 'xG (' not in rows else 20}px;line-height:1.45;color:#e5e5e5">{"<br>".join("• " + f for f in facts)}</div>'''
    sub = when + (f' · Team Score Saison {de(season_ts)}' if season_ts else '')
    deck.add('01_ueberblick', 'Spielanalyse · 1/7', title, sub, body)

    # ---------- 02 Phasenprofil
    to_marks = ''
    x0, x1 = 64 + 180 + 8, 64 + 952
    tiers = []   # rechte Kante je Etikettenzeile, damit sich Auszeit-Etiketten nicht überlappen
    LW = 150
    for e in sorted(g.timeouts(q) + g.timeouts(o), key=lambda e: e['_t']):
        mine = e['competitor'] == q
        x = x0 + (x1 - x0) * e['_t'] / 60
        col = '#f5f5f5' if mine else '#8a8a8a'
        lx = min(max(x, x0 + LW / 2), x1 - LW / 2)
        k = next((i for i, r in enumerate(tiers) if lx - LW / 2 >= r + 6), len(tiers))
        if k == len(tiers): tiers.append(0)
        tiers[k] = lx + LW / 2
        to_marks += (f'<div style="position:absolute;left:{x - 1:.0f}px;top:500px;height:460px;border-left:2px dashed {col};z-index:0"></div>'
                     f'<div style="position:absolute;left:{lx:.0f}px;top:{462 - 34 * k}px;transform:translateX(-50%);width:{LW}px;text-align:center;box-sizing:border-box;background:{col};color:#0a0a0a;font-size:15px;font-weight:800;padding:4px 6px;border-radius:7px;white-space:nowrap">Auszeit {g.abbr(e["competitor"])} {de(e["_t"], 0)}\'</div>')
    grid = '<div class="h l">Spielminute</div>' + ''.join(f'<div class="h">{x}</div>' for x in PHASES)
    def row(name, sub, vals, bases, scale, fmt, basefmt, invert=False):
        h = f'<div class="n">{name}<small>{sub}</small></div>'
        for v, bv in zip(vals, bases):
            if v is None:
                h += '<div class="c" style="background:#1a1a1a"><b>–</b></div>'
                continue
            s = ((v - bv) / scale) if bv is not None else 0
            if invert:
                s = -s
            bg, col = cell_color(s)
            h += f'<div class="c" style="background:{bg};color:{col}"><b>{fmt(v)}</b><span>{basefmt(bv)}</span></div>'
        return h
    sgn = lambda v: ('+' if v > 0 else '') + str(v)
    grid += row('Torverhältnis', 'Tore − Gegentore', diff, base['diff'], 3, sgn, lambda b: 'Saison Ø ' + ('+' if b > 0 else '') + de(b))
    grid += row('Wurfquote', 'in %', shoot, base['shoot'], 12, lambda v: de(v, 0), lambda b: 'Saison ' + de(b, 0) if b is not None else '')
    grid += row('Paradenquote', 'in %', save, base['save'], 14, lambda v: de(v, 0), lambda b: 'Saison ' + de(b, 0) if b is not None else '')
    grid += row('Techn. Fehler', 'Ball + Regel', p['faults'], base['faults'], 2, str, lambda b: 'Saison Ø ' + de(b), invert=True)
    body = to_marks + f'<div class="hm" style="position:absolute;z-index:1;top:500px;left:64px;width:952px">{grid}</div>'
    notes = (f'<div class="note" style="top:985px"><span class="lg" style="background:#ecece8"></span>wie im Saisonschnitt &nbsp;'
             f'<span class="lg" style="background:#067832"></span>deutlich besser &nbsp;<span class="lg" style="background:#aa1226"></span>deutlich schlechter. '
             f'Vergleich mit {base["n"]} anderen Saisonspielen von {A}. Weiß: Auszeiten {A}, grau: {B}.{gap_note}</div>')
    deck.add('02_phasenprofil', 'Spielanalyse · 2/7 · Phasenprofil', title, f'{res} · Wo das Spiel kippte', body, notes)

    # ---------- 03 Spielverlauf und Läufe
    W, H = 952, 330
    pts, cur = [(0, 0)], 0
    for e in [e for e in g.events if e['type'] == 'score_change']:
        cur = (e['home_score'] - e['away_score']) * (1 if q == 'home' else -1)
        pts.append((e['_t'], cur))
    pts.append((60, cur))
    mx = max(4, max(abs(v) for _, v in pts) + 1)
    X = lambda t: t / 60 * W
    Y = lambda v: H / 2 - v / mx * (H / 2 - 10)
    path = f'M0 {Y(0):.1f}'
    last = 0
    for t, v in pts[1:]:
        path += f' L{X(t):.1f} {Y(last):.1f} L{X(t):.1f} {Y(v):.1f}'
        last = v
    shade = ''
    for r in rn[:6]:
        col = G if r['team'] == q else '#f87171'
        shade += f'<rect x="{X(r["from"]):.1f}" y="0" width="{max(3, X(r["to"]) - X(r["from"])):.1f}" height="{H}" fill="{col}" opacity=".16"/>'
    grid_lines = ''.join(f'<line x1="{X(t)}" y1="0" x2="{X(t)}" y2="{H}" stroke="#262626"/><text x="{X(t) + 4}" y="{H - 8}" fill="#6b6b6b" font-size="16">{t}\'</text>' for t in (10, 20, 30, 40, 50))
    svg = (f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}" style="background:#121212;border-radius:18px">{shade}{grid_lines}'
           f'<line x1="0" y1="{Y(0)}" x2="{W}" y2="{Y(0)}" stroke="#4a4a4a"/><path d="{path}" fill="none" stroke="#fff" stroke-width="3"/>'
           f'<text x="10" y="26" fill="{G}" font-size="18" font-weight="700">{A} führt</text><text x="10" y="{H - 30}" fill="#f87171" font-size="18" font-weight="700">{B} führt</text></svg>')
    lst = ''
    for r in rn[:3]:
        ctx = ', '.join(f'{n}× {k}' for k, n in r['context'].most_common(3)) or 'keine Fehler oder Strafen des Gegners'
        sc = ', '.join(f'{n}× {k}' if n > 1 else k for k, n in r['scorers'].most_common(3))
        s_from = r['score_from'] if q == 'home' else r['score_from'][::-1]
        s_to = r['score_to'] if q == 'home' else r['score_to'][::-1]
        cls = 'pos' if r['team'] == q else 'neg'
        lst += (f'<tr><td><span class="{cls}">{r["len"]}:0 {g.abbr(r["team"])}</span></td><td>{de(r["from"], 0)}.–{de(r["to"], 0)}.</td>'
                f'<td>{s_from[0]}:{s_from[1]} → {s_to[0]}:{s_to[1]}</td></tr><tr><td colspan="3" style="font-size:19px;color:#bdbdbd;font-weight:400;background:#111;border-radius:14px;padding:10px 16px">Tore: {sc} · Dabei: {ctx}</td></tr>')
    body = (f'<div style="position:absolute;top:390px;left:64px">{svg}</div>'
            f'<div style="position:absolute;top:780px;left:64px;right:64px"><div class="sec">Größte Serien (ab 3 Toren in Folge)</div>'
            f'<table class="t" style="font-size:23px"><tr><th>Serie</th><th>Minute</th><th>Stand ({A}:{B})</th></tr>{lst or "<tr><td colspan=3>Keine Serie mit 3 oder mehr Toren in Folge.</td></tr>"}</table></div>')
    deck.add('03_verlauf', 'Spielanalyse · 3/7 · Spielverlauf', title, 'Tordifferenz im Spielverlauf und Serien', body)

    # ---------- 04 Auszeiten
    trs = ''
    to_sum = {'home': [0, 0], 'away': [0, 0]}
    sgn0 = lambda d: ('+' if d > 0 else '') + str(d) if d else '±0'
    for e in sorted(g.timeouts(q) + g.timeouts(o), key=lambda e: e['_t']):
        t = e['_t']
        tq = e['competitor']
        nxt = window(g, tq, t, min(60, t + 5))
        s_ = score_at(g, t)
        s_ = s_ if q == 'home' else s_[::-1]
        d = nxt[0] - nxt[1]
        to_sum[tq][0] += d
        to_sum[tq][1] += 1
        trs += (f'<tr><td>{g.abbr(tq)}</td><td>{de(t, 0)}.</td><td>{s_[0]}:{s_[1]}</td>'
                f'<td>{nxt[0]}:{nxt[1]}</td><td class="{"pos" if d > 0 else "neg" if d < 0 else ""}">{sgn0(d)}</td></tr>')
    body = (f'<div style="position:absolute;top:400px;left:64px;right:64px"><table class="t"><tr><th>Auszeit</th><th>Minute</th><th>Stand ({A}:{B})</th>'
            f'<th>Nächste 5 Min.</th><th>Bilanz</th></tr>{trs or "<tr><td colspan=5>Keine Auszeiten erfasst.</td></tr>"}</table>'
            + ''.join(f'<div style="display:flex;justify-content:space-between;background:#1f1f1f;border-radius:14px;padding:16px;margin-top:10px;font-size:25px">'
                      f'<b>Summe {g.abbr(x)} ({to_sum[x][1]} Auszeit{"en" if to_sum[x][1] != 1 else ""})</b>'
                      f'<b class="{"pos" if to_sum[x][0] > 0 else "neg" if to_sum[x][0] < 0 else ""}">{sgn0(to_sum[x][0])}</b></div>'
                      for x in (q, o) if to_sum[x][1]) + '</div>')
    notes = (f'<div class="note" style="top:1080px">„Nächste 5 Minuten“ = Tore : Gegentore des Teams, das die Auszeit genommen hat, '
             f'in den fünf Minuten nach der Auszeit (bei Auszeiten nach der 55. Minute bis Spielende). Bilanz = Tordifferenz dieser fünf Minuten, Summe = alle Auszeiten eines Teams zusammen.</div>')
    deck.add('04_auszeiten', 'Spielanalyse · 4/7 · Auszeiten', title, 'Torverhältnis nach den Auszeiten', body, notes)

    # ---------- 05 Über-/Unterzahl
    base_pp = defaultdict(lambda: [0, 0, 0.0])
    for x in others:
        r = power_play(x, x.side)
        for k in r:
            for i in range(3):
                base_pp[k][i] += r[k][i]
    n_o = len(others) or 1
    def pprow(label, k):
        a, b, m = pp[k]
        ba, bb, bm = base_pp[k]
        d = a - b
        return (f'<tr><td>{label}</td><td>{de(m, 0)} Min.</td><td>{a}:{b}</td><td class="{"pos" if d > 0 else "neg" if d < 0 else ""}">{("+" if d > 0 else "") + str(d) if d else "±0"}</td>'
                f'<td style="color:#9a9a9a">{de((ba - bb) / n_o)}</td></tr>')
    susp = Counter(short((e.get('player') or {}).get('name')) for e in g.events if e['type'] == 'suspension' and e.get('competitor') == q)
    susp_o = Counter(short((e.get('player') or {}).get('name')) for e in g.events if e['type'] == 'suspension' and e.get('competitor') == o)
    body = (f'<div style="position:absolute;top:400px;left:64px;right:64px"><table class="t"><tr><th>{A} in</th><th>Dauer</th><th>Tore</th><th>Bilanz</th><th>Saison Ø/Spiel</th></tr>'
            f'{pprow("Überzahl", "ueber")}{pprow("Unterzahl", "unter")}{pprow("Gleichzahl", "gleich")}</table></div>'
            f'<div class="note" style="top:780px;font-size:23px;color:#e5e5e5">Zeitstrafen {A}: {", ".join(f"{k} ({v}×)" if v > 1 else k for k, v in susp.items()) or "keine"}<br>'
            f'Zeitstrafen {B}: {", ".join(f"{k} ({v}×)" if v > 1 else k for k, v in susp_o.items()) or "keine"}</div>')
    notes = (f'<div class="note" style="top:1060px">Überzahl = Gegner hat mehr Spieler mit Zeitstrafe auf der Bank. Dauer aus den Zeitstrafen '
             f'(2 Minuten bzw. erfasste Länge); Tore zählen nach dem Zustand im Moment des Treffers.</div>')
    deck.add('05_ueberzahl', 'Spielanalyse · 5/7 · Über- und Unterzahl', title, 'Tore bei Zeitstrafen', body, notes)

    # ---------- 06 Wurfbild und Torhüter
    def by_kind(qq):
        c = defaultdict(lambda: [0, 0])
        for e in g.shots(qq):
            k = shot_kind(e)
            c[k][1] += 1
            if e['type'] == 'score_change':
                c[k][0] += 1
        return c
    ka, kb = by_kind(q), by_kind(o)
    krows = ''
    for k in ('position', 'durchbruch', 'kreis', 'gegenstoss', '7m', 'freiwurf'):
        if not ka[k][1] and not kb[k][1]:
            continue
        f = lambda c: f'{c[0]}/{c[1]} <small style="color:#9a9a9a">({de(pct(c[0], c[1]), 0)} %)</small>' if c[1] else '–'
        krows += f'<tr><td>{KIND_LABEL[k]}</td><td>{f(ka[k])}</td><td>{f(kb[k])}</td></tr>'
    zone_players = defaultdict(Counter)
    for e in g.goals(q):
        zone_players[e.get('zone') or 'unknown'][short((e.get('scorer') or {}).get('name')) or '?'] += 1
    zones_o = Counter((e.get('zone') or 'unknown') for e in g.goals(o))
    spots = {'wing_left': (7, 22), 'six_meter_left': (27, 33), 'six_meter_centre': (50, 39), 'six_meter_right': (73, 33), 'wing_right': (93, 22),
             'nine_meter_left': (20, 62), 'nine_meter_centre': (50, 77), 'nine_meter_right': (80, 62), 'back_court': (82, 92)}
    CW, CH = 952, 395
    mxz = max([sum(zone_players[k].values()) for k in spots] + [1])
    dots = ''
    for k, (x, y) in spots.items():
        v = sum(zone_players[k].values())
        cx, cy = x / 100 * CW, y / 100 * CH
        r = (18 + 18 * v / mxz) if v else 13
        dots += (f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="{r:.0f}" fill="{G if v else "#2a2a2a"}" opacity="{0.45 + 0.55 * v / mxz if v else 1}"/>'
                 f'<text x="{cx:.0f}" y="{cy + 7:.0f}" text-anchor="middle" font-size="21" font-weight="900" fill="{"#0a0a0a" if v else "#777"}">{v}</text>')
        names = [f'{n} {c}' if c > 1 else n for n, c in zone_players[k].most_common()]
        for i, line in enumerate([' · '.join(names[j:j + 2]) for j in range(0, len(names), 2)]):
            dots += f'<text x="{cx:.0f}" y="{cy + r + 22 + i * 21:.0f}" text-anchor="middle" font-size="17" fill="#e5e5e5">{line}</text>'
        if zones_o.get(k):
            lab = f'{zones_o[k]} GT'
            bw = 22 + 12 * len(lab)
            by = cy - 14
            bx = cx + r + 8 if cx + r + 8 + bw < CW - 6 else cx - r - 8 - bw
            dots += (f'<rect x="{bx:.0f}" y="{by:.0f}" width="{bw}" height="28" rx="14" fill="#dc2626"/>'
                     f'<text x="{bx + bw / 2:.0f}" y="{by + 20:.0f}" text-anchor="middle" font-size="18" font-weight="900" fill="#fff">{lab}</text>')
    unk = zone_players.get('unknown', Counter())
    unk_txt = ', '.join(f'{n} {c}' if c > 1 else n for n, c in unk.most_common())
    court_html = (f'<div class="sec">Tore {A} nach Zone und Torschütze · <span style="background:#dc2626;color:#fff;border-radius:10px;padding:2px 10px;font-weight:800">GT</span> Gegentore aus der Zone</div>'
                  f'<svg width="{CW}" height="{CH}" style="background:#121212;border-radius:16px">'
                  f'<rect x="{CW / 2 - 70}" y="0" width="140" height="8" fill="#fff"/>'
                  f'<path d="M{CW * .12} 0 Q{CW * .16} {CH * .42} {CW / 2} {CH * .42} T{CW * .88} 0" fill="none" stroke="#3a3a3a" stroke-width="2"/>'
                  f'<path d="M0 {CH * .1} Q{CW * .06} {CH * .8} {CW / 2} {CH * .8} T{CW} {CH * .1}" fill="none" stroke="#3a3a3a" stroke-width="2" stroke-dasharray="8 6"/>{dots}</svg>'
                  f'<div style="font-size:15px;color:#8a8a8a;margin-top:4px;line-height:1.35">{"Ohne Zone (Siebenmeter u. a.): " + unk_txt + " · " if unk_txt else ""}Zonen gibt es nur für Tore, nicht für Fehlwürfe. Die Wurfart vergibt Sportradar pro Aktion, unabhängig von der Position des Spielers.</div>')
    court_top = 395 + 34 + krows.count('<tr>') * 48 + 18
    keepers = defaultdict(lambda: [0, 0])
    for e in g.saves_against(q):
        k = next((pl['name'] for pl in e.get('players', []) if pl.get('type') == 'saved'), None)
        if k:
            keepers[short(k)][0] += 1
    for e in g.goals(o):
        k = next((pl['name'] for pl in e.get('players', []) if pl.get('type') == 'goalkeeper'), None)
        if k:
            keepers[short(k)][1] += 1
    knames = {}
    for pid_, (v_, tm_, _x) in xg_keep.items():
        if tm_ == hb[q]:
            nm_ = next((pp['name'] for pp in main.get('players', []) if pp['id'] == pid_), '')
            knames[nm_.split()[-1] if nm_ else pid_] = v_
    kx = lambda k: next((f', xG verhindert {("+" if v > 0.05 else "−" if v < -0.05 else "±") + de(abs(v))}' for n_, v in knames.items() if n_ and n_.lower() in k.lower()), '')
    ktxt = ' · '.join(f'{k} {v[0]} {"Parade" if v[0] == 1 else "Paraden"} / {v[0] + v[1]} Würfe ({de(pct(v[0], v[0] + v[1]), 0)} %{kx(k)})' for k, v in sorted(keepers.items(), key=lambda x: -(x[1][0] + x[1][1])) if v[0] + v[1])
    body = (f'<div style="position:absolute;top:385px;left:64px;right:64px"><table class="t" style="font-size:20px;border-spacing:0 5px"><tr><th>Treffer / Würfe</th><th>{A}</th><th>{B}</th></tr>{krows}</table></div>'
            f'<div style="position:absolute;top:{court_top}px;left:64px;right:64px">{court_html}'
            f'<div style="font-size:16px;color:#bdbdbd;margin-top:4px;line-height:1.35">Torhüter {A}: {ktxt or "keine Daten"}</div></div>')
    notes = ''
    deck.add('06_wurfbild', 'Spielanalyse · 6/7 · Wurfbild', title, 'Abschlüsse, Zonen und Torhüter', body, notes)

    # ---------- 07 Spieler
    pmap = {sr: hbl for hbl, sr in (tl.get('playerMap') or {}).items()}
    hpi_rows = []  # (Runde, Spieler, HPI, Position) nur mit erfassten Aktionen (events > 0)
    for rp in DATA.glob('round-*.json'):
        rnd = int(rp.stem.split('-')[1])
        for h in json.loads(rp.read_text(encoding='utf-8')).get('hpi', []):
            ix = h.get('index') or {}
            if ix.get('avg') is not None and (ix.get('events') or 0) > 0:
                hpi_rows.append((rnd, h['dc_id'], ix['avg'], h.get('position')))
    hpi_now = {pid: (v, pos) for rnd, pid, v, pos in hpi_rows if rnd == g.round}
    season_by = defaultdict(list)
    pos_vals = defaultdict(list)
    for rnd, pid, v, pos in hpi_rows:
        if rnd < g.round:
            season_by[pid].append(v)
            pos_vals[pos].append(v)
    POS_DE = {'Left Wing': 'LA', 'Right Wing': 'RA', 'Left Back': 'RL', 'Right Back': 'RR', 'Centre Back': 'RM', 'Pivot': 'KM', 'Goalkeeper': 'TW'}
    players = []
    for pl in g.stats[q].get('players', []):
        s_ = pl.get('statistics') or {}
        hbl = pmap.get(pl['id'])
        hpi, pos = hpi_now.get(hbl, (None, None))
        pf = Counter(phase(e['_t']) for e in g.faults(q) if (e.get('player') or {}).get('id') == pl['id'])
        rf = sum(pf.values())
        if hpi is None and not (s_.get('shots') or s_.get('assists') or rf or s_.get('saves') or s_.get('suspensions')):
            continue
        ss = season_by.get(hbl, [])
        players.append({'id': hbl, 'name': pl['name'], 'goals': s_.get('goals_scored', 0), 'shots': s_.get('shots', 0), 'assists': s_.get('assists', 0),
                        'faults': rf, 'fault_phase': pf, 'susp': s_.get('suspensions', 0), 'saves': s_.get('saves', 0), 'hpi': hpi, 'pos': pos,
                        'season': st.mean(ss) if ss else None, 'season_n': len(ss), 'league': st.mean(pos_vals[pos]) if pos_vals.get(pos) else None,
                        'xg': xg_play.get(hbl), 'prev': (xg_keep.get(hbl) or (None,))[0]})
    players.sort(key=lambda x: -(x['hpi'] if x['hpi'] is not None else -1))
    def hcell(v, ref, scale):
        if v is None:
            return '<td style="color:#6b6b6b">–</td>'
        if ref is None:
            return f'<td>{de(v)}</td>'
        bg, col = cell_color((v - ref) / scale)
        return f'<td style="background:{bg};color:{col};font-weight:800">{de(v)}</td>'
    def xgcell(x):
        if x['prev'] is not None and x['saves'] + (x['shots'] or 0) >= 0 and x['xg'] is None:
            v = x['prev']; c = '#22c55e' if v > 0.05 else '#ef4444' if v < -0.05 else '#bdbdbd'
            return f'<span style="color:{c};font-weight:800">{("+" if v > 0.05 else "−" if v < -0.05 else "±") + de(abs(v))}</span> <small style="color:#9a9a9a">verh.</small>'
        if x['xg'] is None:
            return '<span style="color:#6b6b6b">–</span>'
        d = x['goals'] - x['xg']; c = '#22c55e' if d > 0.5 else '#ef4444' if d < -0.5 else '#e5e5e5'
        return f'<span style="color:{c};font-weight:800">{de(x["xg"])}</span>'
    prow = ''
    for x in players:
        worst_ph = (PHASES[x['fault_phase'].most_common(1)[0][0]] if x['fault_phase'] else '')
        prow += (f'<tr><td style="white-space:nowrap">{initial(x["name"])} <small style="color:#8a8a8a;font-weight:500">{POS_DE.get(x["pos"], "")}</small></td>'
                 f'<td>{x["goals"]}/{x["shots"]}' + (f' <small style="color:#9a9a9a">· {x["saves"]} P.</small>' if x['saves'] else '') +
                 f'</td><td>{xgcell(x)}</td><td>{x["assists"]}</td><td>{x["faults"]}{f" <small style=color:#9a9a9a>({worst_ph})</small>" if worst_ph and x["faults"] > 1 else ""}</td><td>{x["susp"]}</td>'
                 + hcell(x['hpi'], x['season'], 12) + hcell(x['season'], x['league'], 10)
                 + (f'<td style="color:#bdbdbd">{de(x["league"])}</td>' if x['league'] is not None else '<td style="color:#6b6b6b">–</td>') + '</tr>')
    fs_, sp_ = (19, 5) if len(players) <= 13 else (17, 3) if len(players) <= 16 else (16, 2)
    body = (f'<div style="position:absolute;top:375px;left:64px;right:64px"><table class="t" style="font-size:{fs_}px;border-spacing:0 {sp_}px"><tr><th>Spieler</th><th>Tore/Würfe</th><th>xG</th><th>Ass.</th>'
            f'<th>TF</th><th>2′</th><th>HPI</th><th>Saison Ø</th><th>Liga Ø</th></tr>{prow}</table>__NOTES__</div>')
    notes = ('<div style="font-size:15px;line-height:1.4;color:#8f8f8f;margin-top:10px"><span class="lg" style="background:#067832"></span>besser &nbsp;'
             '<span class="lg" style="background:#ecece8"></span>gleich &nbsp;<span class="lg" style="background:#aa1226"></span>schlechter. '
             'HPI (Spieltag) im Vergleich zum eigenen Saisonschnitt, Saisonschnitt im Vergleich zum Ligaschnitt der Position (jeweils bisherige Spieltage). '
             'Liga Ø = Schnitt der Position. HPI nur bei erfassten Aktionen. xG: grün = mehr Tore als erwartet, rot = weniger; bei Torhütern verhinderte Tore (erwartete − tatsächliche Gegentore). TF = technische Fehler (Ball + Regel; Klammer: Phase mit den meisten), 2′ = Zeitstrafen.</div>')
    body = body.replace('__NOTES__', notes); notes = ''
    deck.add('07_spieler', 'Spielanalyse · 7/7 · Spieler', title, f'Team Score {de(ts[q]["score"]) if q in ts else "–"} · Einzelwerte', body, notes)

    # ---------- 08–10 Radare
    top = [x for x in players if x['id'] and x['hpi'] is not None][:3]
    imgs = radar_images([x['id'] for x in top], g.round, out)
    for i, x in enumerate(top, 1):
        if x['id'] not in imgs:
            continue
        line = (f'{x["saves"]} Paraden' if x['saves'] else f'{x["goals"]} Tore · {x["assists"]} Assists') + f' · HPI {de(x["hpi"])}'
        body = (f'<div style="position:absolute;top:470px;left:64px;right:64px;bottom:116px;background:#fff;border-radius:28px;overflow:hidden;display:flex;align-items:center;justify-content:center;padding:10px">'
                f'<img src="{b64(imgs[x["id"]])}" style="max-width:100%;max-height:100%;object-fit:contain"></div>')
        deck.add(f'{7 + i:02d}_radar_{short(x["name"]).lower()}', f'Spieltags-Radar · {g.round}. Spieltag', full(x['name']),
                 f'{line}<br><span style="font-size:22px;color:#8a8a8a">Vergleich mit Spielern derselben Position an diesem Spieltag</span>', body)

    deck.render(out)
    for pth in out.glob('_radar_*.png'):
        pth.unlink()

    # ---------- Post-Text und Prüfungen
    lines = [f'📊 Spielanalyse: {title} {res} ({g.round}. Spieltag)', '',
             f'• {facts[0]}', f'• {facts[1]}']
    if rn:
        lines.append(f'• {facts[2]}')
    lines.append(f'• {facts[-1]}')
    if q in ts:
        lines.append(f'• Team Score {A}: {de(ts[q]["score"])} (Saisonschnitt {de(ts[q]["season"])})')
    if q in xg_team and o in xg_team:
        lines.append(f'• xG: {A} {de(xg_team[q])} – {de(xg_team[o])} {B} · xGOT: {de(xgot_team[q])} – {de(xgot_team[o])}' + (f' · Torhüter {A}: {("+" if prev_team[q] > 0.05 else "−" if prev_team[q] < -0.05 else "±") + de(abs(prev_team[q]))} verhinderte Tore' if q in prev_team else ''))
    lines += ['', 'Phasenprofil, Serien, Auszeiten, Über-/Unterzahl, Wurfbild und Spielerwerte in den Bildern 👉', '',
              'Daten: Sportradar, HBL · Inoffizielle Fan-Analyse', '',
              '#handball #hbl #handballbundesliga #spielanalyse #7scouting']
    (out / 'post.txt').write_text('\n'.join(lines), encoding='utf-8')
    report = {'spiel': g.id, 'titel': title, 'ergebnis': res, 'datenluecken': gaps, 'dateien': sorted(x.name for x in out.glob('*.png'))}
    print(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--team', default='Hannover')
    ap.add_argument('--spiel', help='Sportradar-ID, z. B. sr:sport_event:72473294 (Standard: letztes Spiel)')
    ap.add_argument('--out', default=str(ROOT / 'analyse'))
    a = ap.parse_args()
    build(a.team, a.spiel, Path(a.out))
