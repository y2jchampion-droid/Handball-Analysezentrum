"""Prüft, welche Sportradar-Daten für EHF Champions League und European League (Männer, aktuelle Saison) verfügbar sind.

Gibt nur Strukturen und Zählwerte aus (Endpunkte, Felder, Ereignistypen), keine Rohdaten.
"""
import json, os, time
from collections import Counter
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
level = next(iter(cfg['leagues'].values()))['sportradar']['access_level']
BASE = f'https://api.sportradar.com/handball/{level}/v2/en'
H = {'x-api-key': os.environ['SPORTRADAR_KEY']}


def get(path):
    for i in range(4):
        r = requests.get(BASE + path, headers=H, timeout=60)
        time.sleep(1.3)
        if r.status_code == 429:
            time.sleep(3 + 3 * i); continue
        if r.status_code != 200:
            print(f'  {path.split("?")[0]} -> HTTP {r.status_code}')
            return None
        return r.json()
    return None


def keys(d, depth=0, pre=''):
    out = []
    if isinstance(d, dict):
        for k, v in d.items():
            out.append(pre + k)
            if depth < 2:
                out += keys(v[0] if isinstance(v, list) and v else v, depth + 1, pre + k + '.')
    return out


comps = [c for c in (get('/competitions.json') or {}).get('competitions', [])
         if any(k in c.get('name', '') for k in ('EHF Champions League', 'EHF European League'))
         and 'Women' not in c.get('name', '') and c.get('gender', 'men') == 'men']
print('Wettbewerbe:', [(c['id'], c['name']) for c in comps])
for c in comps:
    print('\n=====', c['name'], c['id'])
    seasons = (get(f'/competitions/{c["id"]}/seasons.json') or {}).get('seasons', [])
    seasons.sort(key=lambda s: s.get('start_date', ''))
    print('Saisons gesamt:', len(seasons), '· letzte:', [(s['id'], s['name'], s.get('start_date'), s.get('end_date')) for s in seasons[-2:]])
    s = seasons[-1]
    info = get(f'/seasons/{s["id"]}/info.json')
    if info:
        print('info-Felder:', sorted(set(keys(info)))[:40])
        st = info.get('stages') or (info.get('season') or {}).get('stages') or []
        print('Stages:', [(x.get('phase'), x.get('type'), len(x.get('groups', []))) for x in st])
    comp = get(f'/seasons/{s["id"]}/competitors.json')
    if comp:
        cs = comp.get('season_competitors') or comp.get('competitors') or []
        print('Teams:', len(cs), '· deutsche:', [x['name'] for x in cs if x.get('country_code') == 'DEU' or x.get('country') == 'Germany'])
    stand = get(f'/seasons/{s["id"]}/standings.json')
    if stand:
        sts = stand.get('standings', [])
        print('Standings-Typen:', [x.get('type') for x in sts], '· Gruppen:', sum(len(x.get('groups', [])) for x in sts[:1]))
        g0 = ((sts[0].get('groups') or [{}])[0].get('standings') or [{}])[0] if sts else {}
        print('Tabellenzeile-Felder:', sorted(g0.keys()))
    items, start = [], 0
    while True:
        page = (get(f'/seasons/{s["id"]}/summaries.json?start={start}&limit=100') or {}).get('summaries', [])
        items += page
        if len(page) < 100:
            break
        start += 100
    stat = Counter(i.get('sport_event_status', {}).get('status') for i in items)
    print('Spiele:', len(items), dict(stat))
    closed = [i for i in items if i.get('sport_event_status', {}).get('status') == 'closed']
    if closed:
        sm = closed[-1]
        print('summary-Felder:', sorted(set(keys(sm)))[:60])
        stt = sm.get('statistics') or {}
        tms = stt.get('totals', {}).get('competitors', []) or stt.get('competitors', [])
        if tms:
            print('Team-Statistik-Felder:', sorted((tms[0].get('statistics') or {}).keys()))
            pl = tms[0].get('players') or []
            print('Spieler mit Statistik:', len(pl), '· Felder:', sorted((pl[0].get('statistics') or {}).keys()) if pl else '-')
        cov = sm.get('sport_event', {}).get('coverage') or {}
        print('coverage:', json.dumps(cov)[:300])
        cov_n = Counter(json.dumps((i.get('sport_event', {}).get('coverage') or {}).get('sport_event_properties', {}), sort_keys=True) for i in closed)
        print('Coverage-Varianten über alle Spiele:', [(k[:200], v) for k, v in cov_n.most_common(3)])
        tl = get(f'/sport_events/{sm["sport_event"]["id"]}/timeline.json')
        if tl:
            ev = tl.get('timeline', [])
            print('Timeline-Ereignisse:', len(ev), dict(Counter(e['type'] for e in ev).most_common(25)))
            shots = [e for e in ev if e['type'] in ('score_change', 'shot_off_target', 'shot_saved', 'shot_blocked')]
            print('mit shot_type:', sum(1 for e in shots if e.get('shot_type')), '/', len(shots), '· mit zone:', sum(1 for e in shots if e.get('zone')), '· mit Spieler:', sum(1 for e in shots if e.get('players') or e.get('scorer')))
        ok = 0
        for i in closed[:-11:-1]:
            t = get(f'/sport_events/{i["sport_event"]["id"]}/timeline.json')
            ok += bool(t and len(t.get('timeline', [])) > 50)
        print('Timelines mit >50 Ereignissen (letzte 10 Spiele):', ok)
    for p in ('leaders.json', 'probabilities.json', 'lineups.json'):
        r = get(f'/seasons/{s["id"]}/{p}')
        print(p, '->', 'ok' if r else 'nicht verfügbar', (sorted(r.keys()) if r else ''))
