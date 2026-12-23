"""Spielverläufe (Sportradar-Timelines) früherer HBL-Saisons laden, kompakt speichern.

Ablage: data/hist-timelines/<jahr>.json.gz  (nicht unter site/, wird nicht veröffentlicht)
Fortsetzbar: bereits geladene Spiele werden übersprungen. Bei erschöpftem Kontingent (403/429 dauerhaft)
wird sauber abgebrochen; der nächste Lauf macht weiter.
Im Log stehen nur Zählwerte.
"""
import gzip, json, os, sys, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'hist-timelines'
CFG = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
SR = CFG['leagues']['hbl']['sportradar']
BASE = f"https://api.sportradar.com/handball/{SR['access_level']}/v2/en"
KEY = os.environ.get('SPORTRADAR_KEY')
WANT = sys.argv[1].split(',') if len(sys.argv) > 1 else ['18/19', '19/20', '20/21', '21/22', '22/23', '23/24', '24/25', '25/26']
BUDGET = float(os.environ.get('BUDGET_MIN', '320')) * 60
T0 = time.time()
S = requests.Session()
CALLS = 0


class Stop(Exception):
    pass


def get(path, params=None):
    global CALLS
    for attempt in range(5):
        time.sleep(1.1)
        CALLS += 1
        r = S.get(f'{BASE}/{path}', params=params, headers={'x-api-key': KEY}, timeout=60)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 404:
            return None
        if r.status_code in (403, 429) and attempt >= 2:
            raise Stop(f'HTTP {r.status_code}')
        time.sleep(3 + 5 * attempt)
    raise Stop('keine Antwort')


def compact(tl):
    ev = tl.get('sport_event', {})
    comps = [{'id': c['id'], 'name': c.get('name'), 'q': c.get('qualifier')} for c in ev.get('competitors', [])]
    events = []
    for e in tl.get('timeline', []):
        x = {'t': e.get('type'), 'm': e.get('match_time'), 'c': e.get('match_clock'), 'p': e.get('period'), 'q': e.get('competitor'),
             'hs': e.get('home_score'), 'as': e.get('away_score')}
        pl = []
        for p in e.get('players', []) or []:
            pl.append([p.get('id'), p.get('name'), p.get('type')])
        for k in ('scorer', 'player'):
            if e.get(k):
                pl.append([e[k].get('id'), e[k].get('name'), k])
        if pl:
            x['pl'] = pl
        if e.get('shot_type'):
            x['st'] = e['shot_type']
        events.append({k: v for k, v in x.items() if v is not None})
    st = tl.get('sport_event_status', {})
    return {'id': ev.get('id'), 'start': ev.get('start_time'), 'comps': comps, 'hs': st.get('home_score'), 'as': st.get('away_score'), 'ev': events}


def main():
    if not KEY:
        print('SPORTRADAR_KEY fehlt'); return
    OUT.mkdir(parents=True, exist_ok=True)
    info = get(f"seasons/{SR['season_id']}/info.json")
    comp = info['season']['competition_id']
    seasons = get(f'competitions/{comp}/seasons.json')['seasons']
    def norm(y):
        y = str(y or '')
        if '/' in y:
            a, b = y.split('/')[:2]
            return a[-2:] + '/' + b[-2:]
        return y
    print('Verfügbar:', ', '.join(sorted({norm(s.get('year')) for s in seasons})))
    for s in seasons:
        s['year'] = norm(s.get('year'))
    todo = [s for s in seasons if s['year'] in WANT]
    print('Saisons gefunden:', len(todo), 'von', len(WANT))
    cur = {}
    try:
        for s in sorted(todo, key=lambda s: s['year']):
            f = OUT / (s['year'].replace('/', '-') + '.json.gz')
            data = json.loads(gzip.decompress(f.read_bytes())) if f.exists() else {'season': s['id'], 'year': s['year'], 'matches': {}}
            cur = {'f': f, 'data': data}
            sums, start = [], 0
            while True:
                page = (get(f"seasons/{s['id']}/summaries.json", {'start': start, 'limit': 100}) or {}).get('summaries', [])
                sums += page
                if len(page) < 100: break
                start += 100
            ids = [x['sport_event']['id'] for x in sums if x.get('sport_event_status', {}).get('status') in ('closed', 'ended')]
            new = 0; empty = 0
            for i, eid in enumerate(ids):
                if eid in data['matches']:
                    continue
                if time.time() - T0 > BUDGET:
                    raise Stop('Zeitbudget')
                tl = get(f'sport_events/{eid}/timeline.json')
                c = compact(tl) if tl else {'id': eid, 'ev': []}
                if not c['ev']: empty += 1
                data['matches'][eid] = c; new += 1
                if new % 25 == 0:
                    f.write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode()))
            f.write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode()))
            print(f"{s['year']}: Spiele {len(ids)}, geladen {len(data['matches'])}, neu {new}, ohne Ereignisse {empty}")
    except Stop as e:
        print('Abbruch:', e)
        if cur:
            cur['f'].write_bytes(gzip.compress(json.dumps(cur['data'], separators=(',', ':')).encode()))
            print(cur['data']['year'] + ': bisher geladen', len(cur['data']['matches']))
    print('Abrufe:', CALLS)


if __name__ == '__main__':
    main()
