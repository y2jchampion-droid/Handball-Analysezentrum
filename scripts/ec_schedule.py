"""Europapokal-Termine (EHF Champions League, European League, EHF Cup) der HBL-Teams seit 2018 über Sportradar.

Schreibt site/data/ec-games.json: [{date, teams: [HBL-Team-IDs], competition}]. Wird für Ruhetage im Ergebnismodell genutzt.
"""
import json, os, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
lc = next(iter(cfg['leagues'].values())) if 'leagues' in cfg else {}
level = (lc.get('sportradar') or {}).get('access_level', 'trial')
BASE = f'https://api.sportradar.com/handball/{level}/v2/en'
H = {'x-api-key': os.environ['SPORTRADAR_KEY']}


def get(path):
    for i in range(4):
        r = requests.get(BASE + path, headers=H, timeout=60)
        if r.status_code == 429:
            time.sleep(3 + 3 * i); continue
        if r.status_code in (403, 404):
            print('nicht verfügbar:', path, r.status_code)
            time.sleep(1.2)
            return {}
        r.raise_for_status()
        time.sleep(1.2)
        return r.json()
    return {}


tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
sr2hbl = {sr: h for h, sr in (tl.get('teamMap') or {}).items()}
comps = [c for c in get('/competitions.json').get('competitions', [])
         if any(k in c.get('name', '') for k in ('EHF Champions League', 'EHF European League', 'EHF Cup', 'EHF European Cup'))
         and c.get('gender', 'men') == 'men' and 'Women' not in c.get('name', '')]
print('Wettbewerbe:', [(c['id'], c['name']) for c in comps])
out = []
for c in comps:
    for s in get(f'/competitions/{c["id"]}/seasons.json').get('seasons', []):
        if (s.get('year') or s.get('name', ''))[:2] < '18' and not any(y in s.get('name', '') for y in ('2018', '2019', '202')):
            continue
        items, start = [], 0
        while True:
            page = get(f'/seasons/{s["id"]}/summaries.json?start={start}&limit=100').get('summaries', [])
            items += page
            if len(page) < 100:
                break
            start += 100
        n = 0
        for item in items:
            ev = item.get('sport_event', item)
            teams = [sr2hbl.get(x['id']) for x in ev.get('competitors', []) if sr2hbl.get(x['id'])]
            if teams and ev.get('start_time'):
                out.append({'date': ev['start_time'][:19], 'teams': teams, 'competition': c['name']})
                n += 1
        print(c['name'], s.get('name'), 'Spiele mit HBL-Teams:', n)
out.sort(key=lambda x: x['date'])
(DATA / 'ec-games.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
print('gesamt', len(out))
