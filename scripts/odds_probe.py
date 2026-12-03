"""Einmaliger Test des PinnOdds-Zugangs. Gibt nur Strukturen aus, nie den Schlüssel."""
import json, os, sys, requests

key = os.environ.get('PINNACLE_KEY')
if not key:
    sys.exit('PINNACLE_KEY fehlt')
BASE = 'https://pinnodds.com'
H = {'x-portal-apikey': key}

def get(path, **params):
    r = requests.get(BASE + path, headers=H, params=params, timeout=30)
    print(f'GET {path} {params} -> {r.status_code}', {k: v for k, v in r.headers.items() if 'limit' in k.lower() or 'remaining' in k.lower()})
    try:
        return r.json()
    except ValueError:
        print(r.text[:300]); return None

s = None
print(json.dumps(s, ensure_ascii=False)[:800])
hid = None
if isinstance(s, list):
    hid = next((x.get('id') for x in s if 'handball' in str(x.get('name', '')).lower()), None)
if hid is None:
    for sid in (15, 16, 17, 19, 20, 21, 22, 23):
        d = get('/kit/v1/prematch/fixtures', sport_id=sid)
        name = (d or {}).get('sport_name') if isinstance(d, dict) else None
        print('sport_id', sid, '->', name)
        if name and 'handball' in name.lower():
            hid = sid; data = d; break
else:
    data = get('/kit/v1/prematch/fixtures', sport_id=hid)
print('Handball-ID:', hid)
evs = (data or {}).get('events', []) if hid else []
print('Events:', len(evs), 'Ligen:', sorted({e.get('league_name') for e in evs})[:40])
for e in evs:
    ln = str(e.get('league_name', '')).lower()
    if 'germany' in ln and 'bundesliga' in ln and '2.' not in ln:
        p = (e.get('periods') or {}).get('num_0') or {}
        print(json.dumps({k: e.get(k) for k in ('event_id', 'league_name', 'home', 'away', 'starts')}, ensure_ascii=False),
              '| ML', p.get('money_line'), '| Totals', {k: (v.get('over'), v.get('under')) for k, v in (p.get('totals') or {}).items()},
              '| Spreads', {k: (v.get('home'), v.get('away')) for k, v in list((p.get('spreads') or {}).items())[:4]})
