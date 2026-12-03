"""Erwartete Tordifferenz aus dem Ergebnismodell über alle Saisons (scripts/results_model.py).

Rücktest gegen Pinnacle-Schlussquoten (77 Spiele der laufenden Saison, Parameter vorher an 2025/26 abgestimmt):
  Tordifferenz-MAE  altes Modell 3,54 · Ergebnismodell 3,14 · Pinnacle-Handicap 3,08
  Brier Sieg        0,185 · 0,153 · Pinnacle 0,158  (mit Heimvorteil je Team)
  Brier Handicap    0,279 · 0,248 · Pinnacle 0,251
Heimvorteil je Team (gedämpft, λ = 8): an 2025/26 Log-Loss Sieg 0,465 → 0,461, laufende Saison 0,506 → 0,492.
Geprüft und verworfen: Streuung abhängig vom Favoritenvorsprung bzw. echte Fehlerverteilung, Ruhetage inkl.
Europapokal, Mischung mit dem bisherigen Modell (HPI, Profile) – jeweils keine Verbesserung.
Die Torsumme bleibt beim bisherigen Modell mit Torsummen-Abgleich (dort schlägt es Pinnacle). Die Streuung der
Simulation wird an die Rücktest-Fehler angepasst (Tordifferenz ±4,25, Torsumme ±6,1).
"""
import json

import numpy as np

import results_model as RM

HALF_LIFE, LAMBDA, LAMBDA_HOME = 180.0, 2.0, 8.0
SD_MARGIN, SD_TOTAL = 4.25, 6.08


def scaled_noise(noise):
    n = np.array(noise, float)
    m, t = n[:, 0] - n[:, 1], n[:, 0] + n[:, 1]
    m = (m - m.mean()) * SD_MARGIN / m.std()
    t = (t - t.mean()) * SD_TOTAL / t.std()
    return np.column_stack([(t + m) / 2, (t - m) / 2]).round(4).tolist()


def apply(pred, data_dir, cutoff, simulate):
    games = RM.load_games(data_dir)
    fit = RM.Fit(games, cutoff[:19], HALF_LIFE, LAMBDA, LAMBDA_HOME)
    if not pred.get('marginModel'):
        pred['noiseSamples'] = scaled_noise(pred['noiseSamples'])
    for f in pred.get('fixtures', []):
        h, a = fit.predict(f['home'], f['away'])
        total = f['mean'][0] + f['mean'][1]
        margin_new = h - a
        margin_old = f['mean'][0] - f['mean'][1]
        shift = (margin_new - margin_old) / 2
        f['marginOld'] = margin_old
        f['mean'] = [(total + margin_new) / 2, (total - margin_new) / 2]
        f['contributions'][0]['Teamstärke über alle Saisons'] = shift
        f['contributions'][1]['Teamstärke über alle Saisons'] = -shift
        f['probabilities'] = simulate(f['mean'], pred['noiseSamples'])
    pred['marginModel'] = {'halfLife': HALF_LIFE, 'lambda': LAMBDA, 'lambdaHome': LAMBDA_HOME, 'sdMargin': SD_MARGIN, 'sdTotal': SD_TOTAL, 'games': len(games),
                           'method': 'Tordifferenz aus Ergebnismodell über alle Saisons seit 2018/19 (zeitlich gewichtet, Heimvorteil je Team), '
                                     'Torsumme aus dem bisherigen Modell mit Torsummen-Abgleich.'}
    return pred
