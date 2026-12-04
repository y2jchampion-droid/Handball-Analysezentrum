"""Abgleich der erwarteten Torsumme.

Das Prognosemodell sagt die Tore beider Teams gut genug für Sieg und Tordifferenz voraus, die Torsumme aber nur schwach
(Rücktest über 88 Spiele: Korrelation 0,17; sehr niedrige Prognosen unter 57 Toren lagen im Schnitt 6 Tore zu tief).
Die erwartete Torsumme wird deshalb zur Hälfte durch die durchschnittliche Torsumme in den bisherigen Spielen beider Teams
ersetzt (je Team zum Ligaschnitt geschrumpft, Gewicht von 4 Spielen). Im Rücktest sank der mittlere Fehler der Torsumme
damit von 5,35 auf 5,26 Tore, auch die Über/Unter-Wahrscheinlichkeiten wurden etwas treffsicherer.

Dezember 2026, Rücktest gegen Pinnacle (89 Spiele, 78 mit Schlussquote): Einzelne Torsummen werden auf ±10 Tore um den
Ligaschnitt begrenzt (MAE 5,234 → 5,231, Brier an der Pinnacle-Linie 0,2326 → 0,2322). Stärkere Gewichte, Median oder
gestutzte Schnitte waren nur im Rahmen des Zufalls besser und wurden nicht übernommen. Eine Mischung mit der
Pinnacle-Linie bringt nichts: bestes Modellgewicht 0,9, Brier am besten mit dem Modell allein.

Die erwartete Tordifferenz bleibt unverändert: beide Teams werden um denselben Betrag verschoben.
"""
import statistics as st

WEIGHT = 0.5    # Anteil der Teamdurchschnitte an der Torsumme
PRIOR = 4       # Schrumpfung je Team: Gewicht des Ligaschnitts in Spielen
CLIP = 10       # einzelne Torsummen höchstens so weit vom Ligaschnitt (dämpft Ausreißer wie ein 45-Tore-Spiel)


def team_totals(main):
    games = [m for m in main.get('matches', []) if m.get('status') == 'CONFIRMED' and m.get('heimtore') is not None]
    if not games:
        return None, {}
    league = st.mean(m['heimtore'] + m['auswaertstore'] for m in games)
    acc = {}
    for m in games:
        t = min(league + CLIP, max(league - CLIP, m['heimtore'] + m['auswaertstore']))
        for team in (m['homeId'], m['awayId']):
            acc.setdefault(team, []).append(t)
    return league, {team: (sum(v) + league * PRIOR) / (len(v) + PRIOR) for team, v in acc.items()}


def apply(pred, main, simulate):
    league, teams = team_totals(main)
    if league is None:
        return pred
    for f in pred.get('fixtures', []):
        if f.get('home') not in teams or f.get('away') not in teams:
            continue
        model_total = f['mean'][0] + f['mean'][1]
        base_total = (teams[f['home']] + teams[f['away']]) / 2
        delta = WEIGHT * (base_total - model_total) / 2
        f['totalModel'] = model_total
        f['totalTeams'] = base_total
        f['mean'] = [f['mean'][0] + delta, f['mean'][1] + delta]
        f['contributions'][0]['Torsummen-Abgleich'] = delta
        f['contributions'][1]['Torsummen-Abgleich'] = delta
        f['probabilities'] = simulate(f['mean'], pred['noiseSamples'])
    pred['totalCalibration'] = {'weight': WEIGHT, 'prior': PRIOR, 'clip': CLIP, 'league': round(league, 2),
                                'method': 'Torsumme zur Hälfte aus den bisherigen Torsummen beider Teams; Tordifferenz unverändert.'}
    return pred
