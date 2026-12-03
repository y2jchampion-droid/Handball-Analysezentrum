"""Ausfälle in den Prognosen berücksichtigen.

Quellen:
  * config/ausfaelle.json: gepflegte Liste (tägliche Recherche in Medienberichten und manuelle Einträge).
  * Spielberichte: Schlüsselspieler, die zuletzt nicht im Aufgebot standen (automatisch, mit geringerem Gewicht).

Effekt je Spieler (in Toren, analog zu den Spieler-Szenarien des Trainings):
  * Feldspieler: Veränderung des Top-3-HPI des Teams, wenn der nächstbeste Feldspieler nachrückt.
  * Torhüter: Veränderung des Torhüter-HPI, gewichtet mit seinem Anteil an der Torhüter-Spielzeit.
  Umrechnung über die im Training geschätzte HPI-Sensitivität (Tore je 10 HPI-Punkte, eigene und gegnerische Tore),
  geschrumpft mit n/(n+5) nach Zahl der HPI-Spiele und multipliziert mit dem Anteil der Saisonspiele, in denen er dabei war. Gewicht: fällt aus = 1, fraglich = 0,5, vermutlich (automatisch) 0,5–0,75.
"""
import json
import statistics as st
from datetime import datetime, timedelta, timezone

STATUS_WEIGHT = {'fällt aus': 1.0, 'fraglich': 0.5, 'zurück': 0.0}


def _mins(v):
    if not v:
        return 0.0
    try:
        m, s = str(v).split(':')
        return int(m) + int(s) / 60
    except ValueError:
        return 0.0


def _date(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s)[:10]).date()
    except ValueError:
        return None


def load_list(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return {'entries': []}
    data.setdefault('entries', [])
    return data


def build(main, timeline, reports, pred, listed, today=None):
    today = today or datetime.now(timezone.utc).date()
    sr_to_hbl = {sr: hbl for hbl, sr in (timeline.get('playerMap') or {}).items()}
    team_sr = {sr: hbl for hbl, sr in (timeline.get('teamMap') or {}).items()}
    roster = {r['player']: r for r in main.get('roster', [])}
    names = {p['id']: ' '.join(p['name'].split()) for p in main.get('players', [])}
    trends = main.get('hpiTrends') or {}

    # Spielberichte je Team (chronologisch) mit Aufgebot und Torhüterminuten
    games = {}
    keeper_min = {}
    for r in reports:
        ev = r['sport_event']
        for c in (((r.get('statistics') or {}).get('totals') or {}).get('competitors')) or []:
            t = team_sr.get(c['id'])
            if not t:
                continue
            ids = set()
            for p in c.get('players', []):
                h = sr_to_hbl.get(p['id'])
                if not h:
                    continue
                ids.add(h)
                m = _mins((p.get('statistics') or {}).get('goalkeeper_minutes_played'))
                if m:
                    keeper_min.setdefault(t, {}).setdefault(h, 0.0)
                    keeper_min[t][h] += m
            games.setdefault(t, []).append((ev['start_time'], ids))
    for t in games:
        games[t].sort(key=lambda g: g[0])

    # HPI-Mittel je Spieler und Team
    hpi = {}
    for pid, rows in trends.items():
        vals = [v for _, v in rows if v is not None]
        r = roster.get(pid)
        if r and len(vals) >= 3:
            hpi[pid] = (st.mean(vals), len(vals), r['team'], 'G' if r.get('position') == 'G' else 'F')

    def team_players(t, role):
        return sorted([(pid, v[0], v[1]) for pid, v in hpi.items() if v[2] == t and v[3] == role], key=lambda x: -x[1])

    slopes = pred.get('hpiSensitivity') or [[0, 0], [0, 0]]

    def effect(pid):
        """Erwartete Torverschiebung [eigene Tore, Gegentore] bei vollständigem Ausfall."""
        if pid not in hpi:
            return [0.0, 0.0], None
        avg, n, t, role = hpi[pid]
        shrink = n / (n + 5)
        if role == 'F':
            field = team_players(t, 'F')
            top = [x[1] for x in field[:3]]
            rest = [x[1] for x in field if x[0] != pid][:3]
            if len(top) < 3 or len(rest) < 3:
                return [0.0, 0.0], None
            change = st.mean(rest) - st.mean(top)
            s = slopes[0]
        else:
            km = keeper_min.get(t, {})
            total = sum(km.values())
            share = km.get(pid, 0) / total if total else 0.5
            others = [(x[1], km.get(x[0], 0)) for x in team_players(t, 'G') if x[0] != pid]
            if not others:
                return [0.0, 0.0], None
            w = sum(m for _, m in others)
            repl = sum(v * m for v, m in others) / w if w else st.mean(v for v, _ in others)
            change = (repl - avg) * share
            s = slopes[1]
        return [s[0] * change / 10 * shrink, s[1] * change / 10 * shrink], round(avg, 1)

    def last_seen(pid, t):
        for start, ids in reversed(games.get(t, [])):
            if pid in ids:
                return start
        return None

    def missing_streak(pid, t):
        k = 0
        for _, ids in reversed(games.get(t, [])):
            if pid in ids:
                return k, True
            k += 1
        return k, False

    out = {}
    # 1) gepflegte Liste
    for e in listed.get('entries', []):
        pid, t = e.get('player'), e.get('team')
        if not pid or pid not in roster:
            continue
        t = t or roster[pid]['team']
        until = _date(e.get('until'))
        if until and until < today:
            continue
        reported = _date(e.get('reported'))
        seen = _date(last_seen(pid, t))
        if reported and seen and seen > reported:
            continue  # nach der Meldung wieder im Aufgebot
        w = STATUS_WEIGHT.get(e.get('status'), 0)
        if w <= 0:
            continue
        out[pid] = {'player': pid, 'team': t, 'name': names.get(pid, e.get('name', '')), 'status': e['status'], 'weight': w,
                    'reason': e.get('reason', ''), 'until': e.get('until'), 'source': e.get('source'), 'reported': e.get('reported'),
                    'origin': e.get('origin', 'Liste')}
    # 2) automatisch: Schlüsselspieler zuletzt nicht im Aufgebot
    for t in games:
        key = [x[0] for x in team_players(t, 'F')[:4]]
        km = keeper_min.get(t, {})
        if km:
            key.append(max(km, key=km.get))
        for pid in key:
            if pid in out:
                continue
            k, ever = missing_streak(pid, t)
            played = sum(1 for _, ids in games[t] if pid in ids)
            if k == 0 or played < 3:
                continue
            out[pid] = {'player': pid, 'team': t, 'name': names.get(pid, ''), 'status': 'fraglich' if k == 1 else 'fällt vermutlich aus',
                        'weight': 0.5 if k == 1 else 0.75, 'reason': f'in den letzten {k} Spielberichten nicht im Aufgebot' if k > 1 else 'im letzten Spielbericht nicht im Aufgebot',
                        'until': None, 'source': None, 'reported': None, 'origin': 'Spielberichte'}
    for pid, a in out.items():
        eff, avg = effect(pid)
        # Die Saisonprofile des Modells mitteln über alle Spiele. Fehlte der Spieler schon länger, steckt sein Ausfall
        # bereits teilweise im Basiswert; nur der Anteil der Spiele mit ihm wird zusätzlich abgezogen.
        tg = len(games.get(a['team'], [])) or 1
        presence = sum(1 for _, ids in games.get(a['team'], []) if pid in ids) / tg
        a['presence'] = round(presence, 2)
        eff = [v * presence for v in eff]
        a['effect'] = [round(v, 3) for v in eff]
        a['averageHpi'] = avg
    return list(out.values())


def _valid_until(a, today):
    """Bis wann ein Ausfall in Prognosen zählt: bis "until"; ohne Datum 21 Tage (Recherche) bzw. 10 Tage (Spielberichte)."""
    u = _date(a.get('until'))
    if u:
        return u
    return today + timedelta(days=10 if a.get('origin') == 'Spielberichte' else 21)


def apply(pred, absences, simulate, today=None):
    """Prognosen um die gewichteten Ausfall-Effekte verschieben und Wahrscheinlichkeiten neu simulieren."""
    today = today or datetime.now(timezone.utc).date()
    by_team = {}
    for a in absences:
        by_team.setdefault(a['team'], []).append(a)
    for f in pred.get('fixtures', []):
        day = _date(f.get('date'))
        fits = lambda a: day is not None and day <= _valid_until(a, today)
        home = [a for a in by_team.get(f['home'], []) if fits(a)]
        away = [a for a in by_team.get(f['away'], []) if fits(a)]
        if not home and not away:
            continue
        dh = sum(a['weight'] * a['effect'][0] for a in home) + sum(a['weight'] * a['effect'][1] for a in away)
        da = sum(a['weight'] * a['effect'][0] for a in away) + sum(a['weight'] * a['effect'][1] for a in home)
        f['meanBase'] = list(f['mean'])
        f['mean'] = [f['mean'][0] + dh, f['mean'][1] + da]
        f['contributions'][0]['Ausfälle'] = dh
        f['contributions'][1]['Ausfälle'] = da
        f['probabilities'] = simulate(f['mean'], pred['noiseSamples'])
        f['absences'] = [{k: a[k] for k in ('player', 'team', 'name', 'status', 'weight', 'reason', 'source', 'effect')} for a in home + away]
    return pred
