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
    def __init__(self, games, before, half_life=HALF_LIFE, lam=LAMBDA):
        past = [g for g in games if g['date'] < before]
        t0 = datetime.fromisoformat(before[:19])
        teams = sorted({g['home'] for g in past} | {g['away'] for g in past})
        self.ix = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        P = 2 + 2 * n  # Niveau, Heimvorteil, Angriff je Team, Abwehr je Team
        rows, y, w = [], [], []
        for g in past:
            age = (t0 - datetime.fromisoformat(g['date'])).total_seconds() / 86400
            wt = 0.5 ** (age / half_life)
            if wt < 1e-3:
                continue
            h, a = self.ix[g['home']], self.ix[g['away']]
            r = np.zeros(P); r[0] = 1; r[1] = 1; r[2 + h] = 1; r[2 + n + a] = -1
            rows.append(r); y.append(g['hg']); w.append(wt)
            r = np.zeros(P); r[0] = 1; r[2 + a] = 1; r[2 + n + h] = -1
            rows.append(r); y.append(g['ag']); w.append(wt)
        X, y, w = np.array(rows), np.array(y, float), np.array(w)
        pen = np.full(P, lam); pen[:2] = 1e-6
        Xw = X * w[:, None]
        self.beta = np.linalg.solve(X.T @ Xw + np.diag(pen), Xw.T @ y)
        res = y - X @ self.beta
        self.n = n
        self.sd = math.sqrt(float(np.sum(w * res ** 2) / np.sum(w)))

    def predict(self, home, away):
        b, n = self.beta, self.n
        att = lambda t: b[2 + self.ix[t]] if t in self.ix else 0.0
        dfn = lambda t: b[2 + n + self.ix[t]] if t in self.ix else 0.0
        return [b[0] + b[1] + att(home) - dfn(away), b[0] + att(away) - dfn(home)]


def rolling(games, targets, half_life=HALF_LIFE, lam=LAMBDA):
    """Prognosen für Zielspiele; ein Fit je Kalendertag."""
    out, cache = {}, {}
    for g in targets:
        day = g['date'][:10]
        if day not in cache:
            cache[day] = Fit(games, day + 'T00:00:00', half_life, lam)
        out[g['id']] = cache[day].predict(g['home'], g['away'])
    return out
