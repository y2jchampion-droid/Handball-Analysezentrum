"""Team Score v2: Leistungswert je Spiel und Saison (Skala 50–100, angelehnt an den HPI).

Grundlage sind die Mannschaftsstatistiken der Sportradar-Spielberichte und der HPI der eingesetzten Spieler.

Bestandteile je Team und Spiel (Angriffe = Würfe + technische Fehler):
  * Angriff:       Tore je Angriff, bereinigt um die Abwehrstärke des Gegners
  * Abwehr:        Gegentore je gegnerischem Angriff, bereinigt um die Angriffsstärke des Gegners
  * Paradenquote:  Paraden / (Paraden + Gegentore)
  * Ballverluste:  technische Fehler je Angriff
  * Ballgewinne:   Steals je gegnerischem Angriff
  * HPI:           Mittel des Spieltags-HPI der eingesetzten Spieler

Gegnerbereinigung: Die Saisonmittel des Gegners werden ohne das bewertete Spiel gebildet. Der Faktor entspricht der
Zuverlässigkeit dieser Mittel (Anteil echter Teamunterschiede an ihrer Streuung) und wird bei jedem Lauf neu bestimmt.

Jede Kennzahl wird robust standardisiert (Median, Interquartilsabstand) über alle Team-Spiele der Saison. Die gewichtete
Summe wird wie beim HPI skaliert: Median der schwächsten 1 % = 50, Median der stärksten 1 % = 100.
"""
import statistics as st

WEIGHTS = {'offA': 30, 'defA': -30, 'savePct': 10, 'tovRate': -10, 'stealRate': 5, 'hpi': 15}
LABELS = {'offA': 'Angriff je Angriff (gegnerbereinigt)', 'defA': 'Abwehr je Gegenangriff (gegnerbereinigt)',
          'savePct': 'Paradenquote', 'tovRate': 'Ballverlustquote', 'stealRate': 'Ballgewinnquote', 'hpi': 'HPI der Spieler'}


def _q(vals, p):
    s = sorted(vals)
    if not s:
        return None
    k = (len(s) - 1) * p
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def _reliability(by_team, key):
    groups = [[r[key] for r in rows] for rows in by_team.values() if len(rows) >= 2]
    if len(groups) < 3:
        return 0.0
    means = [st.mean(g) for g in groups]
    n = st.mean(len(g) for g in groups)
    within = st.mean(st.pvariance(g) for g in groups)
    total = st.pvariance(means)
    if total <= 0:
        return 0.0
    return max(0.0, min(1.0, (total - within / n) / total))


def build(reports, main, timeline):
    player_map = {sr: hbl for hbl, sr in (timeline.get('playerMap') or {}).items()}
    trends = main.get('hpiTrends') or {}
    rows, games = [], {}
    for r in reports:
        ev = r.get('sport_event') or {}
        comps = (((r.get('statistics') or {}).get('totals') or {}).get('competitors')) or []
        status = r.get('sport_event_status') or {}
        if len(comps) != 2 or status.get('home_score') is None:
            continue
        rnd = ((ev.get('sport_event_context') or {}).get('round') or {}).get('number')
        by_side = {c['qualifier']: c for c in comps}
        if set(by_side) != {'home', 'away'}:
            continue
        pair = {}
        for side, opp in (('home', 'away'), ('away', 'home')):
            s, so = by_side[side]['statistics'], by_side[opp]['statistics']
            poss = (s.get('shots') or 0) + (s.get('technical_fouls') or 0)
            oposs = (so.get('shots') or 0) + (so.get('technical_fouls') or 0)
            keep = (s.get('saves') or 0) + (s.get('goals_conceded') or 0)
            if not poss or not oposs or not keep:
                pair = None
                break
            hpi = [v for p in by_side[side].get('players', [])
                   for x in trends.get(player_map.get(p['id']), []) if x[0] == rnd for v in [x[1]] if v is not None]
            pair[side] = {'game': ev['id'], 'side': side, 'team': by_side[side]['id'], 'round': rnd,
                          'gf': status[f'{side}_score'], 'ga': status[f'{opp}_score'],
                          'offEff': s['goals_scored'] / poss, 'defEff': status[f'{opp}_score'] / oposs,
                          'savePct': 100 * s['saves'] / keep, 'tovRate': s['technical_fouls'] / poss,
                          'stealRate': s['steals'] / oposs, 'hpi': st.mean(hpi) if hpi else None}
        if not pair:
            continue
        pair['home']['opp'], pair['away']['opp'] = pair['away']['team'], pair['home']['team']
        games[ev['id']] = pair
        rows += [pair['home'], pair['away']]
    if len(rows) < 20:
        return None

    by_team = {}
    for x in rows:
        by_team.setdefault(x['team'], []).append(x)
    lg_off = st.mean(x['offEff'] for x in rows)
    lg_def = st.mean(x['defEff'] for x in rows)
    ka = _reliability(by_team, 'defEff')   # wie verlässlich ist die Abwehrstärke des Gegners?
    kd = _reliability(by_team, 'offEff')   # wie verlässlich ist die Angriffsstärke des Gegners?

    def opp_mean(x, key, league):
        vals = [y[key] for y in by_team[x['opp']] if y['game'] != x['game']]
        return st.mean(vals) if vals else league

    for x in rows:
        x['offA'] = x['offEff'] - ka * (opp_mean(x, 'defEff', lg_def) - lg_def)
        x['defA'] = x['defEff'] - kd * (opp_mean(x, 'offEff', lg_off) - lg_off)

    ref = {}
    for k in WEIGHTS:
        vals = [x[k] for x in rows if x[k] is not None]
        med, iqr = _q(vals, .5), _q(vals, .75) - _q(vals, .25)
        ref[k] = (med, iqr / 1.349 if iqr > 0 else 1.0)

    def raw_parts(x):
        keys = [k for k in WEIGHTS if x[k] is not None]
        den = sum(abs(WEIGHTS[k]) for k in keys)
        return {k: WEIGHTS[k] * (x[k] - ref[k][0]) / ref[k][1] / den for k in keys}

    complete = sorted(sum(raw_parts(x).values()) for x in rows if x['hpi'] is not None)
    tail = max(3, round(len(complete) * .01))
    lo, hi = st.median(complete[:tail]), st.median(complete[-tail:])
    span = (hi - lo) or 1.0
    base = 50 - 50 * lo / span   # Punktwert eines Spiels genau im Median aller Kennzahlen

    for x in rows:
        parts = raw_parts(x)
        x['score'] = max(50.0, min(100.0, 50 + 50 * (sum(parts.values()) - lo) / span))
        x['parts'] = {k: 50 * v / span for k, v in parts.items()}

    teams = {}
    for t, lst in by_team.items():
        parts = {k: st.mean(x['parts'][k] for x in lst if k in x['parts']) for k in WEIGHTS
                 if any(k in x['parts'] for x in lst)}
        teams[t] = {'score': round(st.mean(x['score'] for x in lst), 1), 'games': len(lst),
                    'parts': {k: round(v, 2) for k, v in parts.items()},
                    'values': {k: round(st.mean(x[k] for x in lst if x[k] is not None), 4) for k in WEIGHTS
                               if any(x[k] is not None for x in lst)}}

    def game_row(x):
        return {'team': x['team'], 'opp': x['opp'], 'round': x['round'], 'result': [x['gf'], x['ga']], 'score': round(x['score'], 1), 'season': teams[x['team']]['score'],
                'parts': {k: round(v, 2) for k, v in x['parts'].items()},
                'values': {k: (round(x[k], 4) if x[k] is not None else None) for k in WEIGHTS},
                'partial': x['hpi'] is None}

    return {
        'version': 2,
        'method': {'weights': WEIGHTS, 'labels': LABELS, 'opponentFactor': {'attack': round(ka, 3), 'defence': round(kd, 3)},
                   'league': {'offEff': round(lg_off, 4), 'defEff': round(lg_def, 4)}, 'median': round(base, 1),
                   'teamGames': len(rows), 'scale': {'tail': tail}},
        'games': {gid: {side: game_row(p[side]) for side in ('home', 'away')} for gid, p in games.items()},
        'teams': teams,
    }
