"""Historische HBL-Spielberichte (Sportradar-Embed der HBL-Seite): Spielverlauf und Spielerstatistik je Spiel.

Aufruf:  python scripts/hist_embed.py probe <spiel_id>      -> data/hist-embed/probe/*.json (roh)
         python scripts/hist_embed.py load 2018-19,2019-20   -> data/hist-embed/<saison>.json.gz (kompakt)
Fortsetzbar; im Log nur Zählwerte.
"""
import gzip, json, os, re, sys, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'hist-embed'
EP = 'https://embed-api.eui.connect.sportradar.com/v1/embed/248/fixture_detail'
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum; Archiv)'
BUDGET = float(os.environ.get('BUDGET_MIN', '320')) * 60; T0 = time.time()


def get(fid, sub=None):
    for a in range(4):
        try:
            r = S.get(EP, params={'fixtureId': fid, **({'sub': sub} if sub else {})}, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 + 4 * a)
    return None


def secs(clock, before):
    m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', clock or '')
    return None if not m else int(before or 0) * 60 + int(m[1] or 0) * 3600 + int(m[2] or 0) * 60 + int(m[3] or 0)


def compact(det, pbp):
    d = (det or {}).get('data') or {}
    fx = d.get('fixture') or {}
    comps = fx.get('competitors') or []
    home = next((c for c in comps if c.get('isHome')), {}); away = next((c for c in comps if not c.get('isHome')), {})
    out = {'home': home.get('entityId'), 'away': away.get('entityId'), 'hs': home.get('score'), 'as': away.get('score'), 'players': {}, 'ev': []}
    for mode in ('base', 'advanced'):
        for side in ('home', 'away'):
            for g in (((d.get('statistics') or {}).get('data') or {}).get(mode) or {}).get(side, {}).get('persons') or []:
                for r in g.get('rows') or []:
                    if not r.get('personId'):
                        continue
                    p = out['players'].setdefault(r['personId'], {'n': r.get('personName'), 's': side, 'g': g.get('label'), 'st': {}})
                    p['st'].update({k: v for k, v in (r.get('statistics') or {}).items() if v is not None})
    pd = ((pbp or {}).get('data') or {}).get('periodData') or []
    for per in pd:
        for e in per.get('events') or []:
            sc = e.get('scores') or {}
            out['ev'].append({k: v for k, v in {'t': secs(e.get('clock'), per.get('elapsedMinutesBeforePeriod')), 'per': per.get('periodId'),
                              'team': e.get('entityId'), 'pid': e.get('personId'), 'n': e.get('name'), 'd': e.get('desc'),
                              'type': e.get('eventType'), 'sub': e.get('eventSubType'), 'ok': e.get('success'),
                              'h': sc.get(out['home']), 'a': sc.get(out['away'])}.items() if v is not None})
    return out


def main():
    mode = sys.argv[1]
    if mode == 'probe':
        fid = sys.argv[2]; (OUT / 'probe').mkdir(parents=True, exist_ok=True)
        for sub in (None, 'pbp'):
            j = get(fid, sub)
            (OUT / 'probe' / f"{fid}{'_' + sub if sub else ''}.json").write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding='utf-8')
            print('probe', sub or 'detail', 'ok' if j else 'leer')
        return
    for season in sys.argv[2].split(','):
        hf = ROOT / 'site' / 'data' / 'history' / f'{season}.json'
        if hf.exists():
            h = json.loads(hf.read_text(encoding='utf-8'))
        else:  # laufende Saison: beendete Spiele aus main.json
            mm = json.loads((ROOT / 'site' / 'data' / 'main.json').read_text(encoding='utf-8'))
            h = {'matches': [x for x in mm['matches'] if x.get('status') == 'CONFIRMED']}
        f = OUT / f'{season}.json.gz'; OUT.mkdir(parents=True, exist_ok=True)
        data = json.loads(gzip.decompress(f.read_bytes())) if f.exists() else {}
        new = empty = 0
        for m in h['matches']:
            fid = m['spiel_id']
            if fid in data:
                continue
            if time.time() - T0 > BUDGET:
                break
            det = get(fid); time.sleep(0.5); pbp = get(fid, 'pbp'); time.sleep(0.5)
            c = compact(det, pbp); data[fid] = c; new += 1
            if not c['ev']:
                empty += 1
            if new % 30 == 0:
                f.write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode()))
        f.write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode()))
        withhpi = sum(1 for v in data.values() if any('handballPerformanceIndex' in p['st'] for p in v['players'].values()))
        print(f'{season}: Spiele {len(h["matches"])}, geladen {len(data)}, neu {new}, ohne Verlauf {empty}, mit HPI {withhpi}')


if __name__ == '__main__':
    main()
