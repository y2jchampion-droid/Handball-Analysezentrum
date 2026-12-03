"""Pinnacle-Linien (über PinnOdds) abrufen und mit dem Prognosemodell vergleichen.

Nur für die interne Auswertung: Die Ausgabe wird in ein privates Repository geschrieben, nicht auf die Seite.

    PINNACLE_KEY=… python3 scripts/odds_pinnacle.py --out <Ordner des privaten Repos>

Schreibt:
  odds/snapshots/<UTC-Zeit>.json   alle HBL-Spiele mit Pinnacle-Linien und Modellwerten zum Abrufzeitpunkt
  odds/closing.json                je Spiel der letzte Abruf vor Anpfiff (Schlusslinie), ergänzt um das Ergebnis
  odds/vergleich.csv               eine Zeile je Spiel: Modell vs. Pinnacle (Torsumme, Handicap, Sieg) und Ausgang
"""
import argparse
import csv
import json
import math
import os
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
BASE = 'https://pinnodds.com'
SPORT_HANDBALL = 15
LEAGUE = 'Germany - Bundesliga'


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    for w in ('sg ', 'tsv ', 'vfl ', 'hc ', 'hsg ', 'tbv ', 'thsv ', 'mt ', 'sc ', 'tvb ', 'hbw ', 'bbm ', 'frisch auf! ', 'frisch auf ', 'handball club ', 'thw ', '!'):
        s = s.replace(w, ' ')
    return set(t for t in s.replace('-', ' ').split() if len(t) > 2)


def match_team(name, teams):
    n = norm(name)
    best = max(teams.items(), key=lambda kv: len(n & norm(kv[1])))
    return best[0] if n & norm(best[1]) else None


def fetch(key):
    r = requests.get(f'{BASE}/kit/v1/prematch/fixtures', headers={'x-portal-apikey': key},
                     params={'sport_id': SPORT_HANDBALL}, timeout=30)
    r.raise_for_status()
    return [e for e in r.json().get('events', []) if e.get('league_name') == LEAGUE]


def no_vig(a, b):
    if not a or not b:
        return None, None
    pa, pb = 1 / a, 1 / b
    return pa / (pa + pb), pb / (pa + pb)


def sim(mean, noise):
    c = [min(55, max(8, mean[0])), min(55, max(8, mean[1]))]
    return [(max(0, math.floor(c[0] + x + .5)), max(0, math.floor(c[1] + y + .5))) for x, y in noise]


def model_probs(scores, totals, spreads):
    n = len(scores)
    out = {'1x2': [sum(h > a for h, a in scores) / n, sum(h == a for h, a in scores) / n, sum(h < a for h, a in scores) / n],
           'totals': {}, 'spreads': {}}
    for k in totals:
        L = float(k)
        over = sum(h + a > L for h, a in scores) / n
        push = sum(h + a == L for h, a in scores) / n
        out['totals'][k] = {'over': over, 'under': 1 - over - push, 'push': push}
    for k in spreads:  # Handicap aus Sicht des Heimteams
        L = float(k)
        win = sum(h - a + L > 0 for h, a in scores) / n
        push = sum(h - a + L == 0 for h, a in scores) / n
        out['spreads'][k] = {'home': win, 'away': 1 - win - push, 'push': push}
    return out


def ev(p, push, odds):
    """Erwartungswert je eingesetzter Einheit (Push = Einsatz zurück)."""
    return p * odds + push - 1 if odds else None


def main_line(d, a='over', b='under'):
    """Hauptlinie = Linie mit den ausgeglichensten Quoten."""
    items = [(k, v) for k, v in (d or {}).items() if v.get(a) and v.get(b)]
    return min(items, key=lambda kv: abs(kv[1][a] - kv[1][b])) if items else (None, None)


def run(out):
    key = os.environ.get('PINNACLE_KEY')
    if not key:
        sys.exit('PINNACLE_KEY fehlt')
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    pred = json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))
    teams = {t['id']: t['name'] for t in main['teams']}
    fixtures = {(f['home'], f['away']): f for f in pred.get('fixtures', [])}
    now = datetime.now(timezone.utc)
    games = []
    for e in fetch(key):
        h, a = match_team(e.get('home'), teams), match_team(e.get('away'), teams)
        f = fixtures.get((h, a))
        p0 = (e.get('periods') or {}).get('num_0') or {}
        row = {'event_id': e.get('event_id'), 'starts': e.get('starts'), 'home_pinnacle': e.get('home'), 'away_pinnacle': e.get('away'),
               'home': h, 'away': a, 'fixture': f.get('id') if f else None,
               'pinnacle': {'money_line': p0.get('money_line'), 'spreads': p0.get('spreads'), 'totals': p0.get('totals')}}
        if f:
            scores = sim(f['mean'], pred['noiseSamples'])
            row['model'] = {'mean': f['mean'], 'total': sum(f['mean']),
                            **model_probs(scores, (p0.get('totals') or {}).keys(), (p0.get('spreads') or {}).keys())}
        games.append(row)
    stamp = now.strftime('%Y-%m-%dT%H%MZ')
    snap_dir = out / 'odds' / 'snapshots'
    snap_dir.mkdir(parents=True, exist_ok=True)
    (snap_dir / f'{stamp}.json').write_text(json.dumps({'fetchedAt': now.isoformat(), 'games': games}, ensure_ascii=False, indent=1), encoding='utf-8')

    # Schlusslinie: letzter Abruf vor Anpfiff je Spiel
    cpath = out / 'odds' / 'closing.json'
    closing = json.loads(cpath.read_text(encoding='utf-8')) if cpath.exists() else {}
    for g in games:
        if g['fixture'] and g['starts'] and datetime.fromisoformat(g['starts'].replace('Z', '+00:00')) > now:
            closing[g['fixture']] = {**g, 'fetchedAt': now.isoformat()}
    results = {m['spiel_id']: (m.get('heimtore'), m.get('auswaertstore')) for m in main['matches'] if m.get('status') == 'CONFIRMED'}
    for fid, g in closing.items():
        if fid in results and results[fid][0] is not None:
            g['result'] = list(results[fid])
    cpath.write_text(json.dumps(closing, ensure_ascii=False, indent=1), encoding='utf-8')

    # Vergleichstabelle
    rows = []
    for fid, g in sorted(closing.items(), key=lambda kv: kv[1].get('starts') or ''):
        m = g.get('model') or {}
        pin = g['pinnacle']
        tk, tv = main_line(pin.get('totals'))
        sk, sv = main_line(pin.get('spreads'), 'home', 'away')
        ml = pin.get('money_line') or {}
        res = g.get('result')
        r = {'anpfiff': g.get('starts'), 'heim': teams.get(g['home'], g['home_pinnacle']), 'gast': teams.get(g['away'], g['away_pinnacle']),
             'modell_tore': round(m.get('total', 0), 1) if m else '', 'pin_linie': tk or '',
             'pin_ueber': tv.get('over') if tv else '', 'pin_unter': tv.get('under') if tv else ''}
        if tv and m.get('totals', {}).get(tk):
            mp = m['totals'][tk]
            nv = no_vig(tv['over'], tv['under'])
            r.update({'pin_p_ueber': round(nv[0], 3), 'modell_p_ueber': round(mp['over'], 3), 'modell_p_unter': round(mp['under'], 3),
                      'ev_ueber': round(ev(mp['over'], mp['push'], tv['over']), 3), 'ev_unter': round(ev(mp['under'], mp['push'], tv['under']), 3)})
        if sv and m.get('spreads', {}).get(sk):
            mp = m['spreads'][sk]
            r.update({'pin_handicap_heim': sk, 'pin_hc_heim': sv.get('home'), 'pin_hc_gast': sv.get('away'),
                      'modell_p_hc_heim': round(mp['home'], 3), 'ev_hc_heim': round(ev(mp['home'], mp['push'], sv['home']), 3),
                      'ev_hc_gast': round(ev(mp['away'], mp['push'], sv['away']), 3)})
        if ml.get('home') and ml.get('away') and m.get('1x2'):
            nv = no_vig(ml['home'], ml['away'])
            r.update({'pin_sieg_heim': ml['home'], 'pin_sieg_gast': ml['away'], 'pin_p_heim': round(nv[0], 3),
                      'modell_p_heim': round(m['1x2'][0] / (m['1x2'][0] + m['1x2'][2]), 3)})
        if res:
            hs, as_ = res
            r.update({'ergebnis': f'{hs}:{as_}', 'tore': hs + as_})
            if tk:
                r['ueber_traf'] = 'ja' if hs + as_ > float(tk) else ('push' if hs + as_ == float(tk) else 'nein')
            if sk:
                d = hs - as_ + float(sk)
                r['hc_heim_traf'] = 'ja' if d > 0 else ('push' if d == 0 else 'nein')
        rows.append(r)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / 'odds' / 'vergleich.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter=';')
        w.writeheader()
        w.writerows(rows)
    print(f'{len(games)} HBL-Spiele bei Pinnacle, {sum(1 for g in games if g["fixture"])} zugeordnet, {len(closing)} in der Vergleichsliste')
    unmatched = [f'{g["home_pinnacle"]} – {g["away_pinnacle"]}' for g in games if not g['fixture']]
    if unmatched:
        print('Nicht zugeordnet:', unmatched)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    run(Path(ap.parse_args().out))
