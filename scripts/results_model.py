"""Ergebnismodell über alle Saisons seit 2018/19 (Teamstärke aus Toren, zeitlich gewichtet).

Tore Heim  = Niveau + Heimvorteil + Angriff(Heim) − Abwehr(Gast)
Tore Gast  = Niveau            + Angriff(Gast) − Abwehr(Heim)

Gewichtete Ridge-Regression: Spiele verlieren mit der Halbwertszeit HALF_LIFE (Tage) an Gewicht, Team-Effekte werden mit
LAMBDA zur Ligamitte gezogen (Aufsteiger und Teams mit wenigen Spielen bleiben nah am Schnitt). Niveau und Heimvorteil
sind nicht bestraft. Jede Prognose nutzt nur Spiele vor dem Anwurf.
"""
import json
import math
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
HALF_LIFE = 365.0
LAMBDA = 20.0


def load_games(data_dir=DATA):
    games = []
    for p in sorted((data_dir / 'history').glob('*.json')):
        for m in json.loads(p.read_text(encoding='utf-8')).get('matches', []):
            if m.get('heimtore') is None or m.get('gasttore') is None or not m.get('datum_utc'):
                continue
            games.append({'id': m['spiel_id'], 'date': m['datum_utc'][:19], 'home': m['heim_id'], 'away': m['gast_id'],
                          'hg': m['heimtore'], 'ag': m['gasttore']})
    main = json.loads((data_dir / 'main.json').read_text(encoding='utf-8'))
    for m in main['matches']:
        if m.get('status') == 'CONFIRMED' and m.get('heimtore') is not None and m.get('anwurf_utc'):
            games.append({'id': m['spiel_id'], 'date': m['anwurf_utc'][:19], 'home': m['homeId'], 'away': m['awayId'],
                          'hg': m['heimtore'], 'ag': m['auswaertstore']})
    seen, out = set(), []
    for g in sorted(games, key=lambda g: g['date']):
        if g['id'] not in seen:
            seen.add(g['id'])
            out.append(g)
    return out


class Fit:
    def __init__(self, games, before, half_life=HALF_LIFE, lam=LAMBDA, lam_home=None, rest=False):
        past = [g for g in games if g['date'] < before]
        t0 = datetime.fromisoformat(before[:19])
        teams = sorted({g['home'] for g in past} | {g['away'] for g in past})
        self.ix = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        self.n, self.lam_home, self.rest = n, lam_home, rest
        P = 2 + 2 * n + (n if lam_home else 0) + (1 if rest else 0)
        self.P = P
        rows, y, w = [], [], []
        for g in past:
            age = (t0 - datetime.fromisoformat(g['date'])).total_seconds() / 86400
            wt = 0.5 ** (age / half_life)
            if wt < 1e-3:
                continue
            for side in ('home', 'away'):
                rows.append(self._row(g['home'], g['away'], side, g.get('rest_h'), g.get('rest_a')))
                y.append(g['hg'] if side == 'home' else g['ag'])
                w.append(wt)
        X, y, w = np.array(rows), np.array(y, float), np.array(w)
        pen = np.full(P, lam); pen[:2] = 1e-6
        if lam_home:
            pen[2 + 2 * n: 2 + 3 * n] = lam_home
        if rest:
            pen[-1] = 1e-3
        Xw = X * w[:, None]
        self.beta = np.linalg.solve(X.T @ Xw + np.diag(pen), Xw.T @ y)
        res = y - X @ self.beta
        self.sd = math.sqrt(float(np.sum(w * res ** 2) / np.sum(w)))

    def _row(self, home, away, side, rest_h=None, rest_a=None):
        n = self.n
        r = np.zeros(self.P)
        r[0] = 1
        h, a = self.ix.get(home), self.ix.get(away)
        own, opp = (h, a) if side == 'home' else (a, h)
        if side == 'home':
            r[1] = 1
            if self.lam_home and h is not None:
                r[2 + 2 * n + h] = 1
        if own is not None:
            r[2 + own] = 1
        if opp is not None:
            r[2 + n + opp] = -1
        if self.rest:
            rh, ra = rest_cap(rest_h), rest_cap(rest_a)
            r[-1] = (rh - ra) if side == 'home' else (ra - rh)
        return r

    def predict(self, home, away, rest_h=None, rest_a=None):
        return [float(self._row(home, away, 'home', rest_h, rest_a) @ self.beta),
                float(self._row(home, away, 'away', rest_h, rest_a) @ self.beta)]


def rest_cap(d):
    """Ruhetage seit dem letzten Ligaspiel, begrenzt auf 2–8 (unbekannt = 5)."""
    return 5.0 if d is None else float(min(8, max(2, d)))


EC_FROM = '2024-08-01'   # ab hier liegen Europapokal-Termine vor (site/data/ec-games.json)


def add_rest(games, data_dir=DATA):
    """Ruhetage je Team vor jedem Spiel aus Liga- und Europapokalspielen (nur ab EC_FROM, sonst unbekannt)."""
    try:
        ec = json.loads((data_dir / 'ec-games.json').read_text(encoding='utf-8'))
    except FileNotFoundError:
        ec = []
    events = [(g['date'], (g['home'], g['away'])) for g in games] + [(e['date'], tuple(e['teams'])) for e in ec]
    events.sort()
    last, i = {}, 0
    for g in sorted(games, key=lambda g: g['date']):
        while i < len(events) and events[i][0] < g['date']:
            for t in events[i][1]:
                last[t] = datetime.fromisoformat(events[i][0][:19])
            i += 1
        d = datetime.fromisoformat(g['date'])
        for side, key in (('home', 'rest_h'), ('away', 'rest_a')):
            t = g[side]
            ok = g['date'] >= EC_FROM and t in last and (d - last[t]).days < 40
            g[key] = (d - last[t]).total_seconds() / 86400 if ok else None
    return games


def rolling(games, targets, half_life=HALF_LIFE, lam=LAMBDA, lam_home=None, rest=False):
    """Prognosen für Zielspiele; ein Fit je Kalendertag."""
    out, cache = {}, {}
    for g in targets:
        day = g['date'][:10]
        if day not in cache:
            cache[day] = Fit(games, day + 'T00:00:00', half_life, lam, lam_home, rest)
        out[g['id']] = cache[day].predict(g['home'], g['away'], g.get('rest_h'), g.get('rest_a'))
    return out
