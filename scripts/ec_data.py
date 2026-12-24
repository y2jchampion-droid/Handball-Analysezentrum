"""Europapokal (EHF Champions League, EHF European League, Männer) aus Sportradar für die 7Scouting-Seite.

Schreibt site/data/ec/cl.json und site/data/ec/el.json (Spiele, Tabellen, Teams, Spieler mit Saisonwerten,
7S-Index, xG, Spielphasen, Torzonen) sowie die Spielverläufe nach site/data/ec/reports/<id>.json.

    SPORTRADAR_KEY=… python3 scripts/ec_data.py          # Daten holen und aufbereiten
    python3 scripts/ec_data.py --offline                  # nur aus vorhandenen Dateien neu aufbereiten
"""
import json, os, sys, time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import xg_events as X  # noqa: E402
import s7_index as S7  # noqa: E402
import gk_minutes as GK  # noqa: E402

DATA = ROOT / 'site' / 'data'; EC = DATA / 'ec'; REP = EC / 'reports'
EC.mkdir(exist_ok=True); REP.mkdir(exist_ok=True)
COMPS = {'cl': ('sr:competition:30', 'EHF Champions League'), 'el': ('sr:competition:59', 'EHF European League'), 'wm': ('sr:competition:77', 'Handball-WM 2027')}
FRIENDLIES = 'sr:competition:867'  # Int. Friendly Games: Vorbereitungsspiele der WM-Teams
PLACEHOLDER = __import__('re').compile(r'^[A-H]\d$|^(Winner|Loser|W|L)\b|^\d')
OFFLINE = '--offline' in sys.argv
NOW = datetime.now(timezone.utc)
cfg = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
LEVEL = next(iter(cfg['leagues'].values()))['sportradar']['access_level']
BASE = f'https://api.sportradar.com/handball/{LEVEL}/v2/en'
CALLS = [0]


def get(path):
    import requests
    for i in range(5):
        r = requests.get(BASE + path, headers={'x-api-key': os.environ['SPORTRADAR_KEY']}, timeout=60)
        CALLS[0] += 1; time.sleep(1.25)
        if r.status_code == 429:
            print(f'API: 429 bei {path.split("?")[0]} (Versuch {i + 1})'); time.sleep(4 + 4 * i); continue
        if r.status_code in (403, 404):
            return None
        r.raise_for_status()
        return r.json()
    return None


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:
        return default


def jdump(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


# ------------------------------------------------------------------ Positionen
def pos_code(t):
    if (t or '').upper() in ('G', 'LW', 'RW', 'LB', 'RB', 'CB', 'P'):
        return t.upper()
    t = (t or '').lower().replace('_', ' ')
    if 'goal' in t or 'keeper' in t: return 'G'
    if 'wing' in t: return 'LW' if 'left' in t else 'RW' if 'right' in t else 'W'
    if 'back' in t: return 'LB' if 'left' in t else 'RB' if 'right' in t else 'CB'
    if 'centre' in t or 'center' in t or 'playmaker' in t: return 'CB'
    if 'pivot' in t or 'line' in t or 'circle' in t: return 'P'
    return None


main = jload(DATA / 'main.json')
tl = jload(DATA / 'timeline-stats.json')
SR2HBL_TEAM = {v: k for k, v in (tl.get('teamMap') or {}).items()}
SR2HBL_PL, HBLPOS = X._maps(main)
HBL_ROSTER = {(r['player']): r for r in main.get('roster', [])}
HBL_TEAMS = {t['id']: t['name'] for t in main['teams']}
R_HBL = X.rates(main)
# Würfe ohne Wurfart von Spielern ohne bekannte Position: gewichtete Quote aller Würfe ohne Wurfart
w = {k: R_HBL[k]['attempts'] for k in ('wing', 'back', 'pivotPos') if k in R_HBL}
R_HBL['other'] = {'conv': sum(R_HBL[k]['conv'] * n for k, n in w.items()) / sum(w.values()),
                  'goalOnTarget': sum(R_HBL[k]['goalOnTarget'] * n for k, n in w.items()) / sum(w.values()), 'attempts': sum(w.values())}
MODEL = S7.fit()
jdump(EC / 's7-model.json', MODEL)


def category(e, who, POS):
    if e.get('method') == 'penalty' or e.get('type') == 'seven_m_missed':
        return 'sevenMetre'
    st = e.get('shot_type')
    for a, b in (('fast_break', 'fastBreak'), ('pivot', 'pivot'), ('breakthrough', 'breakthrough'), ('direct_free_throw', 'freeThrow')):
        if st == a: return b
    p = POS.get(who)
    return 'wing' if p in ('LW', 'RW', 'W') else 'back' if p in ('LB', 'CB', 'RB') else 'pivotPos' if p == 'P' else 'other'


def sec(c):
    a, b = (c or '0:0').split(':'); return int(a) * 60 + int(b)


# ------------------------------------------------------------------ Abruf
def fetch(key):
    cid, cname = COMPS[key]
    cache = jload(EC / f'{key}-raw.json', {})
    if OFFLINE:
        return cache
    seasons = (get(f'/competitions/{cid}/seasons.json') or {}).get('seasons', [])
    if not seasons:
        print(f'{cname}: keine Saisons von Sportradar erhalten, nutze gespeicherte Daten'); return cache
    season = sorted(seasons, key=lambda s: s.get('start_date', ''))[-1]
    sid = season['id']
    info = get(f'/seasons/{sid}/info.json') or {}
    standings = get(f'/seasons/{sid}/standings.json') or {}
    comp = get(f'/seasons/{sid}/competitors.json') or {}
    items, start = [], 0
    while True:
        page = (get(f'/seasons/{sid}/summaries.json?start={start}&limit=100') or {}).get('summaries', [])
        items += page
        if len(page) < 100:
            break
        start += 100
    teams = comp.get('season_competitors') or comp.get('competitors') or []
    profiles = cache.get('profiles', {}) if cache.get('season', {}).get('id') == sid else {}
    for t in teams:
        if PLACEHOLDER.search(t.get('name', '')):
            continue
        old = profiles.get(t['id'])
        if old and (NOW - datetime.fromisoformat(old['fetched'])) < timedelta(days=7):
            continue
        pr = get(f'/competitors/{t["id"]}/profile.json')
        if pr:
            profiles[t['id']] = {'fetched': NOW.isoformat(), 'players': [{k: p.get(k) for k in ('id', 'name', 'type', 'jersey_number', 'date_of_birth', 'nationality', 'country_code', 'height', 'weight')} for p in pr.get('players', [])],
                                 'manager': (pr.get('manager') or {}).get('name'), 'venue': (pr.get('venue') or {}).get('name')}
    for sm in items:
        ev, st = sm['sport_event'], sm.get('sport_event_status', {})
        if st.get('status') != 'closed':
            continue
        num = ev['id'].rsplit(':', 1)[-1]; f = REP / f'{num}.json'
        if f.exists() and (NOW - datetime.fromisoformat(ev['start_time'])) > timedelta(days=2):
            continue
        rep = get(f'/sport_events/{ev["id"]}/timeline.json')
        if rep:
            jdump(f, {'sport_event': rep.get('sport_event'), 'sport_event_status': rep.get('sport_event_status'), 'timeline': rep.get('timeline', [])})
    prep = fetch_prep({t['id'] for t in teams} | {t.get('name') for t in teams if not PLACEHOLDER.search(t.get('name', ''))}, cache.get('prep', [])) if key == 'wm' else []
    raw = {'season': season, 'info': info, 'standings': standings, 'competitors': teams, 'summaries': items, 'profiles': profiles, 'prep': prep, 'fetched': NOW.isoformat()}
    jdump(EC / f'{key}-raw.json', raw)
    return raw


def fetch_prep(team_ids, old):
    """Länderspiele der WM-Teams vor dem Turnier (Int. Friendly Games, ab November), mit Spielverlauf, falls vorhanden."""
    out, seen = [], set(); n_all = 0
    ss = (get(f'/competitions/{FRIENDLIES}/seasons.json') or {}).get('seasons', [])
    print(f'Vorbereitung: {len(ss)} Saisons Int. Friendly Games, {len(team_ids)} WM-Teams')
    for s in ss:
        if s.get('end_date', '') < '2026-11-01':
            continue
        start = 0
        while True:
            page = (get(f"/seasons/{s['id']}/summaries.json?start={start}&limit=100") or {}).get('summaries', [])
            n_all += len(page)
            if page and start == 0: print('  ', s.get('name'), len(page), 'Spiele, z. B.', ' · '.join(f"{x['sport_event'].get('start_time','')[:10]} {'–'.join(c.get('name','') for c in x['sport_event'].get('competitors',[]))}" for x in page[-3:]))
            for sm in page:
                ev = sm['sport_event']
                if not ('2026-11-01' <= ev.get('start_time', '')[:10] <= '2027-01-12'):
                    continue
                if not any(c['id'] in team_ids or c.get('name') in team_ids for c in ev.get('competitors', [])) or ev['id'] in seen:
                    continue
                seen.add(ev['id']); out.append(sm)
                stt = sm.get('sport_event_status', {})
                num = ev['id'].rsplit(':', 1)[-1]; f = REP / f'{num}.json'
                if stt.get('status') == 'closed' and not f.exists():
                    rep = get(f'/sport_events/{ev["id"]}/timeline.json')
                    if rep and rep.get('timeline'):
                        jdump(f, {'sport_event': rep.get('sport_event'), 'sport_event_status': rep.get('sport_event_status'), 'timeline': rep.get('timeline', [])})
            if len(page) < 100:
                break
            start += 100
    print(f'Vorbereitung: {n_all} Länderspiele gelesen, {len(out)} mit WM-Teams im Zeitraum')
    return out or old


def timeline_stats(rep, cs):
    """Spielerwerte aus dem Spielverlauf, wenn Sportradar keine Spielerstatistik liefert (z. B. WM): gleiche Schlüssel wie die Sportradar-Statistik."""
    side_id = {k: v['id'] for k, v in cs.items()}
    P = defaultdict(lambda: defaultdict(float)); team = {}
    def add(pid, k, n=1):
        if pid: P[pid][k] += n
    for e in rep.get('timeline', []):
        c = e.get('competitor'); pl = (e.get('player') or {}).get('id')
        if e['type'] == 'score_change':
            sc = (e.get('scorer') or {}).get('id')
            if sc:
                team[sc] = side_id.get(c); add(sc, 'goals_scored'); add(sc, 'shots')
                add(sc, 'seven_m_goals' if e.get('shot_type') == 'penalty' else 'field_goals')
            for a in e.get('assists') or []:
                team[a['id']] = side_id.get(c); add(a['id'], 'assists')
        elif e['type'] in ('shot_saved', 'shot_off_target', 'shot_blocked', 'seven_m_missed'):
            for q in e.get('players') or ([e['player']] if e.get('player') else []):
                if q.get('type') in ('shot', None):
                    team[q['id']] = side_id.get(c); add(q['id'], 'shots')
                elif q.get('type') == 'saved':
                    team[q['id']] = side_id.get('away' if c == 'home' else 'home'); add(q['id'], 'saves')
                elif q.get('type') == 'blocked':
                    team[q['id']] = side_id.get('away' if c == 'home' else 'home'); add(q['id'], 'blocks')
        elif e['type'] in ('technical_ball_fault', 'technical_rule_fault') and pl:
            team[pl] = side_id.get(c); add(pl, 'technical_fouls')
        elif e['type'] == 'steal' and pl:
            team[pl] = side_id.get(c); add(pl, 'steals')
        elif e['type'] == 'suspension' and pl:
            team[pl] = side_id.get(c); add(pl, 'suspensions')
        elif e['type'] in ('yellow_card', 'red_card') and pl:
            team[pl] = side_id.get(c); add(pl, e['type'] + 's')
    names = {}
    for e in rep.get('timeline', []):
        for q in [e.get('player'), e.get('scorer'), *(e.get('players') or []), *(e.get('assists') or [])]:
            if q and q.get('id'): names[q['id']] = q.get('name')
    comps = []
    for side, tid in side_id.items():
        ps = [{'id': pid, 'name': names.get(pid), 'statistics': dict(st)} for pid, st in P.items() if team.get(pid) == tid]
        tot = defaultdict(float)
        for q in ps:
            for k, v in q['statistics'].items(): tot[k] += v
        comps.append({'id': tid, 'statistics': dict(tot), 'players': ps})
    return {'totals': {'competitors': comps}}


# ------------------------------------------------------------------ Aufbereitung
def build(key, raw):
    if not raw:
        return None
    cname = COMPS[key][1]
    POS, PINFO = {}, {}
    for tid, pr in (raw.get('profiles') or {}).items():
        for p in pr['players']:
            POS[p['id']] = pos_code(p.get('type')); PINFO[p['id']] = dict(p, team=tid)
    for sr, hbl in SR2HBL_PL.items():  # HBL-Positionen haben Vorrang, wenn Sportradar keine liefert
        if not POS.get(sr) and HBLPOS.get(hbl):
            POS[sr] = HBLPOS[hbl]
    teams = {}
    for t in raw.get('competitors', []):
        teams[t['id']] = {'id': t['id'], 'name': t['name'], 'abbr': t.get('abbreviation'), 'country': t.get('country_code') or t.get('country'), 'hbl': SR2HBL_TEAM.get(t['id'])}
    # Gruppen
    groups = {}
    for stg in (raw.get('info') or {}).get('stages', []):
        for g in stg.get('groups', []):
            groups[g['id']] = {'id': g['id'], 'name': g.get('group_name') or g.get('name'), 'phase': stg.get('phase'), 'type': stg.get('type'),
                               'teams': [c['id'] for c in g.get('competitors', [])]}
    tables = {}
    for s in (raw.get('standings') or {}).get('standings', []):
        tables[s['type']] = [{'group': g.get('id'), 'name': g.get('group_name') or g.get('name'), 'rows': [
            {'team': r['competitor']['id'], 'rank': r.get('rank'), 'p': r.get('played'), 'w': r.get('win'), 'd': r.get('draw'), 'l': r.get('loss'),
             'gf': r.get('goals_for'), 'ga': r.get('goals_against'), 'diff': r.get('goals_diff'), 'pts': r.get('points'), 'outcome': r.get('current_outcome')}
            for r in g.get('standings', [])]} for g in s.get('groups', [])]
        for g in s.get('groups', []):
            for r in g.get('standings', []):
                c = r['competitor']; teams.setdefault(c['id'], {'id': c['id'], 'name': c['name'], 'abbr': c.get('abbreviation'), 'country': c.get('country_code'), 'hbl': SR2HBL_TEAM.get(c['id'])})
    matches, players = [], defaultdict(lambda: {'games': 0, 'act': 0, 'stats': defaultdict(float), 's7': [], 'xg': 0.0, 'xgShots': 0, 'empty': 0, 'k': defaultdict(float), 'team': None, 'name': ''})
    mstats = {}
    tstat = defaultdict(lambda: {'games': 0, 'stats': defaultdict(float), 'ph': [[0, 0] for _ in range(6)], 'zFor': defaultdict(int), 'zAg': defaultdict(int),
                                 'xg': 0.0, 'xga': 0.0, 'xgot': 0.0, 'xgota': 0.0, 'kPrev': 0.0, 'h1': [0, 0], 'h2': [0, 0], 'pp': [0, 0], 'sh': [0, 0], 'types': defaultdict(lambda: [0, 0])})
    for sm in raw.get('summaries', []):
        ev, st = sm['sport_event'], sm.get('sport_event_status', {})
        cs = {c['qualifier']: c for c in ev.get('competitors', [])}
        for c in cs.values():
            teams.setdefault(c['id'], {'id': c['id'], 'name': c['name'], 'abbr': c.get('abbreviation'), 'country': c.get('country_code'), 'hbl': SR2HBL_TEAM.get(c['id'])})
        ctx = ev.get('sport_event_context', {})
        ps = st.get('period_scores') or []
        h1 = next((p for p in ps if p.get('number') == 1), None)
        num = ev['id'].rsplit(':', 1)[-1]
        m = {'id': num, 'date': ev.get('start_time'), 'home': cs.get('home', {}).get('id'), 'away': cs.get('away', {}).get('id'),
             'status': st.get('status'), 'hs': st.get('home_score'), 'as': st.get('away_score'), 'h1': h1 and h1.get('home_score'), 'a1': h1 and h1.get('away_score'),
             'ms': st.get('match_status'), 'stage': (ctx.get('stage') or {}).get('phase'), 'stageType': (ctx.get('stage') or {}).get('type'),
             'round': (ctx.get('round') or {}).get('number') or (ctx.get('round') or {}).get('name'), 'roundName': (ctx.get('round') or {}).get('name'),
             'group': ((ctx.get('groups') or [{}])[0]).get('id'), 'groupName': ((ctx.get('groups') or [{}])[0]).get('group_name') or ((ctx.get('groups') or [{}])[0]).get('name'),
             'venue': (ev.get('venue') or {}).get('name'), 'city': (ev.get('venue') or {}).get('city_name'), 'report': False}
        matches.append(m)
        if st.get('status') != 'closed':
            continue
        rep = jload(REP / f'{num}.json')
        K = {}
        if rep:
            m['report'] = True
            for kid, s_ in GK.keeper_seconds(rep).items():
                if s_ > 0:
                    players[kid]['kSec'] = players[kid].get('kSec', 0) + s_
            for side, oside in (('home', 'away'), ('away', 'home')):
                tid = cs[side]['id']; T = tstat[tid]
                for e in rep.get('timeline', []):
                    c = e.get('competitor')
                    if e['type'] == 'score_change' and e.get('match_clock'):
                        p = min(5, sec(e['match_clock']) // 600); T['ph'][p][0 if c == side else 1] += 1
                        z = e.get('zone')
                        if z:
                            (T['zFor'] if c == side else T['zAg'])[z] += 1
            # xG / Torhüter / Halbzeiten
            for e in rep.get('timeline', []):
                s = X.shot(e); c = e.get('competitor')
                if not s or c not in ('home', 'away'):
                    continue
                who, goal, on, gk, empty = s
                cat = category(e, who, POS); r = R_HBL.get(cat, R_HBL['_all'])
                xv = X.EMPTY_XG if empty else r['conv']; xo = (1.0 if empty else r['goalOnTarget']) if on else 0.0
                tid = cs[c]['id']; oid = cs['away' if c == 'home' else 'home']['id']
                tstat[tid]['xg'] += xv; tstat[tid]['xgot'] += xo; tstat[oid]['xga'] += xv; tstat[oid]['xgota'] += xo
                if not empty:
                    tstat[tid]['types'][cat][0] += 1; tstat[tid]['types'][cat][1] += goal
                if who:
                    P = players[who]; P['xg'] += xv; P['xgShots'] += 1; P['empty'] += empty
                    if not empty:
                        P.setdefault('types', {}).setdefault(cat, [0, 0]); P['types'][cat][0] += 1; P['types'][cat][1] += goal
                if gk and on and not empty:
                    k = K.setdefault(gk['id'], {'paraden': 0, 'gegentore': 0, 'verhindert': 0.0, 'xgot': 0.0})
                    k['paraden'] += 1 - goal; k['gegentore'] += goal; k['xgot'] += xo; k['verhindert'] += xo - goal
                    tstat[oid]['kPrev'] += xo - goal
            # Über-/Unterzahl: Tore während Zeitstrafen
            susp = []
            for e in rep.get('timeline', []):
                if e['type'] == 'suspension' and e.get('match_clock'):
                    t0 = sec(e['match_clock']); susp.append((t0, t0 + 120, e.get('competitor')))
            for e in rep.get('timeline', []):
                if e['type'] == 'score_change' and e.get('match_clock'):
                    t = sec(e['match_clock']); c = e.get('competitor')
                    short = {s_[2] for s_ in susp if s_[0] <= t < s_[1]}
                    if len(short) == 1:
                        pen = short.pop(); adv = 'away' if pen == 'home' else 'home'
                        if c == adv: tstat[cs[adv]['id']]['pp'][0] += 1; tstat[cs[pen]['id']]['sh'][1] += 1
                        else: tstat[cs[pen]['id']]['sh'][0] += 1; tstat[cs[adv]['id']]['pp'][1] += 1
        if h1:
            for side, mine, oth in (('home', 'home_score', 'away_score'), ('away', 'away_score', 'home_score')):
                T = tstat[cs[side]['id']]; T['h1'][0] += h1[mine]; T['h1'][1] += h1[oth]
                T['h2'][0] += st[mine] - h1[mine]; T['h2'][1] += st[oth] - h1[oth]
        MS = mstats[num] = {'teams': {}, 'players': []}
        stats_src = sm.get('statistics') if (sm.get('statistics') or {}).get('totals', {}).get('competitors') else (timeline_stats(rep, cs) if rep else {})
        for c in (stats_src or {}).get('totals', {}).get('competitors', []):
            MS['teams'][c['id']] = {k_: v for k_, v in (c.get('statistics') or {}).items() if isinstance(v, (int, float))}
            T = tstat[c['id']]; T['games'] += 1
            for k_, v in (c.get('statistics') or {}).items():
                if isinstance(v, (int, float)): T['stats'][k_] += v
            for p in c.get('players', []):
                P = players[p['id']]; P['team'] = c['id']; P['name'] = p.get('name', P['name']); P['games'] += 1
                s = p.get('statistics') or {}
                for k_, v in s.items():
                    if isinstance(v, (int, float)) and k_ != 'shot_accuracy': P['stats'][k_] += v
                kk = K.get(p['id'])
                if kk:
                    for k_, v in kk.items(): P['k'][k_] += v
                if not S7.active(s, kk):
                    continue
                P['act'] += 1
                pos = POS.get(p['id']); keeper = pos == 'G' or bool(kk and (kk['paraden'] + kk['gegentore']) >= 3) or (s.get('saves') or 0) >= 3
                grp = 'keeper' if keeper else S7.SHORT.get(pos, 'field') if pos != 'W' else 'wing'
                if grp == 'keeper' and not kk and rep is None:
                    continue
                v, _ = S7.value(MODEL, grp, s, kk)
                P['s7'].append([num, round(v, 1)]); P['keeper'] = P.get('keeper') or keeper
                MS['players'].append([p['id'], c['id'], s.get('goals_scored', 0), s.get('shots', 0), s.get('assists', 0), s.get('technical_fouls', 0), s.get('steals', 0),
                                      s.get('blocks', 0), s.get('suspensions', 0), kk['paraden'] if kk else s.get('saves', 0), kk['gegentore'] if kk else None, round(v, 1)])
    # Ausgabe Spieler
    plist = []
    for pid, P in players.items():
        if not P['games'] or not P['team']:
            continue
        info = PINFO.get(pid, {}); st = {k: round(v, 2) if isinstance(v, float) else v for k, v in P['stats'].items()}
        hbl = SR2HBL_PL.get(pid)
        plist.append({'id': pid, 'name': P['name'] or info.get('name'), 'team': P['team'], 'pos': POS.get(pid) or ('G' if P.get('keeper') else None),
                      'keeper': bool(P.get('keeper')), 'jersey': info.get('jersey_number'), 'dob': info.get('date_of_birth'), 'nat': info.get('nationality'),
                      'games': P['games'], 'stats': st, 's7': round(sum(v for _, v in P['s7']) / len(P['s7']), 2) if P['s7'] else None, 's7n': len(P['s7']),
                      's7games': P['s7'], 'xg': round(P['xg'], 2), 'empty': P['empty'],
                      'k': {k: round(v, 2) for k, v in P['k'].items()} if P['k'] else None, 'kMin': round(P.get('kSec', 0) / 60, 1) if P.get('kSec') else None, 'types': P.get('types'), 'hbl': hbl})
    MEDIA = jload(EC / 'ehf-media.json', {'teams': {}, 'players': {}})
    OVR = jload(EC / 'photo-overrides.json', {'players': {}}).get('players', {})  # manuell gesetzte Fotos
    for d in plist:
        mm = MEDIA['players'].get(d['id'])
        if mm:
            d['photo'] = mm.get('photo'); d['jersey'] = d.get('jersey') or mm.get('shirt'); d['dob'] = d.get('dob') or (mm.get('dob') or '')[:10] or None
            d['height'] = PINFO.get(d['id'], {}).get('height') or mm.get('height'); d['weight'] = PINFO.get(d['id'], {}).get('weight') or mm.get('weight')
            d['nation'] = mm.get('nation'); d['pos'] = d['pos'] or mm.get('pos')
        else:
            d['height'] = PINFO.get(d['id'], {}).get('height'); d['weight'] = PINFO.get(d['id'], {}).get('weight')
        d['cc'] = PINFO.get(d['id'], {}).get('country_code')
        if OVR.get(d['id']):
            d['photo'] = OVR[d['id']]
    tlist = []
    for tid, t in teams.items():
        T = tstat.get(tid)
        d = dict(t)
        if T and T['games']:
            d.update({'games': T['games'], 'stats': {k: round(v, 2) for k, v in T['stats'].items()}, 'phases': T['ph'], 'zonesFor': dict(T['zFor']), 'zonesAgainst': dict(T['zAg']),
                      'xg': round(T['xg'], 2), 'xga': round(T['xga'], 2), 'xgot': round(T['xgot'], 2), 'xgota': round(T['xgota'], 2), 'keeperPrevented': round(T['kPrev'], 2),
                      'h1': T['h1'], 'h2': T['h2'], 'powerplay': T['pp'], 'shorthanded': T['sh'], 'types': {k: v for k, v in T['types'].items()}})
        if d.get('hbl'):
            d['hblName'] = HBL_TEAMS.get(d['hbl'])
        mt = MEDIA['teams'].get(tid)
        if mt:
            d['logo'] = mt.get('logo'); d['ehfName'] = mt.get('ehfName'); d['country'] = d.get('country') or mt.get('country')
        tlist.append(d)
    matches.sort(key=lambda m: m['date'] or '')
    prep = []
    for sm in raw.get('prep') or []:
        ev, stt = sm['sport_event'], sm.get('sport_event_status', {}); cs_ = {c['qualifier']: c for c in ev.get('competitors', [])}
        for c in cs_.values():
            teams.setdefault(c['id'], {'id': c['id'], 'name': c['name'], 'abbr': c.get('abbreviation'), 'country': c.get('country_code')})
        num = ev['id'].rsplit(':', 1)[-1]; ps = stt.get('period_scores') or []; h1 = next((q for q in ps if q.get('number') == 1), None)
        rep = jload(REP / f'{num}.json'); top = []
        if rep:  # beste Torschützen je Team aus dem Spielverlauf
            ts = timeline_stats(rep, cs_)
            for c in ts['totals']['competitors']:
                top += sorted(([q['name'], c['id'], int(q['statistics'].get('goals_scored', 0))] for q in c['players'] if q['statistics'].get('goals_scored')), key=lambda x: -x[2])[:3]
        prep.append({'id': num, 'date': ev.get('start_time'), 'home': cs_.get('home', {}).get('id'), 'away': cs_.get('away', {}).get('id'), 'status': stt.get('status'),
                     'hs': stt.get('home_score'), 'as': stt.get('away_score'), 'h1': h1 and h1.get('home_score'), 'a1': h1 and h1.get('away_score'),
                     'venue': (ev.get('venue') or {}).get('name'), 'city': (ev.get('venue') or {}).get('city_name'), 'report': bool(rep), 'top': top})
    prep.sort(key=lambda m: m['date'] or '')
    tlist = [t for t in tlist if not PLACEHOLDER.search(t.get('name', ''))] + [dict(t) for tid, t in teams.items() if tid not in {x['id'] for x in tlist} and not PLACEHOLDER.search(t.get('name', ''))]
    squads = {}
    if key == 'wm':  # Kader der Nationalteams (Sportradar-Profile) mit Verweis auf HBL-Spieler
        for tid, pr in (raw.get('profiles') or {}).items():
            squads[tid] = [{'id': p['id'], 'name': p.get('name'), 'pos': pos_code(p.get('type')) or POS.get(p['id']), 'jersey': p.get('jersey_number'), 'dob': p.get('date_of_birth'),
                            'height': p.get('height'), 'hbl': SR2HBL_PL.get(p['id'])} for p in pr.get('players', [])]
    inG = {t for g in groups.values() for t in g['teams']}
    for t in tlist:
        t['wm'] = t['id'] in inG if key == 'wm' else None
    out = {'key': key, 'name': cname, 'season': raw['season'].get('name'), 'seasonId': raw['season'].get('id'), 'fetched': raw.get('fetched'),
           'groups': list(groups.values()), 'tables': tables, 'prep': prep, 'squads': squads, 'matchStats': mstats, 'teams': tlist, 'matches': matches, 'players': plist,
           'model': {g: {k: MODEL[g][k] for k in ('r2', 'rmse', 'n')} for g in S7.GROUPS} | {'_info': MODEL['_info']},
           'xgRates': {k: round(v['conv'], 4) for k, v in R_HBL.items()},
           'coverage': {'positions': sum(1 for p in plist if p['pos']), 'players': len(plist), 'reports': sum(m['report'] for m in matches),
                        'closed': sum(m['status'] == 'closed' for m in matches)}}
    jdump(EC / f'{key}.json', out)
    return out


if __name__ == '__main__':
    for key in [a for a in sys.argv[1:] if a in COMPS] or list(COMPS):
        raw = fetch(key)
        out = build(key, raw)
        if out:
            c = out['coverage']
            print(f"{out['name']} {out['season']}: Spiele {len(out['matches'])} (beendet {c['closed']}, Spielverläufe {c['reports']}), Teams {len(out['teams'])}, "
                  f"Spieler {c['players']} (Position bekannt: {c['positions']}), HBL-Teams {sum(1 for t in out['teams'] if t.get('hbl'))}")
    print('API-Aufrufe:', CALLS[0])
