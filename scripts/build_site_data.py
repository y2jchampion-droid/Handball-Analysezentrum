"""Täglicher Datengenerator für die Seite (ersetzt die Befüllung über ChatGPT).

Quellen:
  * HBL / Synergy-API (opel-hbl.de): Spielplan, Kader, Spieler- und Teamstatistiken je Saison und Spieltag
  * HPI-API (hpi.handball-bundesliga.de): HPI-Saisonwerte, Spieltagswerte, Crunchtime, Mannschaft des Spieltags
  * Sportradar Handball v2 (Schlüssel SPORTRADAR_KEY): Spielberichte mit Timeline für beendete Spiele

Ausgabe: site/data/main.json, round-N.json, match-reports/*, assist-network.json, situations.json,
timeline-stats.json, half-scores.json, player-bios.json, predictions.json (Live-Aktualisierung)
"""
import json, os, sys, time, uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import derive  # noqa: E402
import predict_live  # noqa: E402
import timeline_stats  # noqa: E402
import archive_season  # noqa: E402
import team_score  # noqa: E402
import absences  # noqa: E402
import total_calibration  # noqa: E402
import margin_model  # noqa: E402
import crests  # noqa: E402
import xg  # noqa: E402
import subprocess  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LEAGUE = os.environ.get('LEAGUE', 'hbl')
DATA = ROOT / 'site' / 'data' / ('' if LEAGUE == 'hbl' else LEAGUE)
ASSETS = ROOT / 'site' / 'assets'
CFG = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
LCFG = CFG['leagues'][LEAGUE]
LNAME = 'Opel HBL' if LEAGUE == 'hbl' else '2. HBL'
HBL = 'https://www.opel-hbl.de/api/synergy'
HPI = 'https://hpi.handball-bundesliga.de/api'
SEASON = LCFG['hbl_season_id']
NOW = datetime.now(timezone.utc)
ISO_NOW = NOW.strftime('%Y-%m-%dT%H:%M:%S.') + '%03dZ' % (NOW.microsecond // 1000)

S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (hbl-analysezentrum; taeglicher Abruf)'
SOURCES, WARN = [], []


def get_json(url, params=None, headers=None, tries=4, log=True):
    for attempt in range(tries):
        try:
            r = S.get(url, params=params, headers=headers or {}, timeout=60)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 + 3 * attempt); continue
            r.raise_for_status()
            if log:
                full = r.url if 'api.sportradar.com' not in r.url else r.url.split('?')[0]
                SOURCES.append({'quelle_id': len(SOURCES) + 1, 'datei': requests.utils.urlparse(full).path,
                                'url': full, 'abruf_utc': datetime.now(timezone.utc).isoformat()[:23] + 'Z', 'quellzeit_utc': None})
            return r.json() if r.content else None
        except requests.RequestException as e:
            if attempt == tries - 1:
                raise
            time.sleep(2 + 3 * attempt)


def load(path, default=None):
    p = DATA / path
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else default


def dump(path, obj):
    p = DATA / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def synergy(path, **params):
    return get_json(f'{HBL}/{path}', params={'seasonId': SEASON, **params})


def includes(resp, kind):
    return {k.split(':', 1)[-1]: v for k, v in ((resp or {}).get('includes', {}).get('resources', {}).get(kind) or {}).items()}


def stat_rows(resp, with_player=True):
    return [{'team': d['entity']['id'].split(':', 1)[-1],
             'player': d['person']['id'].split(':', 1)[-1] if with_player and d.get('person') else None,
             'stats': d.get('statistics') or {}} for d in (resp or {}).get('data', [])]


def image_url(images, kinds):
    for kind in kinds:
        for im in images or []:
            if im.get('imageType') == kind and im.get('url'):
                return im['url']
    return None


def person_row(pid, p, fetched_at):
    det = p.get('additionalDetails') or {}
    return {'id': pid, 'name': p.get('nameFullLocal') or p.get('nameFullLatin'), 'nationality': p.get('nationality'),
            'dob': p.get('dob'), 'image': image_url(p.get('images'), ['PERSON_WAIST', 'PERSON_HEAD']),
            'heightCm': det.get('height'), 'weightKg': det.get('weight'), 'bioSourceAt': fetched_at}


# ---------------------------------------------------------------- HBL
def fetch_hbl():
    roster_resp = synergy('season/roster', offset=0)
    roster_data = list(roster_resp.get('data', []))
    while len(roster_data) < (roster_resp.get('meta') or {}).get('count', 0):
        page = synergy('season/roster', offset=len(roster_data))
        if not page.get('data'):
            break
        roster_data += page['data']
    teams_resp = synergy('season/teams-in-season')
    fixtures_resp = synergy('season/fixtures')
    rounds_resp = synergy('season/rounds')
    po_field = synergy('season-statistic/player-overview', statisticType='fieldplayer')
    po_keeper = synergy('season-statistic/player-overview', statisticType='goalkeeper')
    team_ov = synergy('season-statistic/team-overview')
    return roster_data, teams_resp, fixtures_resp, rounds_resp, po_field, po_keeper, team_ov


def build_teams(teams_resp):
    ents = includes(teams_resp, 'entities')
    out = []
    for d in teams_resp.get('data', []):
        e = ents.get(d['entityId'], {})
        out.append({'id': d['entityId'], 'name': e.get('nameFullLocal') or e.get('nameFullLatin'),
                    'code': e.get('codeLocal'), 'logo': image_url(e.get('images'), ['LOGO'])})
    return sorted(out, key=lambda t: t['name'] or '')


def build_matches(fixtures_resp, team_names, halves):
    venues = includes(fixtures_resp, 'venues')
    out = []
    for f in fixtures_resp.get('data', []):
        comps = f.get('competitors') or []
        home = next((c for c in comps if c.get('isHome')), comps[0] if comps else {})
        away = next((c for c in comps if c is not home), {})
        done = f.get('status') == 'CONFIRMED'
        num = lambda v: int(v) if v not in (None, '') else None
        row = {'spiel_id': f['fixtureId'], 'spieltag': num(f.get('roundNumber')),
               'anwurf_utc': f.get('startTimeUTC'),
               'status': f.get('status'), 'heimteam': team_names.get(home.get('entityId')),
               'auswaertsteam': team_names.get(away.get('entityId')),
               'heimtore': num(home.get('score')) if done or f.get('status') == 'IN_PROGRESS' else None,
               'auswaertstore': num(away.get('score')) if done or f.get('status') == 'IN_PROGRESS' else None,
               'zuschauer': f.get('attendance'), 'halle': (venues.get(f.get('venueId')) or {}).get('nameLocal'),
               'homeId': home.get('entityId'), 'awayId': away.get('entityId')}
        if f['fixtureId'] in halves:
            row['halves'] = halves[f['fixtureId']]
        out.append(row)
    return sorted(out, key=lambda m: (m['spieltag'] or 0, m['anwurf_utc'] or '9999', m['spiel_id']))


# ---------------------------------------------------------------- HPI
def fetch_hpi_season():
    tour = get_json(f'{HPI}/tournament/{LCFG["hpi"]["tournament_id"]}')['data']
    season = next(s for s in tour['seasons'] if s.get('year') == LCFG['hpi']['season_year'])
    index = get_json(f'{HPI}/index/season/{season["id"]}')['data']
    crunch = get_json(f'{HPI}/crunchtime/season/{season["id"]}')['data']
    return season, index, crunch


# ---------------------------------------------------------------- Spieltage
def build_rounds(rounds_resp, matches, hpi_season, team_ids):
    """round-N.json je begonnenem Spieltag; abgeschlossene, ältere Spieltage werden wiederverwendet."""
    by_round = {}
    for m in matches:
        by_round.setdefault(m['spieltag'], []).append(m)
    md_ids = {int(md['number']): md['id'] for md in hpi_season.get('matchdays', [])}
    reused, built = [], []
    for rd in sorted(rounds_resp.get('data', []), key=lambda r: r.get('roundOrder') or 0):
        n = int(rd['roundNumber'])
        games = by_round.get(n, [])
        if not any(g['status'] == 'CONFIRMED' for g in games):
            continue
        last = max((g['anwurf_utc'] or '') for g in games if g['status'] == 'CONFIRMED')
        complete = all(g['status'] in ('CONFIRMED', 'CANCELLED') for g in games)
        old = load(f'round-{n}.json')
        stale = (NOW - datetime.fromisoformat(last).replace(tzinfo=timezone.utc)) > timedelta(days=3) if last else False
        if old and complete and stale and old.get('_complete'):
            reused.append(n); built.append(n); continue
        code = rd['roundCode']
        field = stat_rows(synergy('season-statistic/player-overview', roundCode=code, statisticType='fieldplayer'))
        keeper = stat_rows(synergy('season-statistic/player-overview', roundCode=code, statisticType='goalkeeper'))
        team = stat_rows(synergy('season-statistic/team-overview', roundCode=code), with_player=False)
        hpi, best7 = [], {}
        if md_ids.get(n):
            try:
                hpi = get_json(f'{HPI}/index/season/{hpi_season["id"]}/matchday/{md_ids[n]}')['data']
                best7 = get_json(f'{HPI}/team-of-matchday/season/{hpi_season["id"]}/matchday/{md_ids[n]}')['data'] or {}
            except Exception as e:  # HPI kommt manchmal später
                WARN.append(f'HPI Spieltag {n}: {e}')
        out = {'field': field, 'keeper': keeper, 'team': team, 'hpi': hpi, 'best7': best7}
        if old:  # Teams, die die HBL nachträglich nicht mehr ausliefert, aus dem bisherigen Stand behalten
            have = {r['team'] for r in team}
            for k in ('field', 'keeper', 'team'):
                kept = [r for r in old.get(k, []) if r['team'] not in have]
                out[k] = out[k] + kept
                if kept and k == 'team':
                    WARN.append(f'Spieltag {n}: {len(kept)} Team(s) fehlen bei der HBL, bisherige Werte behalten')
            ids = {h.get('dc_id') for h in hpi}
            out['hpi'] = hpi + [h for h in old.get('hpi', []) if h.get('dc_id') not in ids]
            if not best7 and old.get('best7'):
                out['best7'] = old['best7']
        played = {t for g in games if g['status'] == 'CONFIRMED' for t in (g['homeId'], g['awayId'])}
        if {r['team'] for r in out['team']} < played:
            complete = False  # unvollständig: beim nächsten Lauf erneut abrufen
        if complete and stale:
            out['_complete'] = True
        dump(f'round-{n}.json', out)
        built.append(n)
    return built, reused


def hpi_trends(rounds):
    trends = {}
    for n in rounds:
        for h in (load(f'round-{n}.json') or {}).get('hpi', []):
            if h.get('index') and h['index'].get('avg') is not None:
                trends.setdefault(h['dc_id'], []).append([n, round(h['index']['avg'], 4)])
    return trends


# ---------------------------------------------------------------- Sportradar
def sportradar_reports(index_before):
    key = os.environ.get('SPORTRADAR_KEY')
    if not key:
        WARN.append('SPORTRADAR_KEY fehlt – Spielberichte nicht aktualisiert'); return []
    level = LCFG['sportradar']['access_level']
    base = f'https://api.sportradar.com/handball/{level}/v2/en'
    hdr = {'x-api-key': key}
    summaries, start = [], 0
    while True:
        page = get_json(f'{base}/seasons/{LCFG["sportradar"]["season_id"]}/summaries.json',
                        params={'start': start, 'limit': 100}, headers=hdr).get('summaries', [])
        summaries += page
        if len(page) < 100:
            break
        start += 100; time.sleep(1.2)
    have = {p.stem for p in (DATA / 'match-reports').glob('*.json') if p.stem != 'index'}
    new = []
    for sm in summaries:
        ev, st = sm['sport_event'], sm.get('sport_event_status', {})
        if st.get('status') not in ('closed', 'ended'):
            continue
        num = ev['id'].rsplit(':', 1)[-1]
        recent = (NOW - datetime.fromisoformat(ev['start_time'])) < timedelta(days=2)
        if num in have and not recent:
            continue
        time.sleep(1.2)
        try:
            rep = get_json(f'{base}/sport_events/{ev["id"]}/timeline.json', headers=hdr)
            dump(f'match-reports/{num}.json', rep); new.append(num)
        except Exception as e:
            WARN.append(f'Spielbericht {ev["id"]}: {e}')
    return new


def load_reports():
    out = []
    for p in sorted((DATA / 'match-reports').glob('*.json')):
        if p.stem == 'index':
            continue
        r = json.loads(p.read_text(encoding='utf-8'))
        if r.get('sport_event_status', {}).get('status') in ('closed', 'ended'):
            out.append(r)
    return out


# ---------------------------------------------------------------- Bilder
def player_images(players):
    folder = ASSETS / 'players'; folder.mkdir(parents=True, exist_ok=True)
    added = 0
    for p in players:
        if not p.get('image') or (folder / f'{p["id"]}.webp').exists():
            continue
        try:
            r = S.get(p['image'].split('?')[0], params={'size': 800, 'format': 'webp'}, timeout=40)
            if r.ok and r.content:
                (folder / f'{p["id"]}.webp').write_bytes(r.content)
                (folder / f'{p["id"]}_l.webp').write_bytes(r.content)
                added += 1
        except requests.RequestException:
            pass
    return added


# ---------------------------------------------------------------- Hauptablauf
def main():
    old_main = load('main.json', {})
    roster_data, teams_resp, fixtures_resp, rounds_resp, po_field, po_keeper, team_ov = fetch_hbl()
    teams = build_teams(teams_resp)
    team_names = {t['id']: t['name'] for t in teams}
    roster = [{'team': r['entityId'], 'player': r['personId'], 'position': r.get('position'), 'bib': r.get('bib')}
              for r in roster_data]
    # Personen (inkl. Größe/Gewicht) aus den Statistik-Antworten; fehlende Kaderspieler einzeln
    persons = {**includes(po_field, 'persons'), **includes(po_keeper, 'persons')}
    old_players = {p['id']: p for p in old_main.get('players', [])}
    players = {pid: person_row(pid, p, ISO_NOW) for pid, p in persons.items()}
    for r in roster:
        pid = r['player']
        if pid in players:
            continue
        if pid in old_players:
            players[pid] = old_players[pid]; continue
        try:
            info = get_json(f'{HBL}/player/season-info', params={'playerId': pid, 'seasonId': SEASON})
            pers = includes(info, 'persons').get(pid)
            if pers:
                players[pid] = person_row(pid, pers, ISO_NOW)
        except Exception as e:
            WARN.append(f'Spielerprofil {pid}: {e}')
    for pid, p in old_players.items():  # z. B. Trainer und frühere Spieler aus älteren Ständen behalten
        players.setdefault(pid, p)
    players = sorted(players.values(), key=lambda p: p['name'] or '')
    dump('player-bios.json', {p['id']: {'heightCm': p.get('heightCm'), 'weightKg': p.get('weightKg'),
                                         'bioSourceAt': p.get('bioSourceAt')} for p in players})

    hpi_season, hpi_index, crunch = fetch_hpi_season()
    main_tmp = {'hpi': hpi_index, 'crunch': crunch, 'roster': roster}

    # Spielberichte (Sportradar) und Ableitungen
    new_reports = sportradar_reports(None)
    reports = load_reports()
    team_map, _ = derive.id_maps(main_tmp)

    matches_tmp = build_matches(fixtures_resp, team_names, {})
    halves = derive.half_scores(reports, {'matches': matches_tmp}, team_map)
    old_halves = (load('half-scores.json') or {}).get('games', {})
    halves = {**old_halves, **halves}
    dump('half-scores.json', {'source': 'HBL / Sportradar Spielberichte', 'retrievedAt': ISO_NOW, 'games': halves})
    matches = build_matches(fixtures_resp, team_names, halves)

    rounds, reused = build_rounds(rounds_resp, matches, hpi_season, set(team_names))
    finished = sum(1 for m in matches if m['status'] == 'CONFIRMED')
    main = {
        'meta': {'saison_id': SEASON, 'name': f'{LNAME} {CFG["season"]}', 'hpi_saison_id': hpi_season['id'],
                 'abruf_utc': ISO_NOW, 'version': str(uuid.uuid4()), 'league': LEAGUE, 'leagueName': LNAME,
                 'hasMinutes': LEAGUE == 'hbl' or any((r.get('stats') or {}).get('timeOnPlayingField') for r in stat_rows(po_field)), 'hasTracking': False, 'reusedRounds': reused},
        'teams': teams, 'players': players, 'roster': roster,
        'metrics': old_main.get('metrics') or json.loads((ROOT / 'site' / 'data' / 'main.json').read_text(encoding='utf-8')).get('metrics', []),
        'matches': matches,
        'field': stat_rows(po_field), 'keeper': stat_rows(po_keeper), 'team': stat_rows(team_ov, with_player=False),
        'hpi': hpi_index, 'crunch': crunch, 'tracking': [],
        'checks': [{'pruefung': 'Letzter vollständiger HBL-Abruf', 'status': 'OK' if not WARN else 'WARNUNG',
                    'details': f'{len(matches)} Spiele, {len(roster)} Kaderzeilen, {len(rounds)} Spieltage, davon {len(reused)} unverändert übernommen; '
                               f'{len(reports)} Sportradar-Spielberichte ({len(new_reports)} neu).' + (' Hinweise: ' + '; '.join(WARN[:5]) if WARN else '')}],
        'rounds': rounds,
        'counts': {'teams': len(teams), 'players': len(players), 'roster': len(roster), 'matches': len(matches),
                   'finished': finished, 'aktualisiert': ISO_NOW},
        'sources': SOURCES,
        'hpiTrends': hpi_trends(rounds),
    }
    try:  # Trefferquoten je Abschlussart für xG im Spielerradar (Seite rechnet je Zeile selbst)
        main['xgRates'] = {k: {'conv': round(r['conv'], 5), 'goalOnTarget': round(r['goalOnTarget'], 5)}
                           for k, r in xg.league_rates(main, DATA, CFG['season'])[0].items()}
    except Exception as exc:
        WARN.append(f'xG-Quoten nicht berechnet: {exc}')
    dump('main.json', main)

    # Ableitungen aus den Spielberichten
    dump('match-reports/index.json', derive.report_index(reports))
    net = derive.assist_network(reports, main, LCFG['sportradar']['season_id'])
    dump('assist-network.json', net)
    dump('situations.json', derive.situations(reports))
    try:
        dump('xg.json', xg.build(main, DATA, CFG['season']))
    except Exception as exc:  # xG darf den Datenabruf nicht blockieren
        WARN.append(f'xG nicht berechnet: {exc}')
    tl_stats = timeline_stats.build_from(reports, main, net)
    try:
        tl_stats['teamScores'] = team_score.build(reports, main, tl_stats)
    except Exception as exc:  # Team Score darf den Datenabruf nicht blockieren
        WARN.append(f'Team Score nicht berechnet: {exc}')
    dump('timeline-stats.json', tl_stats)

    if LEAGUE != 'hbl':  # 2. HBL: keine Prognosen, Ausfälle und Wetten
        finish(teams, players, matches, finished, reports, new_reports, rounds, reused); return
    # Prognosemodell bei jedem Lauf neu trainieren (Originalcode, deterministisch);
    # bei einem Fehler mit festen Parametern fortschreiben
    env = {**os.environ, 'DATA_DIR': str(DATA), 'OPENBLAS_NUM_THREADS': '1'}
    res = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'train_model.py')], env=env, capture_output=True, text=True)
    if res.returncode != 0:
        last = (res.stderr or 'unbekannter Fehler').strip().splitlines()[-1]
        WARN.append(f'Neutraining fehlgeschlagen, feste Parameter verwendet: {last}')
        try:
            dump('predictions.json', predict_live.update(load('predictions.json'), main, DATA))
        except Exception as e:
            WARN.append(f'Prognosen nicht aktualisiert: {e}')
    else:
        pred = load('predictions.json')
        pred['version'] = main['meta']['version']
        pred['liveUpdate'] = {'updatedAt': ISO_NOW, 'trainedAt': pred['runtime'].get('trainedAt'),
                              'method': 'Modell bei jedem Datenabruf neu trainiert (GitHub-Workflow, Originalverfahren).'}
        dump('predictions.json', pred)

    # Torsumme abgleichen (vor den Ausfällen, damit „ohne Ausfälle“ den abgeglichenen Wert zeigt)
    try:
        dump('predictions.json', total_calibration.apply(load('predictions.json'), main, predict_live.simulate))
    except Exception as exc:
        WARN.append(f'Torsummen-Abgleich nicht angewendet: {exc}')

    # Tordifferenz aus dem Ergebnismodell über alle Saisons (Torsumme bleibt)
    try:
        dump('predictions.json', margin_model.apply(load('predictions.json'), DATA, main['meta']['abruf_utc'], predict_live.simulate))
    except Exception as exc:
        WARN.append(f'Ergebnismodell nicht angewendet: {exc}')

    # Ausfälle (gepflegte Liste + Spielberichte) in die Prognosen einrechnen
    try:
        listed = absences.load_list(ROOT / 'config' / 'ausfaelle.json')
        pred = load('predictions.json')
        active = absences.build(main, tl_stats, reports, pred, listed)
        dump('predictions.json', absences.apply(pred, active, predict_live.simulate))
        dump('ausfaelle.json', {'updatedAt': ISO_NOW, 'listUpdatedAt': listed.get('updatedAt'), 'entries': active})
    except Exception as exc:
        WARN.append(f'Ausfälle nicht berücksichtigt: {exc}')

    # Saisonarchiv automatisch anlegen, sobald alle Spiele bestätigt sind
    season_file = DATA / 'history' / (CFG['season'].replace('/', '-') + '.json')
    if matches and finished == len(matches) and not season_file.exists():
        dump(f'history/{season_file.name}', archive_season.archive(main))
        WARN.append(f'Saisonarchiv {season_file.name} angelegt – Saisonliste in season-history.mjs ergänzen.')

    finish(teams, players, matches, finished, reports, new_reports, rounds, reused)


def finish(teams, players, matches, finished, reports, new_reports, rounds, reused):
    try:
        nc = crests.update(teams, ASSETS / 'crests', S)
        if nc:
            print(f'{nc} Vereinswappen aktualisiert')
    except Exception as e:
        WARN.append(f'Wappen: {e}')
    added = player_images(players)
    print(f'Fertig: {len(matches)} Spiele ({finished} beendet), {len(players)} Spieler, {len(reports)} Spielberichte '
          f'({len(new_reports)} neu), Spieltage {rounds} (wiederverwendet {reused}), {added} neue Spielerbilder.')
    for w in WARN:
        print('WARNUNG:', w)


if __name__ == '__main__':
    main()
