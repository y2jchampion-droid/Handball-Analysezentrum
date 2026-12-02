"""Einmaliger Testabruf aller Quellen; speichert Rohantworten nach probe_out/."""
import json, os, re, time, pathlib, requests
OUT = pathlib.Path('probe_out'); OUT.mkdir(exist_ok=True)
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum)'
SEASON = 'c4a3125f-79f2-11f1-9a19-5f7c8c2ed877'
H = 'https://www.opel-hbl.de'
log = []
def get(name, url, headers=None, save=True):
    try:
        r = S.get(url, headers=headers or {}, timeout=40)
        log.append(f'{r.status_code} {len(r.content):>9} {url}')
        if save: (OUT / name).write_bytes(r.content)
        return r
    except Exception as e:
        log.append(f'ERR {url} {e}'); return None
get('seasons.json', f'{H}/api/synergy/seasons?competitionId=4c445e5c-3956-11ef-9d0e-b74f5c057367')
for p in ['roster', 'teams-in-season', 'fixtures', 'rounds']:
    get(f'{p}.json', f'{H}/api/synergy/season/{p}?seasonId={SEASON}' + ('&offset=0' if p == 'roster' else ''))
get('roster_100.json', f'{H}/api/synergy/season/roster?seasonId={SEASON}&offset=100')
get('po_field.json', f'{H}/api/synergy/season-statistic/player-overview?seasonId={SEASON}&statisticType=fieldplayer')
get('po_keeper.json', f'{H}/api/synergy/season-statistic/player-overview?seasonId={SEASON}&statisticType=goalkeeper')
get('team_overview.json', f'{H}/api/synergy/season-statistic/team-overview?seasonId={SEASON}')
r = get('rounds2.json', f'{H}/api/synergy/season/rounds?seasonId={SEASON}', save=False)
try:
    rounds = r.json(); txt = json.dumps(rounds)[:3000]; log.append('ROUNDS ' + txt)
    codes = re.findall(r'"code":\s*"([0-9a-f]{6})"', json.dumps(rounds))
    if codes:
        get('po_field_round.json', f'{H}/api/synergy/season-statistic/player-overview?seasonId={SEASON}&roundCode={codes[0]}&statisticType=fieldplayer')
        get('team_overview_round.json', f'{H}/api/synergy/season-statistic/team-overview?seasonId={SEASON}&roundCode={codes[0]}')
except Exception as e: log.append(f'rounds parse {e}')
# Spielerseite + JS-Bundles nach synergy-Endpunkten durchsuchen (für Körpergröße/Gewicht)
pr = get('player_page.html', f'{H}/de/player/f6ee8ec4-3955-11ef-9446-e79bf7b1fa4b')
eps = set()
if pr is not None:
    eps |= set(re.findall(r'/api/[a-zA-Z0-9_/\-]+', pr.text))
    ctx = []
    for js in list(set(re.findall(r'(?:src|href)="(/[^"]+\.js)"', pr.text)))[:60]:
        jr = get('js', H + js, save=False)
        if jr is not None:
            eps |= set(re.findall(r'/api/[a-zA-Z0-9_/\-]+', jr.text))
            for m in re.finditer(r'api/synergy/player/[a-z\-]+', jr.text):
                ctx.append(jr.text[max(0, m.start()-300):m.end()+300])
    (OUT / 'js_context.txt').write_text('\n\n=====\n'.join(ctx))
    m = re.search(r'(?:height|groesse|größe)[^0-9]{0,40}(\d{3})', pr.text, re.I); log.append(f'HEIGHT-IN-HTML {m.group(0) if m else None}')
log.append('ENDPOINTS ' + json.dumps(sorted(eps)))
for cand in ['person', 'player', 'season/player', 'player-profile', 'person-profile']:
    get(f'cand_{cand.replace("/","_")}.json', f'{H}/api/synergy/{cand}?personId=f6ee8ec4-3955-11ef-9446-e79bf7b1fa4b&seasonId={SEASON}')
# HPI Spieltagslisten
get('hpi_tournament.json', 'https://hpi.handball-bundesliga.de/api/tournament/1')
# Sportradar: Embed (ohne Schlüssel) und API-Timeline (mit Schlüssel)
fx = None
try:
    fixtures = json.loads((OUT / 'fixtures.json').read_text()); log.append('FIXTURE-KEYS ' + json.dumps(fixtures if isinstance(fixtures, dict) and len(json.dumps(fixtures)) < 1500 else str(fixtures)[:1500]))
    fx = re.findall(r'"fixtureId":\s*"([0-9a-f-]{36})"', json.dumps(fixtures))[:1] or re.findall(r'"id":\s*"([0-9a-f-]{36})"', json.dumps(fixtures))[:1]
except Exception as e: log.append(f'fixtures parse {e}')
get('embed_fixture.json', 'https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail?fixtureId=fe28cc0f-79f2-11f1-9db0-db00829593fa')
get('embed_fixture_done.json', 'https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail?fixtureId=2efad76a-79f3-11f1-ab35-0f8fa11c0c47')
key = os.environ.get('SPORTRADAR_KEY', '')
for lvl in ['trial', 'production']:
    r = get(f'sr_timeline_{lvl}.json', f'https://api.sportradar.com/handball/{lvl}/v2/en/sport_events/sr:sport_event:72473056/timeline.json', headers={'x-api-key': key})
    time.sleep(1.2)
    if r is not None and r.ok: break
for ep in ['season-info', 'statistics-season-matches']:
    for prm in ['personId', 'playerId', 'id']:
        get(f'player_{ep}_{prm}.json', f'{H}/api/synergy/player/{ep}?{prm}=f6ee8ec4-3955-11ef-9446-e79bf7b1fa4b&seasonId={SEASON}')
(OUT / 'player_page.html').unlink(missing_ok=True)
(OUT / 'log.txt').write_text('\n'.join(log))
print('\n'.join(l[:300] for l in log))
