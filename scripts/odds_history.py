"""Pinnacle-Schlussquoten früherer HBL-Spiele über OddsPapi holen (nur intern, Ausgabe ins private Repo).

    ODDSPAPI_KEY=… python3 scripts/odds_history.py --out _intern [--max 160]

Legt je Spiel den Quotenverlauf ab (odds/history/<sr-id>.json, nur einmal abgerufen) und baut daraus
odds/pinnacle_closing.json: letzter Stand vor Anwurf je Markt (Sieg, Torsumme, Handicap).
"""
import argparse
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
BASE = 'https://api.oddspapi.io/v4'
SPORT, TOURNAMENT = 22, 149
SEASON_START = date(2026, 8, 20)


class Budget(Exception):
    pass


def make_get(key, limit):
    used = {'n': 0}

    def get(path, **params):
        if used['n'] >= limit:
            raise Budget()
        used['n'] += 1
        for attempt in range(3):
            r = requests.get(BASE + path, params={'apiKey': key, **params}, timeout=60)
            if r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After', '5')) + 1)
                continue
            r.raise_for_status()
            return r.json()
        raise Budget()
    return get, used


def parse(ts):
    return datetime.fromisoformat(ts.replace('Z', '+00:00'))


def closing_lines(hist, start, markets):
    """Letzter aktiver Preis je Ausgang vor Anwurf, gruppiert nach Markttyp."""
    pin = ((hist or {}).get('bookmakers') or {}).get('pinnacle') or {}
    out = {'winner': None, 'totals': {}, 'spreads': {}}
    for mid, m in (pin.get('markets') or {}).items():
        meta = markets.get(str(mid))
        if not meta or meta.get('period') not in ('result', 'fulltime'):
            continue
        prices = {}
        for oid, o in (m.get('outcomes') or {}).items():
            snaps = [s for s in ((o.get('players') or {}).get('0') or []) if s.get('price') and parse(s['createdAt']) <= start]
            if snaps:
                prices[str(oid)] = snaps[-1]['price']
        names = {str(x['outcomeId']): x['outcomeName'] for x in meta.get('outcomes', [])}
        by = {names.get(k): v for k, v in prices.items()}
        if meta.get('marketType') == 'moneyline' and by.get('1') and by.get('2'):
            out['winner'] = [by['1'], by['2']]
        elif meta.get('marketType') == 'totals' and by.get('Over') and by.get('Under'):
            out['totals'][str(meta['handicap'])] = [by['Over'], by['Under']]
        elif meta.get('marketType') == 'spreads' and by.get('1') and by.get('2'):
            out['spreads'][str(meta['handicap'])] = [by['1'], by['2']]
    return out


def run(out, limit):
    key = os.environ.get('ODDSPAPI_KEY')
    if not key:
        sys.exit('ODDSPAPI_KEY fehlt')
    get, used = make_get(key, limit)
    base = out / 'odds'
    hist_dir = base / 'history'
    hist_dir.mkdir(parents=True, exist_ok=True)
    mpath = base / 'oddspapi_markets.json'
    try:
        if not mpath.exists():
            ms = get('/markets', sportId=SPORT)
            ms = ms if isinstance(ms, list) else ms.get('data', [])
            mpath.write_text(json.dumps({str(m['marketId']): m for m in ms if m.get('marketType') in ('moneyline', 'totals', 'spreads')}), encoding='utf-8')
        markets = json.loads(mpath.read_text(encoding='utf-8'))

        fpath = base / 'oddspapi_fixtures.json'
        fixtures = json.loads(fpath.read_text(encoding='utf-8')) if fpath.exists() else {}
        today = datetime.now(timezone.utc).date()
        d = SEASON_START
        while d <= today:
            to = min(d + timedelta(days=9), today)
            key_ = f'{d}_{to}'
            if key_ not in fixtures.get('_windows', []) or to >= today - timedelta(days=1):
                lst = get('/fixtures', sportId=SPORT, **{'from': str(d), 'to': str(to)})
                lst = lst if isinstance(lst, list) else lst.get('data', [])
                for f in lst:
                    if f.get('tournamentId') == TOURNAMENT and f.get('statusName') == 'Finished':
                        sr = (f.get('externalProviders') or {}).get('betradarId')
                        if sr:
                            fixtures[f'sr:sport_event:{sr}'] = {k: f.get(k) for k in ('fixtureId', 'startTime', 'trueStartTime', 'participant1Name', 'participant2Name')}
                if to < today - timedelta(days=1):
                    fixtures.setdefault('_windows', []).append(key_)
            d = to + timedelta(days=1)
        fpath.write_text(json.dumps(fixtures, ensure_ascii=False, indent=1), encoding='utf-8')

        for sr, f in sorted((k, v) for k, v in fixtures.items() if not k.startswith('_')):
            p = hist_dir / f'{sr.rsplit(":", 1)[-1]}.json'
            if p.exists():
                continue
            h = get('/historical-odds', fixtureId=f['fixtureId'], bookmakers='pinnacle')
            p.write_text(json.dumps(h), encoding='utf-8')
    except Budget:
        print(f'Abfragegrenze für diesen Lauf erreicht ({limit}); der nächste Lauf macht weiter.')

    fixtures = json.loads((base / 'oddspapi_fixtures.json').read_text(encoding='utf-8')) if (base / 'oddspapi_fixtures.json').exists() else {}
    markets = json.loads(mpath.read_text(encoding='utf-8'))
    closing = {}
    for sr, f in fixtures.items():
        if sr.startswith('_'):
            continue
        p = hist_dir / f'{sr.rsplit(":", 1)[-1]}.json'
        if not p.exists():
            continue
        start = parse(f.get('trueStartTime') or f['startTime'])
        closing[sr] = {'start': f['startTime'], 'home': f['participant1Name'], 'away': f['participant2Name'],
                       **closing_lines(json.loads(p.read_text(encoding='utf-8')), start, markets)}
    (base / 'pinnacle_closing.json').write_text(json.dumps(closing, ensure_ascii=False, indent=1), encoding='utf-8')
    have = sum(1 for c in closing.values() if c['winner'] or c['totals'])
    print(f'Abfragen in diesem Lauf: {used["n"]}; Spiele mit OddsPapi-ID: {len([k for k in fixtures if not k.startswith("_")])}; '
          f'mit Pinnacle-Schlussquoten: {have}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--max', type=int, default=160)
    a = ap.parse_args()
    run(Path(a.out), a.max)
