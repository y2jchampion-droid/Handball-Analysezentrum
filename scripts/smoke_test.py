"""Seitentest vor der Veröffentlichung: öffnet die wichtigsten Seiten im iPhone-Format und bricht bei Fehlern ab.

Aufruf: python scripts/smoke_test.py <ordner> [--quick]
Fehler = Skriptfehler auf der Seite (pageerror) oder Hauptbereich ohne Inhalt.
"""
import functools, http.server, json, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(sys.argv[1] if len(sys.argv) > 1 else 'site').resolve()
main = json.loads((root / 'data' / 'main.json').read_text(encoding='utf-8'))
HAN = 'fea93a14-3952-11ef-a7e0-af5c55c3771d'
team = HAN if any(t['id'] == HAN for t in main['teams']) else main['teams'][0]['id']
field = max(main['field'], key=lambda r: r['stats'].get('games', 0))['player']
keeper = max(main['keeper'], key=lambda r: r['stats'].get('goalKeeperShotsSaved', 0) or 0)['player']
PAGES = ['#overview', '#predictions', '#matches', '#standings', '#teams', f'#team/{team}', '#history', '#network', '#reports', '#teamradar', '#xg',
         '#players', '#keepers', f'#player/{field}', f'#player/{keeper}', '#compare', '#lineups', '#hpi', '#benchmarks',
         f'#team/{team}', '?league=hbl2#overview', '?league=hbl2#players', '?league=scout#suche', '?league=scout#glossar', '?league=scout#shortlist',
         f'?league=scout#aehnlich?k=hbl|{field}', '?league=ec', '?league=wm', '?league=wm#wm/germany', '?league=wm#wm/prep', '?league=wm#wm/standings']
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Quiet, directory=str(root))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_address[1]}/'
fails = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    for u in PAGES:
        pg = ctx.new_page(); errs = []
        pg.on('pageerror', lambda e, errs=errs: errs.append(str(e)[:200]))
        try:
            pg.goto(base + u, wait_until='networkidle', timeout=45000); pg.wait_for_timeout(800)
            txt = pg.evaluate("(document.querySelector('#main')||document.body).innerText.length")
        except Exception as e:
            errs.append(f'Laden fehlgeschlagen: {str(e)[:150]}'); txt = 0
        if txt < 120: errs.append(f'Hauptbereich fast leer ({txt} Zeichen)')
        print(('OK   ' if not errs else 'FEHL ') + u + ('' if not errs else ' · ' + ' | '.join(errs)))
        if errs: fails.append(u)
        pg.close()
    b.close()
srv.shutdown()
if fails:
    print(f'::error::Seitentest: {len(fails)} Seite(n) fehlerhaft: {", ".join(fails)}'); sys.exit(1)
print(f'Seitentest: alle {len(PAGES)} Seiten ohne Fehler')
