"""Erkundet, wie weit HBL-/Sportradar-Daten vor 2018/19 zurückreichen. Log: nur Strukturen und Zählwerte."""
import json, sys
import requests
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum; Archiv)'
HBL = 'https://www.opel-hbl.de/api/synergy'
EMB = 'https://embed-api.eui.connect.sportradar.com/v1/embed/248'
COMP = '4c445e5c-3956-11ef-9d0e-b74f5c057367'
def get(url, params=None):
    try:
        r = S.get(url, params=params, timeout=40); return r.status_code, (r.json() if r.ok and r.content else None)
    except Exception as e: return type(e).__name__, None
st, c = get(f'{HBL}/competitions')
comps = (c or {}).get('competitions') or []
print('competitions', st, len(comps))
for x in comps:
    print(' ', x.get('competitionId'), x.get('nameLocal') or x.get('name'), x.get('externalId'), [k for k in x if 'season' in k.lower()])
for params in [{'competitionId': COMP}, {'competitionId': COMP, 'limit': 100}]:
    st, j = get(f'{HBL}/seasons', params); print('seasons', params, st, json.dumps(j)[:1500] if j else '')
# 2018/19 Saison-ID über synergy prüfen
st, j = get(f'{HBL}/season/fixtures', {'seasonId': 'c5b05bfc-3956-11ef-b762-b908c60af10a'})
print('fixtures 2018/19', st, len((j or {}).get('data') or []) if isinstance(j, dict) else j)
