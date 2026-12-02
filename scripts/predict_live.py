"""Tägliche Aktualisierung der Prognosen mit den festen Ridge-Parametern aus predictions.json.

Die Modellparameter (runtime: Merkmale, Mittelwerte, Skalen, Gewichte, Achsenabschnitt; bias; noiseSamples)
stammen vom letzten Training. Täglich neu berechnet werden die Merkmalswerte aller Teams aus dem aktuellen
Datenstand, die erwarteten Tore je offenem Spiel, die Beiträge je Merkmalsgruppe und die Wahrscheinlichkeiten.

Exakt nachgebildet (Abweichung 0 gegenüber dem Original): Teamstärke, Heimvorteil & Erholung,
Ergebnishistorie, Abwehr & Ballkontrolle, Tracking & Spielzeit. Näherungsweise (Mittel der Spieltagswerte):
Abschluss & Angriff, Torhüter & Abwehr (≈0,04 Tore), Spieler & HPI (≈0,2 Tore).
"""
import json, math, re, statistics
from collections import defaultdict
from datetime import datetime, timezone

TRACK = {'timeBallPossession', 'timeOnPlayingField', 'distanceTotal', 'speedMax'}


def seconds(v):
    if v is None or isinstance(v, (int, float)):
        return v
    m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?$', v)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + float(m.group(3) or 0)
    if ':' in v:
        s = 0
        for x in v.split(':'):
            s = s * 60 + float(x)
        return s
    try:
        return float(v)
    except ValueError:
        return None


def is_rate(key):
    return 'Accuracy' in key or key in ('speedMax', 'goalKeeperShotsPerGoalsAgainst')


def dt(s):
    return datetime.fromisoformat(s.replace('Z', '')[:19])


def team_profiles(main, rounds, keys):
    """Mittel der Spieltagswerte je Team (Mengen je Spiel, Quoten roh, Tracking aus Spielersummen)."""
    acc = defaultdict(lambda: defaultdict(list))
    for n, rd in rounds.items():
        for row in rd.get('team', []):
            s, g = row['stats'], row['stats'].get('games') or 0
            if not g:
                continue
            for k in keys:
                if k in TRACK:
                    continue
                v = seconds(s.get(k))
                if v is None:
                    continue
                acc[row['team']][k].append(v if is_rate(k) else v / g)
        by_team = defaultdict(list)
        for row in rd.get('field', []):
            if row['stats'].get('games'):
                by_team[row['team']].append(row['stats'])
        for t, rows in by_team.items():
            for k in TRACK & set(keys):
                vals = [seconds(r.get(k)) for r in rows if r.get(k) is not None]
                vals = [v for v in vals if v]
                if vals:
                    acc[t][k].append(max(vals) if k == 'speedMax' else sum(vals))
    return {t: {k: statistics.mean(v) for k, v in d.items() if v} for t, d in acc.items()}


def hpi_profiles(main, rounds):
    entries = defaultdict(list)
    for rd in rounds.values():
        for h in rd.get('hpi', []):
            if h.get('index') and h['index'].get('avg') is not None:
                entries[h['team']['dc_id']].append((h['dc_id'], h['index']['avg'], h.get('position')))
    pos = {r['player']: r['position'] for r in main.get('roster', [])}
    field_stats = defaultdict(list)
    for r in main.get('field', []):
        if pos.get(r['player']) != 'G' and (r['stats'].get('games') or 0) > 0:
            field_stats[r['team']].append(r['stats'])
    out = {}
    for t in set(entries) | set(field_stats):
        f = [e for e in entries[t] if e[2] != 'Goalkeeper']
        k = [e for e in entries[t] if e[2] == 'Goalkeeper']
        byp, byk = defaultdict(list), defaultdict(list)
        for e in f: byp[e[0]].append(e[1])
        for e in k: byk[e[0]].append(e[1])
        pav = sorted((statistics.mean(v) for v in byp.values()), reverse=True)
        fs = field_stats[t]
        goals = sorted(((s.get('goalsScored') or 0) / s['games'] for s in fs), reverse=True)[:3]
        assists = sorted(((s.get('assists') or 0) / s['games'] for s in fs), reverse=True)[:3]
        out[t] = {'hpiField': statistics.mean(e[1] for e in f) if f else None,
                  'hpiTop3': statistics.mean(pav[:3]) if pav else None,
                  'hpiKeeper': max(statistics.mean(v) for v in byk.values()) if byk else None,
                  'hpiSpread': statistics.stdev([e[1] for e in f]) if len(f) > 1 else None,
                  'playerGoalsTop3': sum(goals) if goals else None,
                  'playerAssistsTop3': sum(assists) if assists else None}
    return out


def history(main, team, before):
    rows = []
    for m in main['matches']:
        if m['status'] != 'CONFIRMED' or m.get('heimtore') is None or not m.get('anwurf_utc') or m['anwurf_utc'] >= before:
            continue
        if m['homeId'] == team:
            rows.append((m['heimtore'], m['auswaertstore'], True, m['anwurf_utc']))
        elif m['awayId'] == team:
            rows.append((m['auswaertstore'], m['heimtore'], False, m['anwurf_utc']))
    rows.sort(key=lambda r: r[3])
    return rows


def result_profile(main, team, before):
    h = history(main, team, before)
    if not h:
        return {'n': 0}
    gf, ga = [r[0] for r in h], [r[1] for r in h]
    hg, ag = [r[0] for r in h if r[2]], [r[0] for r in h if not r[2]]
    rest = min(14.0, (dt(before) - dt(h[-1][3])).total_seconds() / 86400)
    return {'n': len(h), 'gf': statistics.mean(gf), 'ga': statistics.mean(ga), 'formGF': statistics.mean(gf[-3:]),
            'formGA': statistics.mean(ga[-3:]), 'goalStd': statistics.stdev(gf) if len(gf) > 1 else None,
            'allowedStd': statistics.stdev(ga) if len(ga) > 1 else None,
            'homeGF': statistics.mean(hg) if hg else None, 'awayGF': statistics.mean(ag) if ag else None, 'rest': rest}


def simulate(mean, noise):
    c = [min(55, max(8, mean[0])), min(55, max(8, mean[1]))]
    h = d = a = 0
    for nh, na in noise:
        x = max(0, math.floor(c[0] + nh + 0.5)); y = max(0, math.floor(c[1] + na + 0.5))
        if x > y: h += 1
        elif x == y: d += 1
        else: a += 1
    n = len(noise)
    return [round(h / n, 5), round(d / n, 5), round(a / n, 5)]


def update(pred, main, data_dir):
    if not pred or 'runtime' not in pred:
        raise ValueError('predictions.json ohne Modellparameter')
    rt = pred['runtime']
    feats = [f[0] for f in rt['features']]
    groups = [f[1] for f in rt['features']]
    keys = sorted({f.split(':', 1)[1] for f in feats if ':' in f and f.split(':', 1)[0] in ('own', 'opp')})
    rounds = {}
    for n in main.get('rounds', []):
        p = data_dir / f'round-{n}.json'
        if p.exists():
            rounds[n] = json.loads(p.read_text(encoding='utf-8'))
    stats = team_profiles(main, rounds, keys)
    hpi = hpi_profiles(main, rounds)
    group_names = list(dict.fromkeys(groups))

    def row_contrib(own, opp, is_home, before):
        ro, rq = result_profile(main, own, before), result_profile(main, opp, before)
        prof = lambda t, r: {**stats.get(t, {}), **hpi.get(t, {}), **{k: v for k, v in r.items() if k not in ('n', 'rest')}}
        po, pq = prof(own, ro), prof(opp, rq)
        out = dict.fromkeys(group_names, 0.0)
        for i, f in enumerate(feats):
            if f == f'attack:{own}' or f == f'defence:{opp}':
                x = 1.0
            elif f.startswith(('attack:', 'defence:')):
                x = 0.0
            elif f == 'home':
                x = 1.0 if is_home else 0.0
            elif f == 'restDiff':
                x = (ro['rest'] - rq['rest']) if ro.get('rest') is not None and rq.get('rest') is not None else None
            elif f == 'sampleOwn':
                x = ro['n']
            elif f == 'sampleOpp':
                x = rq['n']
            else:
                pre, key = f.split(':', 1)
                x = (po if pre == 'own' else pq).get(key)
            if x is None:
                continue
            out[groups[i]] += rt['beta'][i] * (x - rt['center'][i]) / rt['scale'][i]
        return out

    bias = pred.get('bias', [0, 0])
    fixtures = []
    upcoming = [m for m in main['matches'] if m['status'] == 'SCHEDULED' and m.get('anwurf_utc')
                and m.get('homeId') in rt['teams'] and m.get('awayId') in rt['teams']]
    for m in sorted(upcoming, key=lambda m: m['anwurf_utc']):
        date = m['anwurf_utc'][:19]
        ch = row_contrib(m['homeId'], m['awayId'], True, date)
        ca = row_contrib(m['awayId'], m['homeId'], False, date)
        mean = [rt['intercept'] + bias[0] + sum(ch.values()), rt['intercept'] + bias[1] + sum(ca.values())]
        fixtures.append({'probabilities': simulate(mean, pred['noiseSamples']), 'id': m['spiel_id'], 'home': m['homeId'],
                         'away': m['awayId'], 'date': date, 'round': m['spieltag'], 'mean': mean,
                         'contributions': [ch, ca], 'intercept': rt['intercept'], 'bias': bias})
    pred = dict(pred)
    pred['fixtures'] = fixtures
    pred['version'] = main['meta']['version']
    pred['cutoff'] = main['meta']['abruf_utc'][:19]
    pred['finishedGames'] = main['counts']['finished']
    live = dict(pred.get('liveUpdate') or {})
    live['updatedAt'] = main['meta']['abruf_utc']
    live['method'] = ('Aktuelle Ergebnisse, Statistikprofile und HPI-Werte; feste Ridge-Parameter und historische '
                      'Streuungskalibrierung vom Trainingsstand (tägliche Neuberechnung im GitHub-Workflow).')
    pred['liveUpdate'] = live
    return pred
