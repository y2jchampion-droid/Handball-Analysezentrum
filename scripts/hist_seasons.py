"""Prüft, ab welcher Saison es Spielberichte mit Statistik und Spielverlauf gibt. Log: nur Zählwerte."""
import json, sys, time
import requests
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum; Archiv)'
HBL = 'https://www.opel-hbl.de/api/synergy'
EMB = 'https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail'
COMP = '4c445e5c-3956-11ef-9d0e-b74f5c057367'
def get(url, params=None, tries=4, to=120):
    for a in range(tries):
        try:
            r = S.get(url, params=params, timeout=to)
            if r.ok: return r.json() if r.content else None
            if r.status_code == 404: return None
        except Exception: pass
        time.sleep(3 + 5 * a)
    return None
seasons = get(f'{HBL}/seasons', {'competitionId': COMP}) or []
seasons = sorted([s for s in seasons if int(__import__('os').environ.get('Y0','1995')) <= (s.get('year') or 0) <= int(__import__('os').environ.get('Y1','2007'))], key=lambda s: s['year'])
out = {}
for s in seasons:
    j = get(f'{HBL}/season/fixtures', {'seasonId': s['seasonId']})
    fx = (j or {}).get('data') or []
    ids = [f.get('fixtureId') or (f.get('id') or '').split(':')[-1] for f in fx]
    ids = [i for i in ids if i]
    sample = ids[:: max(1, len(ids) // 6)][:6]
    stats = ev = hpi = 0
    for fid in sample:
        d = get(EMB, {'fixtureId': fid}, tries=2, to=40) or {}
        st = ((d.get('data') or {}).get('statistics') or {}).get('data') or {}
        rows = [r for side in ('home', 'away') for g in ((st.get('base') or {}).get(side) or {}).get('persons') or [] for r in g.get('rows') or []]
        stats += bool(rows); hpi += any((r.get('statistics') or {}).get('handballPerformanceIndex') for r in rows)
        p = get(EMB, {'fixtureId': fid, 'sub': 'pbp'}, tries=2, to=40) or {}
        n = sum(len(x.get('events') or []) for x in ((p.get('data') or {}).get('periodData') or []))
        ev += n > 50
        if fid == sample[0]:
            print('  Statistik-Felder:', sorted({k for r in rows for k, v in (r.get('statistics') or {}).items() if v not in (None, 0, '0/0')}))
    print(f"{s['nameLocal']}: Spiele {len(ids)}, Stichprobe {len(sample)}: mit Spielerstatistik {stats}, mit Spielverlauf {ev}, mit HPI {hpi}")
    out[s['year']] = dict(id=s['seasonId'], name=s['nameLocal'], games=len(ids))
print(json.dumps(out))
