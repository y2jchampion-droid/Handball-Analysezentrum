"""Rücktest: Prognosemodell gegen Pinnacle-Schlussquoten (nur intern).

    DATA_DIR=site/data python3 scripts/model_vs_market.py --out _intern

Modellwerte stammen aus dem zeitlich sauberen Rücktest des Originalmodells (jedes Spiel nur mit früheren Spielen trainiert),
inklusive Torsummen-Abgleich mit den bis dahin bekannten Teamdurchschnitten. Verglichen werden Sieg (ohne Remis),
Torsumme und Handicap jeweils an der Pinnacle-Hauptlinie. Ausgabe im Protokoll nur als Zusammenfassung;
die Einzelzeilen landen in odds/modell_vs_pinnacle.csv im privaten Repo.
"""
import argparse
import csv
import json
import math
import os
import statistics as st
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault('DATA_DIR', str(ROOT / 'site' / 'data'))
DATA = Path(os.environ['DATA_DIR'])


def oos_predictions():
    src = (ROOT / 'scripts' / 'train_model.py').read_text(encoding='utf-8')
    g = {'__name__': 'oos', '__file__': str(ROOT / 'scripts' / 'train_model.py')}
    exec(src.split('candidates={};tune_predictions={}')[0], g)
    alpha = json.loads((DATA / 'predictions.json').read_text(encoding='utf-8')).get('regularization', 400)
    out = {}
    for i in range(g['WARM'], len(g['GAMES'])):
        idx = g['past_indices'](g['GAMES'][i])
        m = g['Model'](g['X'][idx], g['Y'][idx], alpha)
        out[g['GAMES'][i]['spiel_id']] = [float(m.predict(g['X'][2 * i])), float(m.predict(g['X'][2 * i + 1]))]
    return out


def calibrate_totals(preds, matches):
    games = sorted([m for m in matches if m.get('status') == 'CONFIRMED' and m.get('heimtore') is not None], key=lambda m: m['anwurf_utc'])
    out = {}
    for m in games:
        if m['spiel_id'] not in preds:
            continue
        prev = [x for x in games if x['anwurf_utc'] < m['anwurf_utc']]
        lg = st.mean(x['heimtore'] + x['auswaertstore'] for x in prev)
        def tav(t):
            v = [x['heimtore'] + x['auswaertstore'] for x in prev if t in (x['homeId'], x['awayId'])]
            return (sum(v) + lg * 4) / (len(v) + 4)
        h, a = preds[m['spiel_id']]
        delta = 0.5 * ((tav(m['homeId']) + tav(m['awayId'])) / 2 - (h + a)) / 2
        out[m['spiel_id']] = [h + delta, a + delta]
    return out


def sim(mean, noise):
    c = [min(55, max(8, mean[0])), min(55, max(8, mean[1]))]
    return np.array([(max(0, math.floor(c[0] + x + .5)), max(0, math.floor(c[1] + y + .5))) for x, y in noise])


def nv(a, b):
    pa, pb = 1 / a, 1 / b
    return pa / (pa + pb)


def main_line(d):
    items = [(float(k), v) for k, v in d.items()]
    return min(items, key=lambda kv: abs(kv[1][0] - kv[1][1])) if items else (None, None)


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def run(out):
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    noise = json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))['noiseSamples']
    closing = json.loads((out / 'odds' / 'pinnacle_closing.json').read_text(encoding='utf-8'))
    sr2hbl_team = {sr: h for h, sr in (tl.get('teamMap') or {}).items()}
    matches = main['matches']
    by_key = {}
    for m in matches:
        by_key.setdefault((m['homeId'], m['awayId']), []).append(m)

    preds = calibrate_totals(oos_predictions(), matches)
    rows = []
    for sr, c in closing.items():
        p = DATA / 'match-reports' / f'{sr.rsplit(":", 1)[-1]}.json'
        if not p.exists():
            continue
        rep = json.loads(p.read_text(encoding='utf-8'))
        comps = {x['qualifier']: x['id'] for x in rep['sport_event']['competitors']}
        h, a = sr2hbl_team.get(comps.get('home')), sr2hbl_team.get(comps.get('away'))
        cand = [m for m in by_key.get((h, a), []) if m.get('anwurf_utc') and abs((datetime.fromisoformat(m['anwurf_utc'][:19]) - datetime.fromisoformat(rep['sport_event']['start_time'][:19])).total_seconds()) < 86400 * 2]
        if not cand or cand[0]['spiel_id'] not in preds or cand[0].get('heimtore') is None:
            continue
        m = cand[0]
        hs, as_ = m['heimtore'], m['auswaertstore']
        S = sim(preds[m['spiel_id']], noise)
        diff, tot = S[:, 0] - S[:, 1], S.sum(1)
        row = {'spiel': sr, 'heim': c['home'], 'gast': c['away'], 'ergebnis': f'{hs}:{as_}', 'modell_tore': round(sum(preds[m['spiel_id']]), 1)}
        if c.get('winner') and hs != as_:
            pm = (diff > 0).mean() / ((diff > 0).mean() + (diff < 0).mean())
            row.update({'sieg_quote_heim': c['winner'][0], 'sieg_quote_gast': c['winner'][1], 'sieg_p_modell': pm,
                        'sieg_p_markt': nv(*c['winner']), 'sieg_heim': int(hs > as_)})
        L, q = main_line(c.get('totals') or {})
        if L is not None and hs + as_ != L:
            po, pu = (tot > L).mean(), (tot < L).mean()
            row.update({'tore_linie': L, 'tore_quote_ueber': q[0], 'tore_quote_unter': q[1], 'tore_p_modell': po / (po + pu),
                        'tore_p_markt': nv(*q), 'tore_ueber': int(hs + as_ > L)})
        L, q = main_line(c.get('spreads') or {})
        if L is not None and hs - as_ + L != 0:
            ph, pa = (diff + L > 0).mean(), (diff + L < 0).mean()
            row.update({'hc_linie_heim': L, 'hc_quote_heim': q[0], 'hc_quote_gast': q[1], 'hc_p_modell': ph / (ph + pa),
                        'hc_p_markt': nv(*q), 'hc_heim': int(hs - as_ + L > 0)})
        rows.append(row)

    print(f'Spiele mit Modell-Rücktest und Pinnacle-Schlussquoten: {len(rows)}')
    for key, label in (('sieg', 'Sieg (ohne Remis)'), ('tore', 'Torsumme (Hauptlinie)'), ('hc', 'Handicap (Hauptlinie)')):
        rs = [r for r in rows if f'{key}_p_modell' in r]
        if not rs:
            continue
        y = {'sieg': 'sieg_heim', 'tore': 'tore_ueber', 'hc': 'hc_heim'}[key]
        res = {}
        for name, f in (('Modell', lambda r: r[f'{key}_p_modell']), ('Pinnacle', lambda r: r[f'{key}_p_markt']),
                        ('50/50-Mischung', lambda r: (r[f'{key}_p_modell'] + r[f'{key}_p_markt']) / 2)):
            res[name] = (st.mean(brier(f(r), r[y]) for r in rs), st.mean(logloss(f(r), r[y]) for r in rs))
        print(f'\n{label}: {len(rs)} Spiele')
        for name, (b, l) in res.items():
            print(f'  {name:15s} Brier {b:.4f}  Log-Loss {l:.4f}')
        gap = st.mean(abs(r[f'{key}_p_modell'] - r[f'{key}_p_markt']) for r in rs)
        print(f'  Ø Abstand Modell–Pinnacle: {100 * gap:.1f} Prozentpunkte')
        qa, qb = {'sieg': ('sieg_quote_heim', 'sieg_quote_gast'), 'tore': ('tore_quote_ueber', 'tore_quote_unter'),
                  'hc': ('hc_quote_heim', 'hc_quote_gast')}[key]
        for thr in (0.0, 0.05, 0.10):
            n = profit = 0.0
            for r in rs:
                p = r[f'{key}_p_modell']
                for side_p, odds, win in ((p, r[qa], r[y] == 1), (1 - p, r[qb], r[y] == 0)):
                    if side_p * odds - 1 > thr:
                        n += 1
                        profit += (odds - 1) if win else -1
            if n:
                print(f'  Wetten bei Modell-EV > {int(thr * 100)} % zur Pinnacle-Schlussquote: {int(n)} Wetten, Rendite {100 * profit / n:+.1f} %')
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / 'odds' / 'modell_vs_pinnacle.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter=';')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    run(Path(ap.parse_args().out))
