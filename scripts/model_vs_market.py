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
            v = [min(lg + 10, max(lg - 10, x['heimtore'] + x['auswaertstore'])) for x in prev if t in (x['homeId'], x['awayId'])]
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


def run(out, noise_override=None, label=''):
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    noise = noise_override if noise_override is not None else json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))['noiseSamples']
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

    print(f'\n##### {label or "Standard"} #####')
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
    if label:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(out / 'odds' / 'modell_vs_pinnacle.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter=';')
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__' and not os.environ.get('DIAGNOSE') and not os.environ.get('NOISE_TEST') and not os.environ.get('RESULTS_TEST') and not os.environ.get('TOTALS_TEST'):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    run(Path(ap.parse_args().out))


# ---------------------------------------------------------------- Diagnose
def _logit(p):
    p = min(max(p, 1e-3), 1 - 1e-3)
    return math.log(p / (1 - p))


def _fit_logistic(xs, ys, iters=200):
    """Logistische Regression y ~ a + b·x (Newton), gibt (a, b) zurück."""
    X = np.column_stack([np.ones(len(xs)), np.array(xs)])
    y = np.array(ys, float)
    w = np.zeros(2)
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(2)
        w -= np.linalg.solve(H, X.T @ (p - y))
    return w


def _roi(items):
    n = len(items)
    return (n, 100 * sum(items) / n) if n else (0, 0.0)


def diagnose(out):
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    noise = np.array(json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))['noiseSamples'])
    closing = json.loads((out / 'odds' / 'pinnacle_closing.json').read_text(encoding='utf-8'))
    sr2hbl_team = {sr: h for h, sr in (tl.get('teamMap') or {}).items()}
    by_key = {}
    for m in main['matches']:
        by_key.setdefault((m['homeId'], m['awayId']), []).append(m)
    raw = oos_predictions()
    cal = calibrate_totals(raw, main['matches'])
    G = []
    for sr, c in closing.items():
        p = DATA / 'match-reports' / f'{sr.rsplit(":", 1)[-1]}.json'
        if not p.exists():
            continue
        rep = json.loads(p.read_text(encoding='utf-8'))
        comps = {x['qualifier']: x['id'] for x in rep['sport_event']['competitors']}
        key = (sr2hbl_team.get(comps.get('home')), sr2hbl_team.get(comps.get('away')))
        cand = [m for m in by_key.get(key, []) if m.get('anwurf_utc') and abs((datetime.fromisoformat(m['anwurf_utc'][:19]) - datetime.fromisoformat(rep['sport_event']['start_time'][:19])).total_seconds()) < 172800]
        if cand and cand[0]['spiel_id'] in cal and cand[0].get('heimtore') is not None:
            G.append((cand[0], c))
    G.sort(key=lambda x: x[0]['anwurf_utc'])
    print(f'\n=========== DIAGNOSE ({len(G)} Spiele) ===========')

    # B) Streuung: Rücktest-Fehler gegen die Streuung der Simulation
    em = [ (m['heimtore'] - m['auswaertstore']) - (raw[m['spiel_id']][0] - raw[m['spiel_id']][1]) for m, _ in G]
    et = [ (m['heimtore'] + m['auswaertstore']) - sum(cal[m['spiel_id']]) for m, _ in G]
    print('\n[Streuung]')
    print(f'  Tordifferenz: Rücktest-Fehler SD {np.std(em):.2f}  |  Simulation SD {np.std(noise[:,0]-noise[:,1]):.2f}  |  Ø Fehler {np.mean(em):+.2f}')
    print(f'  Torsumme:     Rücktest-Fehler SD {np.std(et):.2f}  |  Simulation SD {np.std(noise[:,0]+noise[:,1]):.2f}  |  Ø Fehler {np.mean(et):+.2f}')

    # A) Richtung bei Sieg und Handicap
    print('\n[Sieg und Handicap: Richtung]')
    mm, mk, act, home_fav = [], [], [], []
    wl_m, wl_k, wl_y = [], [], []
    fav_bets, dog_bets, home_bets, away_bets = [], [], [], []
    for m, c in G:
        pred = raw[m['spiel_id']]
        margin_model = pred[0] - pred[1]
        L, q = main_line(c.get('spreads') or {})
        actual = m['heimtore'] - m['auswaertstore']
        if L is not None:
            mm.append(margin_model); mk.append(-L); act.append(actual)
        if c.get('winner') and actual != 0:
            S = sim(cal[m['spiel_id']], noise)
            d = S[:, 0] - S[:, 1]
            pm = (d > 0).mean() / ((d > 0).mean() + (d < 0).mean())
            pk = nv(*c['winner'])
            wl_m.append(pm); wl_k.append(pk); wl_y.append(int(actual > 0))
            for side, p_mod, odds, won, fav in ((0, pm, c['winner'][0], actual > 0, pk > 0.5), (1, 1 - pm, c['winner'][1], actual < 0, pk < 0.5)):
                if p_mod * odds > 1:
                    r = odds - 1 if won else -1
                    (fav_bets if fav else dog_bets).append(r)
                    (home_bets if side == 0 else away_bets).append(r)
    if mm:
        mm, mk, act = map(np.array, (mm, mk, act))
        print(f'  Ø erwartete Tordifferenz (Heim):  Modell {mm.mean():+.2f}  |  Pinnacle-Handicap {mk.mean():+.2f}  |  tatsächlich {act.mean():+.2f}')
        print(f'  Ø Betrag der Tordifferenz:        Modell {np.abs(mm).mean():.2f}  |  Pinnacle {np.abs(mk).mean():.2f}  |  tatsächlich {np.abs(act).mean():.2f}')
        A = np.column_stack([np.ones(len(mm)), mm, mk])
        coef = np.linalg.lstsq(A, act, rcond=None)[0]
        print(f'  Regression tatsächlich = {coef[0]:+.2f} + {coef[1]:.2f}·Modell + {coef[2]:.2f}·Pinnacle  (Gewicht des Modells neben dem Markt)')
        k = float(np.dot(mm, act) / np.dot(mm, mm))
        print(f'  Bester Dämpfungsfaktor für die Modell-Tordifferenz allein: {k:.2f}  (1 = ungedämpft)')
    if wl_m:
        a, b = _fit_logistic([_logit(p) for p in wl_m], wl_y)
        a2, b2 = _fit_logistic([_logit(p) for p in wl_k], wl_y)
        print(f'  Kalibrierung Sieg: Steigung Modell {b:.2f}, Pinnacle {b2:.2f}  (unter 1 = zu selbstsicher)')
        n, r = _roi(fav_bets); print(f'  EV-Wetten auf Favoriten (laut Pinnacle): {n} Wetten, Rendite {r:+.1f} %')
        n, r = _roi(dog_bets); print(f'  EV-Wetten auf Außenseiter:               {n} Wetten, Rendite {r:+.1f} %')
        n, r = _roi(home_bets); print(f'  EV-Wetten auf Heimteams: {n}, Rendite {r:+.1f} %  |  auf Auswärtsteams: ', end='')
        n, r = _roi(away_bets); print(f'{n}, Rendite {r:+.1f} %')
        conf = sum(1 for pm, pk in zip(wl_m, wl_k) if abs(pm - .5) > abs(pk - .5)) / len(wl_m)
        print(f'  Modell extremer als Pinnacle in {100 * conf:.0f} % der Spiele')

    # C) Torsumme
    print('\n[Torsumme]')
    lines, acts = [], []
    variants = {'mit Abgleich': cal, 'ohne Abgleich': raw}
    res = {v: {'ueber': [], 'unter': [], 'h1': [], 'h2': [], 'brier': [], 'n': 0} for v in variants}
    half = len(G) // 2
    for i, (m, c) in enumerate(G):
        L, q = main_line(c.get('totals') or {})
        if L is None:
            continue
        tot = m['heimtore'] + m['auswaertstore']
        lines.append(L); acts.append(tot)
        if tot == L:
            continue
        for v, P in variants.items():
            S = sim(P[m['spiel_id']], noise).sum(1)
            po, pu = (S > L).mean(), (S < L).mean()
            pov = po / (po + pu)
            res[v]['brier'].append((pov - (tot > L)) ** 2)
            for name, p_side, odds, won in (('ueber', po, q[0], tot > L), ('unter', pu, q[1], tot < L)):
                if p_side * odds - 1 > 0:
                    r = odds - 1 if won else -1
                    res[v][name].append(r)
                    res[v]['h1' if i < half else 'h2'].append(r)
    lines, acts = np.array(lines), np.array(acts)
    print(f'  Ø Pinnacle-Linie {lines.mean():.2f}  |  Ø tatsächliche Tore {acts.mean():.2f}  |  Differenz {acts.mean() - lines.mean():+.2f}')
    print(f'  Anteil Spiele unter der Linie: {100 * np.mean(acts < lines):.0f} %  (über: {100 * np.mean(acts > lines):.0f} %)')
    for v, r in res.items():
        print(f'  {v}: Brier {np.mean(r["brier"]):.4f}')
        for name in ('ueber', 'unter', 'h1', 'h2'):
            n, roi = _roi(r[name])
            label = {'ueber': 'Über-Wetten', 'unter': 'Unter-Wetten', 'h1': '1. Hälfte der Spiele', 'h2': '2. Hälfte der Spiele'}[name]
            print(f'     {label:22s} {n:3d} Wetten, Rendite {roi:+.1f} %')
    # Vergleich: immer "unter" bzw. immer "über" an der Hauptlinie
    under_all, over_all = [], []
    for m, c in G:
        L, q = main_line(c.get('totals') or {})
        if L is None:
            continue
        tot = m['heimtore'] + m['auswaertstore']
        if tot != L:
            under_all.append(q[1] - 1 if tot < L else -1)
            over_all.append(q[0] - 1 if tot > L else -1)
    n, r = _roi(under_all); print(f'  Zum Vergleich immer „unter“: {n} Wetten, Rendite {r:+.1f} %')
    n, r = _roi(over_all); print(f'  Zum Vergleich immer „über“:  {n} Wetten, Rendite {r:+.1f} %')


if __name__ == '__main__' and os.environ.get('DIAGNOSE'):
    diagnose(Path(os.environ['DIAGNOSE']))


def scaled_noise(sd_margin, sd_total):
    n = np.array(json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))['noiseSamples'])
    m, t = n[:, 0] - n[:, 1], n[:, 0] + n[:, 1]
    m = (m - m.mean()) * sd_margin / m.std() + m.mean()
    t = (t - t.mean()) * sd_total / t.std() + t.mean()
    return np.column_stack([(t + m) / 2, (t - m) / 2]).tolist()


if __name__ == '__main__' and os.environ.get('NOISE_TEST'):
    out_ = Path(os.environ['NOISE_TEST'])
    run(out_, None, 'Streuung wie bisher')
    run(out_, scaled_noise(4.31, 6.35), 'Streuung an Rücktest-Fehler angepasst (±4,3 / ±6,4)')
    run(out_, scaled_noise(4.31, 7.20), 'nur Tordifferenz angepasst (±4,3 / ±7,2)')


# ---------------------------------------------------------------- Ergebnismodell (alle Saisons) gegen Pinnacle
def results_compare(out, half_life=180, lam=2, sd_m=4.25, sd_t=6.08, lam_home=8):
    import results_model as RM
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    noise = json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))['noiseSamples']
    closing = json.loads((out / 'odds' / 'pinnacle_closing.json').read_text(encoding='utf-8'))
    sr2hbl_team = {sr: h for h, sr in (tl.get('teamMap') or {}).items()}
    by_key = {}
    for m in main['matches']:
        by_key.setdefault((m['homeId'], m['awayId']), []).append(m)
    old_raw = oos_predictions()
    old = calibrate_totals(old_raw, main['matches'])
    games = RM.load_games(DATA)
    rng = np.random.default_rng(7)
    z = rng.standard_normal((20000, 2))
    pairs = []
    for sr, c in closing.items():
        p = DATA / 'match-reports' / f'{sr.rsplit(":", 1)[-1]}.json'
        if not p.exists():
            continue
        rep = json.loads(p.read_text(encoding='utf-8'))
        comps = {x['qualifier']: x['id'] for x in rep['sport_event']['competitors']}
        key = (sr2hbl_team.get(comps.get('home')), sr2hbl_team.get(comps.get('away')))
        cand = [m for m in by_key.get(key, []) if m.get('anwurf_utc') and abs((datetime.fromisoformat(m['anwurf_utc'][:19]) - datetime.fromisoformat(rep['sport_event']['start_time'][:19])).total_seconds()) < 172800]
        if cand and cand[0]['spiel_id'] in old and cand[0].get('heimtore') is not None:
            pairs.append((cand[0], c))
    targets = [{'id': m['spiel_id'], 'date': m['anwurf_utc'][:19], 'home': m['homeId'], 'away': m['awayId']} for m, _ in pairs]
    new = RM.rolling(games, targets, half_life, lam, lam_home)
    base = RM.rolling(games, targets, half_life, lam)

    def sim_new(mean):
        M = mean[0] - mean[1] + sd_m * z[:, 0]
        T = mean[0] + mean[1] + sd_t * z[:, 1]
        h, a = np.round((T + M) / 2), np.round((T - M) / 2)
        return np.column_stack([h, a])

    variants = {
        'Altes Modell': lambda m: sim(old[m['spiel_id']], noise),
        'Ergebnismodell ohne Heim je Team': lambda m: sim_new(base[m['spiel_id']]),
        'Ergebnismodell': lambda m: sim_new(new[m['spiel_id']]),
        'Ergebnismodell + alte Torsumme': lambda m: sim_new([new[m['spiel_id']][0] - (new[m['spiel_id']][0] + new[m['spiel_id']][1] - sum(old[m['spiel_id']])) / 2,
                                                            new[m['spiel_id']][1] - (new[m['spiel_id']][0] + new[m['spiel_id']][1] - sum(old[m['spiel_id']])) / 2]),
    }
    print(f'\n=========== ERGEBNISMODELL (alle Saisons, Halbwertszeit {half_life} Tage, λ={lam}) gegen Pinnacle: {len(pairs)} Spiele ===========')
    stats = {}
    for name, f in list(variants.items()) + [('Pinnacle', None)]:
        acc = {'sieg': [[], []], 'hc': [[], []], 'tore': [[], []]}
        for m, c in pairs:
            hs, as_ = m['heimtore'], m['auswaertstore']
            S = f(m) if f else None
            if c.get('winner') and hs != as_:
                if S is not None:
                    d = S[:, 0] - S[:, 1]
                    p = (d > 0).mean() / max(1e-9, (d > 0).mean() + (d < 0).mean())
                else:
                    p = nv(*c['winner'])
                acc['sieg'][0].append(brier(p, hs > as_))
                if S is not None:
                    for side_p, odds, won in ((p, c['winner'][0], hs > as_), (1 - p, c['winner'][1], hs < as_)):
                        if side_p * odds > 1.0:
                            acc['sieg'][1].append(odds - 1 if won else -1)
            L, q = main_line(c.get('spreads') or {})
            if L is not None and hs - as_ + L != 0:
                if S is not None:
                    d = S[:, 0] - S[:, 1]
                    ph, pa = (d + L > 0).mean(), (d + L < 0).mean()
                    p = ph / (ph + pa)
                else:
                    p = nv(*q)
                acc['hc'][0].append(brier(p, hs - as_ + L > 0))
                if S is not None:
                    for side_p, odds, won in ((p, q[0], hs - as_ + L > 0), (1 - p, q[1], hs - as_ + L < 0)):
                        if side_p * odds > 1.0:
                            acc['hc'][1].append(odds - 1 if won else -1)
            L, q = main_line(c.get('totals') or {})
            if L is not None and hs + as_ != L:
                if S is not None:
                    t = S.sum(1)
                    po, pu = (t > L).mean(), (t < L).mean()
                    p = po / (po + pu)
                else:
                    p = nv(*q)
                acc['tore'][0].append(brier(p, hs + as_ > L))
                if S is not None:
                    for side_p, odds, won in ((p, q[0], hs + as_ > L), (1 - p, q[1], hs + as_ < L)):
                        if side_p * odds > 1.0:
                            acc['tore'][1].append(odds - 1 if won else -1)
        stats[name] = acc
    for key, label in (('sieg', 'Sieg (ohne Remis)'), ('hc', 'Handicap'), ('tore', 'Torsumme')):
        print(f'\n{label}:')
        for name, acc in stats.items():
            b = np.mean(acc[key][0]) if acc[key][0] else float('nan')
            bets = acc[key][1]
            roi = f'{len(bets)} EV-Wetten, Rendite {100 * sum(bets) / len(bets):+.1f} %' if bets else ''
            print(f'  {name:32s} Brier {b:.4f}  {roi}')
    em_old = [abs((m['heimtore'] - m['auswaertstore']) - (old_raw[m['spiel_id']][0] - old_raw[m['spiel_id']][1])) for m, _ in pairs]
    em_new = [abs((m['heimtore'] - m['auswaertstore']) - (new[m['spiel_id']][0] - new[m['spiel_id']][1])) for m, _ in pairs]
    em_pin = [abs((m['heimtore'] - m['auswaertstore']) + main_line(c['spreads'])[0]) for m, c in pairs if c.get('spreads')]
    print(f'\nTordifferenz-MAE: altes Modell {np.mean(em_old):.2f} | Ergebnismodell {np.mean(em_new):.2f} | Pinnacle-Handicap {np.mean(em_pin):.2f}')


if __name__ == '__main__' and os.environ.get('RESULTS_TEST'):
    sys_path = str(ROOT / 'scripts')
    import sys
    sys.path.insert(0, sys_path)
    results_compare(Path(os.environ['RESULTS_TEST']))


# ---------------------------------------------------------------- Torsumme: robuste Teamschnitte und Markt-Mischung
def _p_over_under(mu, L, sd):
    from math import erf, sqrt, floor, ceil
    Phi = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
    return 1 - Phi((floor(L) + 0.5 - mu) / sd), Phi((ceil(L) - 0.5 - mu) / sd)


def _team_avg(prev, team, league, prior, kind, clip=10):
    v = [x['heimtore'] + x['auswaertstore'] for x in prev if team in (x['homeId'], x['awayId'])]
    if not v:
        return league
    if kind == 'clip':
        v = [min(league + clip, max(league - clip, t)) for t in v]
    elif kind == 'median':
        med = st.median(v)
        return (med * len(v) + league * prior) / (len(v) + prior)
    elif kind == 'trim' and len(v) >= 5:
        v = sorted(v)[1:-1]
    return (sum(v) + league * prior) / (len(v) + prior)


def totals_test(out, sd=6.08):
    """Schritt 2: Varianten des Torsummen-Abgleichs (öffentlich nutzbar) an allen Rücktest-Spielen,
    Schritt 1: Mischung mit der Pinnacle-Linie an den Spielen mit Schlussquote (nur intern)."""
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    closing = json.loads((out / 'odds' / 'pinnacle_closing.json').read_text(encoding='utf-8'))
    raw = oos_predictions()
    games = sorted([m for m in main['matches'] if m.get('status') == 'CONFIRMED' and m.get('heimtore') is not None], key=lambda m: m['anwurf_utc'])
    gid = {m['spiel_id']: m for m in games}

    # Pinnacle-Hauptlinie je Spiel
    sr2hbl_team = {sr: h for h, sr in (tl.get('teamMap') or {}).items()}
    by_key = {}
    for m in games:
        by_key.setdefault((m['homeId'], m['awayId']), []).append(m)
    market = {}
    for sr, c in closing.items():
        p = DATA / 'match-reports' / f'{sr.rsplit(":", 1)[-1]}.json'
        if not p.exists() or not c.get('totals'):
            continue
        rep = json.loads(p.read_text(encoding='utf-8'))
        comps = {x['qualifier']: x['id'] for x in rep['sport_event']['competitors']}
        key = (sr2hbl_team.get(comps.get('home')), sr2hbl_team.get(comps.get('away')))
        cand = [m for m in by_key.get(key, []) if abs((datetime.fromisoformat(m['anwurf_utc'][:19]) - datetime.fromisoformat(rep['sport_event']['start_time'][:19])).total_seconds()) < 172800]
        if cand and cand[0]['spiel_id'] in raw:
            market[cand[0]['spiel_id']] = main_line(c['totals'])

    def build(weight, prior, kind):
        out_ = {}
        for m in games:
            if m['spiel_id'] not in raw:
                continue
            prev = [x for x in games if x['anwurf_utc'] < m['anwurf_utc']]
            if not prev:
                continue
            lg = st.mean(x['heimtore'] + x['auswaertstore'] for x in prev)
            base = (_team_avg(prev, m['homeId'], lg, prior, kind) + _team_avg(prev, m['awayId'], lg, prior, kind)) / 2
            mt = sum(raw[m['spiel_id']])
            out_[m['spiel_id']] = mt + weight * (base - mt)
        return out_

    def score(T, ids):
        err = [gid[i]['heimtore'] + gid[i]['auswaertstore'] - T[i] for i in ids]
        mae = np.mean(np.abs(err))
        nll = np.mean([0.5 * (e / sd) ** 2 for e in err])
        br, bets = [], []
        for i in ids:
            if i not in market:
                continue
            L, q = market[i]
            tot = gid[i]['heimtore'] + gid[i]['auswaertstore']
            if tot == L:
                continue
            po, pu = _p_over_under(T[i], L, sd)
            br.append((po / (po + pu) - (tot > L)) ** 2)
            for ps, odds, won in ((po, q[0], tot > L), (pu, q[1], tot < L)):
                if ps * odds > 1:
                    bets.append(odds - 1 if won else -1)
        return mae, nll, (np.mean(br) if br else float('nan')), bets

    ids_all = sorted(i for i in raw if i in gid)
    ids_all = [i for i in ids_all if any(x['anwurf_utc'] < gid[i]['anwurf_utc'] for x in games)]
    half = len(ids_all) // 2
    print(f'\n=========== TORSUMME: robuste Teamschnitte ({len(ids_all)} Rücktest-Spiele, davon {len(market)} mit Pinnacle-Linie) ===========')
    print('Variante                          MAE alle  MAE 1.H  MAE 2.H  Brier@Pinnacle  EV-Wetten Rendite')
    results = []
    for kind in ('mean', 'clip', 'trim', 'median'):
        for prior in (2, 4, 8, 12):
            for weight in (0.0, 0.25, 0.5, 0.75, 1.0):
                if weight == 0 and (kind != 'mean' or prior != 4):
                    continue
                T = build(weight, prior, kind)
                mae, nll, br, bets = score(T, ids_all)
                m1 = score(T, ids_all[:half])[0]
                m2 = score(T, ids_all[half:])[0]
                results.append((mae, kind, prior, weight, m1, m2, br, bets))
    results.sort()
    cur = [r for r in results if r[1] == 'mean' and r[2] == 4 and r[3] == 0.5][0]
    raw_ = [r for r in results if r[3] == 0.0][0]
    for r in [raw_, cur] + [r for r in results[:12] if r not in (raw_, cur)]:
        mae, kind, prior, weight, m1, m2, br, bets = r
        tag = ' (bisher)' if r is cur else (' (ohne Abgleich)' if r is raw_ else '')
        roi = f'{len(bets):3d}  {100 * sum(bets) / len(bets):+6.1f} %' if bets else ''
        print(f'{kind:7s} Prior {prior:2d} Anteil {weight:.2f}{tag:16s} {mae:6.3f}  {m1:6.3f}  {m2:6.3f}   {br:.4f}        {roi}')

    # ---- Schritt 1: Mischung mit dem Markt (nur Spiele mit Pinnacle-Linie)
    best = results[0]
    variants = {'bisheriger Abgleich': build(0.5, 4, 'mean'), f'bester robuster ({best[1]}, Prior {best[2]}, Anteil {best[3]:.2f})': build(best[3], best[2], best[1])}
    ids_m = [i for i in ids_all if i in market]
    print(f'\n=========== TORSUMME: Mischung mit der Pinnacle-Linie ({len(ids_m)} Spiele) ===========')
    for vname, T in variants.items():
        mod = np.array([T[i] for i in ids_m])
        lin = np.array([market[i][0] for i in ids_m])
        act = np.array([gid[i]['heimtore'] + gid[i]['auswaertstore'] for i in ids_m], float)
        A = np.column_stack([np.ones(len(mod)), mod, lin])
        coef = np.linalg.lstsq(A, act, rcond=None)[0]
        # w ohne Achsenabschnitt, mit Bootstrap-Unsicherheit
        def best_w(idx):
            d = mod[idx] - lin[idx]
            return float(np.clip(np.dot(d, act[idx] - lin[idx]) / max(np.dot(d, d), 1e-9), 0, 1.5))
        rng = np.random.default_rng(3)
        boots = [best_w(rng.integers(0, len(mod), len(mod))) for _ in range(2000)]
        print(f'\n[{vname}]  MAE Modell {np.mean(np.abs(act - mod)):.2f} | Pinnacle-Linie {np.mean(np.abs(act - lin)):.2f}')
        print(f'  Regression tatsächlich = {coef[0]:+.1f} + {coef[1]:.2f}·Modell + {coef[2]:.2f}·Pinnacle')
        print(f'  Bestes Modellgewicht w: {best_w(np.arange(len(mod))):.2f}  (Bootstrap 80 %: {np.percentile(boots, 10):.2f}–{np.percentile(boots, 90):.2f})')
        print('  w      MAE   Brier   EV-Wetten  Rendite   (1.H / 2.H Rendite)')
        for w in (0.0, 0.25, 0.4, 0.5, 0.6, 0.75, 1.0):
            Tm = {i: w * T[i] + (1 - w) * market[i][0] for i in ids_m}
            mae, _, br, bets = score(Tm, ids_m)
            h = len(ids_m) // 2
            b1, b2 = score(Tm, ids_m[:h])[3], score(Tm, ids_m[h:])[3]
            f = lambda b: f'{100 * sum(b) / len(b):+.1f} %' if b else '–'
            print(f'  {w:.2f}  {mae:5.2f}  {br:.4f}   {len(bets):3d}      {f(bets):>8s}   ({f(b1)} / {f(b2)})')
        # Treffsicherheit nach Abstand Modell–Linie
        print('  Abstand |Modell − Linie|   Spiele  Modellseite trifft  Rendite (Modellseite zur Schlussquote)')
        for lo, hi in ((0, 1.5), (1.5, 3), (3, 4.5), (4.5, 99)):
            hits, rets = [], []
            for i in ids_m:
                L, q = market[i]
                tot = gid[i]['heimtore'] + gid[i]['auswaertstore']
                d = T[i] - L
                if not (lo <= abs(d) < hi) or tot == L:
                    continue
                over = d > 0
                won = (tot > L) if over else (tot < L)
                hits.append(won)
                rets.append((q[0] if over else q[1]) - 1 if won else -1)
            if hits:
                print(f'  {lo:>4.1f}–{hi if hi < 99 else "∞":<5}                  {len(hits):3d}     {100 * np.mean(hits):5.1f} %          {100 * np.mean(rets):+6.1f} %')


if __name__ == '__main__' and os.environ.get('TOTALS_TEST'):
    totals_test(Path(os.environ['TOTALS_TEST']))
