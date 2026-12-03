"""Einmaliger Test des Pinnacle-Odds-Zugangs (RapidAPI). Gibt nur Strukturen aus, nie den Schlüssel."""
import json, os, sys, requests

names = ['PINNACLE_KEY', 'PINNACLE_API_KEY', 'PINNACLE_ODDS_KEY', 'RAPIDAPI_KEY', 'PINNACLE']
found = [(n, os.environ.get(n)) for n in names if os.environ.get(n)]
print('Secrets gefunden:', [n for n, _ in found])
if not found:
    sys.exit('Kein Schlüssel gefunden')
name, key = found[0]
host = 'pinnacle-odds.p.rapidapi.com'
H = {'x-rapidapi-key': key, 'x-rapidapi-host': host}

def get(path, **params):
    r = requests.get(f'https://{host}{path}', headers=H, params=params, timeout=30)
    print(f'GET {path} {params} -> {r.status_code}; Rest-Kontingent:',
          {k: v for k, v in r.headers.items() if 'ratelimit' in k.lower()})
    try:
        return r.json()
    except ValueError:
        print(r.text[:300])
        return None

sports = get('/kit/v1/sports')
print(json.dumps(sports, ensure_ascii=False)[:1500])
hid = None
if isinstance(sports, list):
    for s in sports:
        if 'handball' in str(s.get('name', '')).lower():
            hid = s.get('id')
print('Handball-ID:', hid)
if hid:
    m = get('/kit/v1/markets', sport_id=hid, is_have_odds='true')
    evs = (m or {}).get('events', []) if isinstance(m, dict) else []
    print('Events:', len(evs))
    for e in evs:
        if 'bundesliga' in str(e.get('league_name', '')).lower() and 'germany' in str(e.get('league_name', '')).lower():
            print(json.dumps({k: e.get(k) for k in ('event_id', 'league_name', 'home', 'away', 'starts')}, ensure_ascii=False))
            p = (e.get('periods') or {}).get('num_0') or {}
            print('  Markt-Schlüssel:', list(p))
            print('  money_line:', p.get('money_line'))
            print('  totals:', json.dumps(p.get('totals'), ensure_ascii=False)[:400])
            print('  spreads:', json.dumps(p.get('spreads'), ensure_ascii=False)[:300])
