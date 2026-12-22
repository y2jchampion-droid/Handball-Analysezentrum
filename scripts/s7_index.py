"""7S-Index: eigener Leistungswert nach dem Vorbild des HBL-HPI, berechnet nur aus Sportradar-Statistiken.

Kalibrierung: Für jedes HBL-Spiel der laufenden Saison wird der HPI-Rohwert (Punktesumme der Aktionen) je Spieler
aus den Sportradar-Spielerstatistiken nachgebildet (lineare Regression je Positionsgruppe). Die Rohpunkte werden
wie beim HPI auf 50–100 skaliert (lineare Abbildung, unten und oben abgeschnitten); Steigung und Versatz werden so
gewählt, dass der Spielwert dem HBL-HPI möglichst nahekommt. Der Saisonwert ist der Durchschnitt der Spielwerte.

    python3 scripts/s7_index.py           # kalibrieren, Güte ausgeben, site/data/ec/s7-model.json schreiben
"""
import json
from pathlib import Path

import numpy as np

import xg_events as X

DATA = Path(__file__).resolve().parent.parent / 'site' / 'data'
GROUPS = {'wing': ('Left Wing', 'Right Wing'), 'back': ('Left Back', 'Right Back', 'Centre Back'), 'pivot': ('Pivot',),
          'field': ('Left Wing', 'Right Wing', 'Left Back', 'Right Back', 'Centre Back', 'Pivot'), 'keeper': ('Goalkeeper',)}
FIELD = ['field_goals', 'seven_m_goals', 'missed', 'assists', 'technical_fouls', 'steals', 'blocks', 'suspensions', 'red_cards']
KEEPER = ['saves', 'conceded', 'prevented', 'assists', 'field_goals', 'technical_fouls']
SHORT = {'LW': 'wing', 'RW': 'wing', 'LB': 'back', 'RB': 'back', 'CB': 'back', 'P': 'pivot', 'G': 'keeper'}


def features(s, k=None, keeper=False):
    """s: Sportradar-Spielerstatistik eines Spiels; k: Torhüterwerte aus der Timeline (paraden, gegentore, verhindert)."""
    if keeper:
        k = k or {}
        return [k.get('paraden', 0), k.get('gegentore', 0), k.get('verhindert', 0.0), s.get('assists', 0), s.get('field_goals', 0), s.get('technical_fouls', 0), 1]
    return [s.get('field_goals', 0), s.get('seven_m_goals', 0), (s.get('shots', 0) or 0) - (s.get('goals_scored', 0) or 0), s.get('assists', 0),
            s.get('technical_fouls', 0), s.get('steals', 0), s.get('blocks', 0), s.get('suspensions', 0), s.get('red_cards', 0), 1]


def active(s, k=None):
    """Spiel zählt, wenn der Spieler mindestens eine erfasste Aktion hat (wie HPI-Einsätze mit events > 0)."""
    return bool(k and (k.get('paraden') or k.get('gegentore'))) or any((s.get(x) or 0) for x in ('shots', 'assists', 'technical_fouls', 'steals', 'blocks', 'suspensions', 'saves', 'yellow_cards', 'red_cards'))


def value(model, group, s, k=None):
    g = model[group]
    raw = float(np.dot(g['coef'], features(s, k, group == 'keeper')))
    return float(min(100.0, max(50.0, 50 + g['k'] * (raw - g['c'])))), raw


def _rows():
    m = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    srT = {v: k for k, v in tl['teamMap'].items()}
    fin = [g for g in m['matches'] if g['heimtore'] is not None]
    md_of = {(frozenset((g['homeId'], g['awayId'])), g['anwurf_utc'][:10]): g['spieltag'] for g in fin}
    H = {}
    for n in m['rounds']:
        f = DATA / f'round-{n}.json'
        if not f.exists():
            continue
        for h in json.loads(f.read_text(encoding='utf-8')).get('hpi', []):
            if h.get('sr_id') and (h.get('index') or {}).get('events') and h['index'].get('max_unweighted') is not None:
                H[(int(n), 'sr:player:' + str(h['sr_id']))] = (h['index']['avg'], h.get('position'), float(h['index']['max_unweighted']), h.get('dc_id'))
    R = X.rates(m); rows = []
    for f in (DATA / 'match-reports').glob('*.json'):
        if f.name == 'index.json':
            continue
        r = json.loads(f.read_text(encoding='utf-8'))
        ids = {c['qualifier']: srT.get(c['id']) for c in r['sport_event']['competitors']}
        md = md_of.get((frozenset(ids.values()), r['sport_event']['start_time'][:10]))
        if md is None:
            continue
        K = X.game(r, R, m)['keepers']
        for c in (r.get('statistics') or {}).get('totals', {}).get('competitors', []):
            for p in c.get('players', []):
                h = H.get((md, p['id']))
                if h:
                    rows.append(dict(hpi=h[0], pos=h[1], raw=h[2], hbl=h[3], md=md, s=p['statistics'], k=K.get(p['id'])))
    return rows


def fit():
    rows = _rows(); model = {'_info': {}}
    for grp, ps in GROUPS.items():
        R_ = [r for r in rows if r['pos'] in ps]
        kp = grp == 'keeper'
        Xm = np.array([features(r['s'], r['k'], kp) for r in R_], float); y = np.array([r['raw'] for r in R_]); yn = np.array([r['hpi'] for r in R_])
        coef = np.linalg.lstsq(Xm, y, rcond=None)[0]; pred = Xm @ coef
        best = min((((np.clip(50 + k * (pred - c), 50, 100) - yn) ** 2).mean(), k, c) for k in np.linspace(.2, .8, 121) for c in np.linspace(0, 150, 301))
        e, k, c = best; yp = np.clip(50 + k * (pred - c), 50, 100)
        r2 = 1 - ((yn - yp) ** 2).sum() / ((yn - yn.mean()) ** 2).sum()
        model[grp] = {'coef': [round(float(x), 4) for x in coef], 'k': round(float(k), 4), 'c': round(float(c), 2),
                      'features': (KEEPER if kp else FIELD) + ['const'], 'n': len(R_), 'r2': round(float(r2), 3), 'rmse': round(float(e ** .5), 2)}
    # Saisonvergleich: 7S-Index (Ø Spielwerte) gegen HBL-Ø-HPI
    by = {}
    for r in rows:
        grp = 'keeper' if r['pos'] == 'Goalkeeper' else next(g for g in ('wing', 'back', 'pivot') if r['pos'] in GROUPS[g])
        v, _ = value(model, grp, r['s'], r['k'])
        by.setdefault(r['hbl'], []).append((v, r['hpi']))
    pairs = [(np.mean([a for a, _ in L]), np.mean([b for _, b in L])) for L in by.values() if len(L) >= 5]
    a, b = np.array(pairs).T
    model['_info'] = {'saison_r': round(float(np.corrcoef(a, b)[0, 1]), 3), 'saison_rmse': round(float(((a - b) ** 2).mean() ** .5), 2),
                      'spieler': len(pairs), 'spiele': len(rows), 'hinweis': 'Kalibriert auf HBL-HPI je Spiel der laufenden Saison'}
    return model


if __name__ == '__main__':
    M = fit()
    (DATA / 'ec').mkdir(exist_ok=True)
    (DATA / 'ec' / 's7-model.json').write_text(json.dumps(M, ensure_ascii=False, indent=1), encoding='utf-8')
    for g in GROUPS:
        print(f"{g:7s} n={M[g]['n']:5d} R²={M[g]['r2']:.3f} RMSE={M[g]['rmse']:.2f}  " + ', '.join(f'{f}={c:+.1f}' for f, c in zip(M[g]['features'], M[g]['coef'])))
    print('Saison:', M['_info'])
