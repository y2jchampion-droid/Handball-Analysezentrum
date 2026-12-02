"""Ableitungen aus den Sportradar-Spielberichten (match-reports/*.json).

Alle Funktionen sind rein: Sie bekommen die geladenen Spielberichte und main.json
und geben die Datenstrukturen zurück, die die Seite erwartet.
"""
from collections import Counter, defaultdict

ZONE_KIND = {'six_meter_left': 'six', 'six_meter_centre': 'six', 'six_meter_right': 'six',
             'nine_meter_left': 'nine', 'nine_meter_centre': 'nine', 'nine_meter_right': 'nine',
             'wing_left': 'wing', 'wing_right': 'wing', 'back_court': 'back'}
SHOT_KIND = {'breakthrough': 'breakthrough', 'pivot': 'pivot', 'fast_break': 'fast', 'direct_free_throw': 'free'}


def goal_kind(e):
    if e.get('method') == 'penalty':
        return 'seven'
    if e.get('shot_type') in SHOT_KIND:
        return SHOT_KIND[e['shot_type']]
    return ZONE_KIND.get(e.get('zone') or 'unknown', 'unknown')


def side_team(report, side):
    for c in report['sport_event']['competitors']:
        if c['qualifier'] == side:
            return c['id']


def sorted_reports(reports):
    return sorted(reports, key=lambda r: (r['sport_event']['start_time'], r['sport_event']['id']))


def id_maps(main):
    """HBL-UUID -> Sportradar-ID für Teams und Spieler (über die HPI-Daten)."""
    teams, players = {}, {}
    for h in main.get('hpi', []) + main.get('crunch', []):
        t = h.get('team') or {}
        if t.get('dc_id') and t.get('sportradar_id'):
            teams[t['dc_id']] = 'sr:competitor:%s' % t['sportradar_id']
        if h.get('dc_id') and h.get('sr_id'):
            players[h['dc_id']] = 'sr:player:%s' % h['sr_id']
    return teams, players


def assist_network(reports, main, season_id):
    reports = sorted_reports(reports)
    team_map, player_map_all = id_maps(main)
    teams, players, goals, coverage = {}, {}, [], {}
    for r in reports:
        ev = r['sport_event']
        gid = ev['id']
        for c in ev['competitors']:
            teams[c['id']] = c['name']
        home, away = side_team(r, 'home'), side_team(r, 'away')
        linked = 0
        last = [0, 0]
        for e in r.get('timeline', []):
            if e['type'] != 'score_change':
                continue
            team = home if e.get('competitor') == 'home' else away
            scorer = (e.get('scorer') or {}).get('id')
            if e.get('scorer'):
                players[scorer] = e['scorer']['name']
            assist = None
            for a in e.get('assists') or []:
                if a.get('type', 'primary') == 'primary':
                    assist = a['id']; players[assist] = a['name']; break
            if assist and scorer:
                linked += 1
            last = [max(last[0], e.get('home_score') or 0), max(last[1], e.get('away_score') or 0)]
            goals.append({'game': gid, 'event': e['id'], 'team': team, 'clock': e.get('match_clock'),
                          'scorer': scorer, 'assist': assist, 'zone': e.get('zone') or 'unknown', 'kind': goal_kind(e)})
        st = r['sport_event_status']
        coverage[gid] = {'date': ev['start_time'][:10], 'home': home, 'away': away,
                         'official_score': [st.get('home_score'), st.get('away_score')],
                         'timeline_score': last, 'linked_goals': linked}
    p2p, p2z = Counter(), Counter()
    for g in goals:
        if g['assist'] and g['scorer']:
            p2p[(g['team'], g['assist'], g['scorer'])] += 1
            p2z[(g['team'], g['assist'], g['zone'])] += 1
    used = {g['assist'] for g in goals if g['assist']} | {g['scorer'] for g in goals if g['scorer']}
    player_map = {dc: sr for dc, sr in player_map_all.items() if sr in used}
    roster_pos = {r['player']: r['position'] for r in main.get('roster', [])}
    roles = {sr: roster_pos[dc] for dc, sr in player_map.items() if roster_pos.get(dc)}
    order = lambda c: sorted(c.items(), key=lambda kv: -kv[1])
    return {
        'season': season_id, 'teams': teams, 'players': players, 'games': [r['sport_event']['id'] for r in reports],
        'goals': goals,
        'player_to_player': [{'team': t, 'assist': a, 'count': n, 'scorer': s} for (t, a, s), n in order(p2p)],
        'player_to_zone': [{'team': t, 'assist': a, 'count': n, 'zone': z} for (t, a, z), n in order(p2z)],
        'game_coverage': coverage,
        'teamMap': {dc: sr for dc, sr in team_map.items() if sr in teams},
        'playerMap': player_map, 'roles': roles,
    }


def half_scores(reports, main, team_map):
    """Halbzeitstände je HBL-Spiel-ID (Zuordnung über Teams und Datum)."""
    inv = {v: k for k, v in team_map.items()}
    by_key = {}
    for m in main.get('matches', []):
        if m.get('anwurf_utc'):
            by_key[(m['homeId'], m['awayId'])] = m['spiel_id']
    games = {}
    for r in reports:
        ps = [p for p in r['sport_event_status'].get('period_scores', []) if p.get('type') == 'regular_period']
        if len(ps) < 2:
            continue
        h, a = inv.get(side_team(r, 'home')), inv.get(side_team(r, 'away'))
        sid = by_key.get((h, a))
        if sid:
            games[sid] = {'home1': ps[0]['home_score'], 'away1': ps[0]['away_score'],
                          'home2': ps[1]['home_score'], 'away2': ps[1]['away_score']}
    return games


def report_index(reports):
    out = []
    for r in sorted(reports, key=lambda r: r['sport_event']['start_time'], reverse=True):
        ev, st = r['sport_event'], r['sport_event_status']
        out.append({'id': ev['id'], 'date': ev['start_time'],
                    'home': next(c['name'] for c in ev['competitors'] if c['qualifier'] == 'home'),
                    'away': next(c['name'] for c in ev['competitors'] if c['qualifier'] == 'away'),
                    'round': (ev.get('sport_event_context', {}).get('round') or {}).get('number'),
                    'score': [st.get('home_score'), st.get('away_score')]})
    return out


def clock_seconds(e):
    c = e.get('match_clock')
    if not c:
        return None
    m, s = c.split(':')
    return int(m) * 60 + int(s)


SHOT_EVENTS = {'score_change': 'Tor', 'shot_saved': 'Parade', 'shot_off_target': 'Vorbei', 'shot_blocked': 'Block'}


def situations(reports):
    reports = sorted_reports(reports)
    games, shots, names, seqs = [], [], {}, []
    for gi, r in enumerate(reports):
        ev = r['sport_event']
        home, away = side_team(r, 'home'), side_team(r, 'away')
        hn = next(c['name'] for c in ev['competitors'] if c['qualifier'] == 'home')
        an = next(c['name'] for c in ev['competitors'] if c['qualifier'] == 'away')
        games.append([ev['id'], hn, an, home, away])
        tl = sorted((e for e in r.get('timeline', []) if clock_seconds(e) is not None),
                    key=lambda e: (clock_seconds(e), e['id']))
        h = a = 0
        goals = []
        for e in tl:
            t, side = clock_seconds(e), e.get('competitor')
            typ = e['type']
            for p in [e.get('scorer'), e.get('player')] + (e.get('players') or []) + (e.get('assists') or []):
                if p and p.get('id') and p.get('name'):
                    names[p['id']] = ' '.join(reversed(p['name'].split(', ')))
            if typ in SHOT_EVENTS or typ == 'seven_m_missed':
                ishome = 1 if side == 'home' else 0
                if typ == 'score_change':
                    who = (e.get('scorer') or {}).get('id')
                    goalie = next((p['id'] for p in e.get('players') or [] if p.get('type') == 'goalkeeper'), None)
                    kind = 'penalty' if e.get('method') == 'penalty' else (e.get('shot_type') or 'unknown')
                    outcome = 'Tor'
                elif typ == 'seven_m_missed':
                    who = (e.get('player') or {}).get('id')
                    goalie = next((p['id'] for p in e.get('players') or [] if p.get('type') in ('saved', 'goalkeeper')), None)
                    kind, outcome = 'penalty', ('Parade' if goalie else 'Vorbei')
                else:
                    who = (e.get('player') or {}).get('id')
                    goalie = next((p['id'] for p in e.get('players') or [] if p.get('type') == 'saved'), None)
                    kind, outcome = (e.get('shot_type') or 'unknown'), SHOT_EVENTS[typ]
                shots.append([gi, str(e['id']), t, ishome, h, a, who, goalie, kind, outcome])
                if typ == 'score_change':
                    goals.append((t, side, str(e['id'])))
                    h, a = e.get('home_score', h), e.get('away_score', a)
        # Ereignisfolgen: nächstes Tor innerhalb von zehn Sekunden
        for e in tl:
            typ = e['type']
            if not (typ in ('technical_ball_fault', 'technical_rule_fault', 'timeout', 'shot_saved') and e.get('competitor')):
                continue
            t = clock_seconds(e)
            end = 1800 if t <= 1800 else 3600
            if t + 10 > end:
                continue
            side = e['competitor']
            if typ == 'shot_saved':  # Parade gehört der verteidigenden Mannschaft
                side = 'home' if side == 'away' else 'away'
            team = home if side == 'home' else away
            nxt = next((g for g in goals if t < g[0] <= t + 10 or (g[0] == t and int(g[2]) > e['id'])), None)
            seqs.append([gi, team, typ, str(e['id']), t,
                         None if not nxt else nxt[1] == side, nxt[2] if nxt else None])
    return {'games': games, 'shots': shots, 'names': names, 'sequences': seqs}


ACTION = ('score_change', 'shot_saved', 'shot_off_target', 'shot_blocked', 'seven_m_missed',
          'technical_ball_fault', 'technical_rule_fault')
SHOTS = ('score_change', 'shot_saved', 'shot_off_target', 'shot_blocked', 'seven_m_missed')


def _r(x, n=4):
    return None if x is None else round(x, n)


def _per(n, g):
    return _r(n / g) if g else None


def _shot_info(e):
    """(Werfer, Torhüter, Tor?, Parade?, Zone, Siebenmeter?, Wurfart)"""
    typ = e['type']
    if typ == 'score_change':
        who = (e.get('scorer') or {}).get('id')
        gk = next((p['id'] for p in e.get('players') or [] if p.get('type') == 'goalkeeper'), None)
        pen = e.get('method') == 'penalty'
        return who, gk, True, False, ('seven' if pen else (e.get('zone') or 'unknown')), pen, e.get('shot_type')
    who = (e.get('player') or {}).get('id')
    gk = next((p['id'] for p in e.get('players') or [] if p.get('type') in ('saved', 'goalkeeper')), None)
    pen = typ == 'seven_m_missed'
    saved = typ == 'shot_saved' or (pen and gk is not None)
    if typ != 'shot_saved' and not pen:
        gk = None
    return who, gk, False, saved, ('seven' if pen else 'unknown'), pen, e.get('shot_type')


def timeline_stats(reports, main, official_date=None):
    reports = sorted_reports(reports)
    team_map, player_map = id_maps(main)
    inv_team = {v: k for k, v in team_map.items()}
    hbl_team = {t['team']: t['stats'] for t in main.get('team', [])}
    teams, players, bt_teams, bt_players, zones, report_matches = {}, {}, {}, {}, {}, {}

    def T(tid, name):
        return teams.setdefault(tid, {'name': name, 'games': 0, 'sum': defaultdict(float),
                                      'timeout': {'goals': 0, 'known': 0, 'unknown': 0, 'total': 0},
                                      'postSave': {'goalsFor': 0, 'goalsAgainst': 0, 'unresolved': 0, 'total': 0},
                                      'attack': {'seconds': 0, 'count': 0},
                                      'phaseGoals': [0] * 6, 'phaseAgainst': [0] * 6, 'duels': {}})

    def P(pid, name, tid):
        return players.setdefault(pid, {'name': name, 'team': tid, 'games': 0, 'penaltiesWon': 0, 'directTurnoverGoals': 0,
                                        'errors': 0, 'phaseGoals': [0] * 6, 'phaseAssists': [0] * 6, 'phaseShots': [0] * 6,
                                        'phaseSaves': [0] * 6, 'goalkeeper': False, 'goalTypes': Counter(), 'duels': {},
                                        'asKeeper': {}, 'byGame': {}})

    def duel(store, a, b, goal):
        d = store.setdefault(a, {}).setdefault(b, {'saves': 0, 'goals': 0})
        d['goals' if goal else 'saves'] += 1

    def bt(store, key, rnd, goals=0, attempts=0, game=False):
        row = store.setdefault(key, {'season': {'goals': 0, 'attempts': 0, 'games': 0}})
        for k in ('season', str(rnd)):
            x = row.setdefault(k, {'goals': 0, 'attempts': 0, 'games': 0})
            x['goals'] += goals; x['attempts'] += attempts; x['games'] += 1 if game else 0

    for r in reports:
        ev = r['sport_event']
        gid = ev['id']
        rnd = (ev.get('sport_event_context', {}).get('round') or {}).get('number')
        sides = {c['qualifier']: c for c in ev['competitors']}
        tid = {s: sides[s]['id'] for s in sides}
        report_matches[tid['home'] + '|' + tid['away']] = gid
        seen = set()
        st = r['sport_event_status']
        score = {'home': st.get('home_score') or 0, 'away': st.get('away_score') or 0}
        for comp in r.get('statistics', {}).get('totals', {}).get('competitors', []):
            side = comp['qualifier']
            t = T(comp['id'], comp['name'])
            t['games'] += 1
            s = comp.get('statistics', {})
            for k in ('assists', 'seven_m_goals', 'blocks', 'steals', 'technical_fouls', 'suspensions', 'yellow_cards', 'red_cards'):
                t['sum'][k] += s.get(k) or 0
            t['sum']['goals'] += score[side]
            t['sum']['conceded'] += score['away' if side == 'home' else 'home']
            bt(bt_teams, comp['id'], rnd, game=True)
            for pl in comp.get('players', []):
                P(pl['id'], pl['name'], comp['id'])
                seen.add((pl['id'], comp['id']))
        tl = sorted((e for e in r.get('timeline', []) if clock_seconds(e) is not None),
                    key=lambda e: (clock_seconds(e), e['id']))
        for e in tl:
            if e.get('competitor') in tid:
                for pp in [e.get('scorer'), e.get('player')] + (e.get('players') or []) + (e.get('assists') or []):
                    if pp and pp.get('id') and pp.get('type') not in ('goalkeeper', 'saved', 'blocked'):
                        P(pp['id'], pp.get('name', ''), tid[e['competitor']]); seen.add((pp['id'], tid[e['competitor']]))
        for pid_, team_ in seen:
            p = players[pid_]
            p['games'] += 1
            p['byGame'][gid] = {'penaltiesWon': 0, 'directTurnoverGoals': 0}
            bt(bt_players, team_ + '|' + pid_, rnd, game=True)
        for i, e in enumerate(tl):
            typ, side = e['type'], e.get('competitor')
            if not side:
                continue
            other = 'away' if side == 'home' else 'home'
            t = clock_seconds(e)
            ph = min(5, max(0, t - 1) // 600)
            end = 1800 if t <= 1800 else 3600
            team, opp = tid[side], tid[other]
            pid = (e.get('player') or {}).get('id')
            if typ in SHOTS:
                who, gk, goal, saved, zone, pen, stype = _shot_info(e)
                if who and who in players:
                    p = players[who]
                    p['phaseShots'][ph] += 1
                    z = zones.setdefault(team + '|' + who, {}).setdefault(zone, {'shots': 0, 'goals': 0})
                    z['shots'] += 1; z['goals'] += 1 if goal else 0
                    if goal:
                        p['phaseGoals'][ph] += 1
                        p['goalTypes'][goal_kind(e)] += 1
                if stype == 'breakthrough' and not pen:
                    bt(bt_teams, team, rnd, goals=int(goal), attempts=1)
                    if who:
                        bt(bt_players, team + '|' + who, rnd, goals=int(goal), attempts=1)
                if gk and (goal or saved) and who:
                    duel(T(opp, sides[other]['name'])['duels'], gk, who, goal)
                    if who in players:
                        players[who]['duels'].setdefault(gk, {'saves': 0, 'goals': 0})['goals' if goal else 'saves'] += 1
                    if gk in players:
                        players[gk]['asKeeper'].setdefault(who, {'saves': 0, 'goals': 0})['goals' if goal else 'saves'] += 1
                        players[gk]['goalkeeper'] = True
                        if saved:
                            players[gk]['phaseSaves'][ph] += 1
                if goal:
                    teams[team]['phaseGoals'][ph] += 1
                    teams[opp]['phaseAgainst'][ph] += 1
                    for a in e.get('assists') or []:
                        if a.get('type', 'primary') == 'primary' and a['id'] in players:
                            players[a['id']]['phaseAssists'][ph] += 1
                if saved:  # Folge nach eigener Parade
                    ps = teams[opp]['postSave']; ps['total'] += 1
                    nx = next((f for f in tl[i + 1:] if f['type'] == 'score_change' and clock_seconds(f) <= end), None)
                    if not nx: ps['unresolved'] += 1
                    elif nx['competitor'] == other: ps['goalsFor'] += 1
                    else: ps['goalsAgainst'] += 1
            if typ == 'seven_m_awarded' and pid in players:
                players[pid]['penaltiesWon'] += 1
                if gid in players[pid]['byGame']:
                    players[pid]['byGame'][gid]['penaltiesWon'] += 1
            if typ in ('technical_ball_fault', 'technical_rule_fault') and pid in players:
                players[pid]['errors'] += 1
            if typ == 'timeout':
                to = teams[team]['timeout']; to['total'] += 1
                nx = next((f for f in tl[i + 1:] if f['type'] in ACTION and f.get('competitor') and clock_seconds(f) <= end), None)
                if nx and nx['competitor'] == side:
                    to['known'] += 1; to['goals'] += nx['type'] == 'score_change'
                else:
                    to['unknown'] += 1
            # Direkte Tore nach Ballgewinn (eigener Steal oder technischer Ballfehler des Gegners)
            if typ in ('steal', 'technical_ball_fault'):
                gain = side if typ == 'steal' else other
                for f in tl[i + 1:]:
                    if clock_seconds(f) > t + 10:
                        break
                    if f['type'] == 'score_change':
                        if f['competitor'] == gain:
                            teams[tid[gain]]['sum']['directTurnover'] += 1
                            sc = (f.get('scorer') or {}).get('id')
                            if sc in players:
                                players[sc]['directTurnoverGoals'] += 1
                                if gid in players[sc]['byGame']:
                                    players[sc]['byGame'][gid]['directTurnoverGoals'] += 1
                        break
            # Angriffsdauer: vom Gegentor bis zur ersten eigenen Aktion
            if typ == 'score_change':
                for f in tl[i + 1:]:
                    if clock_seconds(f) > end:
                        break
                    if f.get('competitor') and f['type'] in ACTION + ('steal',):
                        if (f['competitor'] == other) != (f['type'] == 'steal'):
                            a = teams[opp]['attack']; a['count'] += 1; a['seconds'] += clock_seconds(f) - t
                        break

    # HPI und Crunchtime je Team
    hpi_team, crunch_team = defaultdict(list), defaultdict(list)
    for h in main.get('hpi', []):
        if h.get('index') and h['team'].get('sportradar_id'):
            hpi_team['sr:competitor:%s' % h['team']['sportradar_id']].append(h['index']['avg'])
    for h in main.get('crunch', []):
        if h.get('crunchtime') and h['team'].get('sportradar_id'):
            crunch_team['sr:competitor:%s' % h['team']['sportradar_id']].append(h['crunchtime'])
    out_teams = {}
    for tidx, t in teams.items():
        g, s = t['games'], t['sum']
        hb = hbl_team.get(inv_team.get(tidx), {})
        hg = hb.get('games') or 0
        btt = bt_teams.get(tidx, {}).get('season', {})
        cr = crunch_team.get(tidx, [])
        m = {'goals': _per(s['goals'], g), 'conceded': _per(s['conceded'], g), 'assists': _per(s['assists'], g),
             'sevenGoals': _per(s['seven_m_goals'], g), 'blocks': _per(s['blocks'], g), 'steals': _per(s['steals'], g),
             'errors': _per(s['technical_fouls'], g), 'directTurnoverGoals': _per(s['directTurnover'], g),
             'suspensions': _per(s['suspensions'], g), 'yellow': _per(s['yellow_cards'], g), 'red': _per(s['red_cards'], g)}
        for key, src in (('wing', 'wing'), ('nine', 'nineMetre'), ('pivot', 'pivot'), ('fast', 'fastBreak')):
            m[key + 'Goals'] = _per(hb.get(src + 'GoalsScored') or 0, hg) if hg else None
            m[key + 'Pct'] = _r(hb.get(src + 'ShootingAccuracy'), 5)
        m['breakthroughGoals'] = _per(btt.get('goals', 0), g)
        m['breakthroughPct'] = _r(100 * btt['goals'] / btt['attempts'], 4) if btt.get('attempts') else None
        m['shootPct'] = _r(hb.get('shootingAccuracy'))
        m['savePct'] = _r(hb.get('goalKeeperSaveAccuracy'))
        m['sevenPct'] = _r(hb.get('sevenMetreShootingAccuracy'))
        m['timeoutPct'] = _r(100 * t['timeout']['goals'] / t['timeout']['known']) if t['timeout']['known'] else None
        m['attackSeconds'] = _r(t['attack']['seconds'] / t['attack']['count']) if t['attack']['count'] else None
        m['crunch'] = _r(sum(c['sum'] for c in cr) / sum(c['matchdays'] for c in cr)) if cr and sum(c['matchdays'] for c in cr) else None
        hp = hpi_team.get(tidx, [])
        m['hpi'] = _r(sum(hp) / len(hp)) if hp else None
        out_teams[tidx] = {'name': t['name'], 'games': g, 'metrics': m, 'timeout': t['timeout'], 'postSave': t['postSave'],
                           'attack': t['attack'], 'phaseGoals': t['phaseGoals'], 'phaseAgainst': t['phaseAgainst'], 'duels': t['duels']}
    keepers = {player_map[r['player']] for r in main.get('roster', []) if r.get('position') == 'G' and r['player'] in player_map}
    for pid_, p in players.items():
        p['goalTypes'] = dict(p['goalTypes'])
        if pid_ in keepers:
            p['goalkeeper'] = True
    latest = max((r['sport_event']['start_time'] for r in reports), default=None)
    return {'games': len(reports), 'latest': latest, 'officialDate': official_date or main.get('meta', {}).get('abruf_utc'),
            'teamMap': {k: v for k, v in team_map.items() if v in teams},
            'playerMap': {k: v for k, v in player_map.items() if v in players},
            'teams': out_teams, 'players': players,
            'breakthroughs': {'teams': bt_teams, 'players': bt_players}, 'shotZones': zones, 'reportMatches': report_matches}
