"""Erkundet, wie weit HBL-/Sportradar-Daten vor 2018/19 zurückreichen. Log: nur Strukturen und Zählwerte."""
import json, sys
import requests
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum; Archiv)'
HBL = 'https://www.opel-hbl.de/api/synergy'
EMB = 'https://embed-api.eui.connect.sportradar.com/v1/embed/248'
def show(label, url, params=None):
    try:
        r = S.get(url, params=params, timeout=30)
        txt = r.text[:700].replace('\n', ' ')
        print(f'## {label} -> {r.status_code}\n{txt}\n')
        return r.json() if r.ok and r.content else None
    except Exception as e:
        print(f'## {label} -> Fehler {type(e).__name__}\n')
fid = sys.argv[1] if len(sys.argv) > 1 else '4b542951-395b-11ef-8175-b34af1083d1d'
d = show('embed fixture_detail', f'{EMB}/fixture_detail', {'fixtureId': fid})
fx = ((d or {}).get('data') or {}).get('fixture') or {}
print('fixture keys', sorted(fx.keys()))
print('fixture ids', {k: v for k, v in fx.items() if 'id' in k.lower() or 'season' in k.lower() or 'competition' in k.lower()})
for p in ['seasons', 'season/list', 'competition/seasons', 'competitions', 'season', 'season/seasons']:
    show('synergy ' + p, f'{HBL}/{p}')
for p in ['seasons', 'competition_detail', 'competition_seasons', 'season_list']:
    show('embed ' + p, f'{EMB}/{p}')
show('hpi seasons', 'https://hpi.handball-bundesliga.de/api/seasons')
