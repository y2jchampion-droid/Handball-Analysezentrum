"""Expected Goals (xG) für Teams, Feldspieler und Torhüter aus den HBL-Wurfstatistiken.

Jeder Wurf erhält die Trefferwahrscheinlichkeit seiner Abschlussart. Die Quoten je Abschlussart
werden über die laufende und die drei vorherigen Spielzeiten gepoolt (geglättet).

Abschlussarten (HBL): Außen, Rückraum (9 m), Kreis, Gegenstoß, Fernwurf (eigene Hälfte), Siebenmeter
und „Durchbruch/sonstige“ = Feldwürfe ohne eigene Kategorie (überwiegend Durchbrüche).

- Team xG: Würfe je Abschlussart × Ligaquote. Team xGA: xG der jeweiligen Gegner (aus den Spieltagsdaten).
- Spieler xG: wie Team. Würfe einer Art ohne Treffer kennt die HBL-Statistik nicht einzeln
  (Quote 0 % ohne Wurfzahl); sie fallen in „Durchbruch/sonstige“.
- xGOT (on target): nur Würfe aufs Tor (Tor oder Parade) × Torquote der Würfe aufs Tor je Art.
  Teams: aus den Torhüterzeilen der Gegner je Spieltag. Spieler: aus den Sportradar-Ereignissen
  (Wurfart dort; Würfe ohne Art je nach Position als Außen-, Kreis- oder Rückraumwurf).
- Torhüter: xGOT gegen = Würfe aufs Tor je Art × Torquote der Würfe aufs Tor;
  verhinderte Tore = xGOT gegen − tatsächliche Gegentore.

    python3 scripts/xg.py            # schreibt site/data/xg.json aus den vorhandenen Daten
"""
import json
from collections import defaultdict
from pathlib import Path

CATS = [('wing', 'Außen'), ('nineMetre', 'Rückraum'), ('pivot', 'Kreis'), ('fastBreak', 'Gegenstoß'),
        ('backCourt', 'Fernwurf'), ('rest', 'Durchbruch/sonstige'), ('sevenMetre', '7 m')]
TYPED = ['wing', 'nineMetre', 'pivot', 'fastBreak', 'backCourt']
KCAP = {'wing': 'Wing', 'nineMetre': 'NineMetre', 'pivot': 'Pivot', 'fastBreak': 'FastBreak', 'backCourt': 'BackCourt'}
HIST = 3


def _n(v):
    return float(v or 0)


def attempts(s):
    """Würfe und Tore je Abschlussart aus einer HBL-Statistikzeile (Feldspieler oder Team)."""
    out = {}
    for k in TYPED + ['sevenMetre']:
        g, a = _n(s.get(f'{k}GoalsScored')), s.get(f'{k}ShootingAccuracy')
        out[k] = (g / (a / 100), g) if a else (0.0, 0.0)
    fg, fa = _n(s.get('fieldGoalsScored')), s.get('fieldShootingAccuracy')
    field = fg / (fa / 100) if fa else sum(out[k][0] for k in TYPED)
    if not fa and _n(s.get('shots')):  # Feldwürfe ohne Treffer: aus der Gesamtzahl der Würfe
        field = max(0.0, _n(s.get('shots')) - out['sevenMetre'][0])
    out['rest'] = (max(0.0, field - sum(out[k][0] for k in TYPED)), max(0.0, fg - sum(out[k][1] for k in TYPED)))
    return out


def faced(s):
    """Würfe aufs Tor und Paraden je Abschlussart aus einer Torhüterzeile."""
    out = {}
    total = _n(s.get('goalKeeperShotsSaved')) + _n(s.get('goalKeeperGoalsAgainst'))
    fs, fa = _n(s.get('goalKeeperFieldShotsSaved')), s.get('goalKeeperFieldSaveAccuracy')
    field = fs / (fa / 100) if fa else None
    for k in TYPED:
        sv, a = _n(s.get(f'goalKeeper{KCAP[k]}ShotsSaved')), s.get(f'goalKeeper{KCAP[k]}SaveAccuracy')
        out[k] = (sv / (a / 100), sv) if a else (0.0, 0.0)
    s7 = _n(s.get('goalKeeperSevenMetreShotsSaved')); a7 = s.get('goalKeeperSevenMetreSaveAccuracy')
    if field is None:  # keine Feldparade: Siebenmeter aus der eigenen Quote, Rest = Feld
        f7 = s7 / (a7 / 100) if a7 else 0.0
        field = total - f7
    f7 = max(0.0, total - field)
    out['sevenMetre'] = (f7, min(s7, f7))
    out['rest'] = (max(0.0, field - sum(out[k][0] for k in TYPED)), max(0.0, fs - sum(out[k][1] for k in TYPED)))
    return out


def flat(row):
    return row.get('stats', row)


def season_files(data, current):
    """Laufende Saison plus die drei vorherigen Spielzeiten aus data/history."""
    files = sorted((data / 'history').glob('*.json'))
    prev = [f for f in files if f.stem < current.replace('/', '-')][-HIST:]
    return prev


def league_rates(main, data, current):
    conv = defaultdict(lambda: [0.0, 0.0]); save = defaultdict(lambda: [0.0, 0.0])
    used = []
    sources = [(current, main)] + [(f.stem.replace('-', '/'), json.loads(f.read_text())) for f in season_files(data, current)]
    for name, d in sources:
        used.append(name)
        for row in d.get('team', []):
            for k, (a, g) in attempts(flat(row)).items():
                conv[k][0] += a; conv[k][1] += g
        for row in d.get('keeper', []):
            for k, (f, sv) in faced(flat(row)).items():
                save[k][0] += f; save[k][1] += sv
    rates = {}
    for k, lab in CATS:
        a, g = conv[k]; f, sv = save[k]
        rates[k] = {'label': lab, 'attempts': round(a), 'goals': round(g), 'conv': g / a if a else 0,
                    'faced': round(f), 'saves': round(sv), 'goalOnTarget': 1 - sv / f if f else 0}
    return rates, used


def build(main, data, current='2026/27'):
    rates, used = league_rates(main, data, current)
    TM = {t['id']: t['name'] for t in main['teams']}
    PN = {p['id']: p['name'] for p in main['players']}
    xg_of = lambda s: sum(a * rates[k]['conv'] for k, (a, g) in attempts(s).items())

    # Teams: eigenes xG aus der Saisonzeile, xGA aus den Gegnerzeilen der Spieltage
    teams = {}
    for row in main.get('team', []):
        s = flat(row); at = attempts(s)
        teams[row['team']] = {'id': row['team'], 'name': TM.get(row['team']), 'games': int(_n(s.get('games'))),
                              'goals': int(_n(s.get('goalsScored'))), 'shots': round(sum(a for a, g in at.values())),
                              'xg': xg_of(s), 'xgNp': xg_of(s) - at['sevenMetre'][0] * rates['sevenMetre']['conv'],
                              'ga': 0, 'xga': 0.0, 'gaGames': 0, 'xgot': 0.0, 'xgota': 0.0, 'sot': 0.0, 'sota': 0.0, 'otGames': 0}
    opp = {}
    for x in main.get('matches', []):
        if x.get('heimtore') is not None:
            opp[(x['spieltag'], x['homeId'])] = x['awayId']; opp[(x['spieltag'], x['awayId'])] = x['homeId']
    for n in main.get('rounds', []):
        f = data / f'round-{n}.json'
        if not f.exists():
            continue
        rd = json.loads(f.read_text())
        rows = {r['team']: flat(r) for r in rd.get('team', [])}
        kx = defaultdict(lambda: [0.0, 0.0])
        for r in rd.get('keeper', []):
            fc = faced(flat(r)); kx[r['team']][0] += sum(fv * rates[k]['goalOnTarget'] for k, (fv, _) in fc.items()); kx[r['team']][1] += sum(fv for fv, _ in fc.values())
        for tid, (xv, sv) in kx.items():
            o = opp.get((n, tid))
            if o in teams and tid in teams and sv:
                teams[tid]['xgota'] += xv; teams[tid]['sota'] += sv; teams[o]['xgot'] += xv; teams[o]['sot'] += sv
                teams[tid]['otGames'] += 1
        for tid, s in rows.items():
            o = opp.get((n, tid))
            if o in teams and _n(s.get('games')):
                teams[o]['xga'] += xg_of(s); teams[o]['ga'] += int(_n(s.get('goalsScored'))); teams[o]['gaGames'] += 1
    team_out = []
    for t in teams.values():
        g = max(1, t['games'])
        team_out.append({**t, 'xg': round(t['xg'], 1), 'xgNp': round(t['xgNp'], 1), 'xga': round(t['xga'], 1),
                         'diff': round(t['goals'] - t['xg'], 1), 'xgPerGame': round(t['xg'] / g, 2),
                         'xgaPerGame': round(t['xga'] / max(1, t['gaGames']), 2),
                         'xgot': round(t['xgot'], 1), 'xgota': round(t['xgota'], 1),
                         'xgotPerGame': round(t['xgot'] / max(1, t['otGames']), 2), 'xgotaPerGame': round(t['xgota'] / max(1, t['otGames']), 2),
                         'sotPerGame': round(t['sot'] / max(1, t['otGames']), 1)})

    # Spieler-xGOT aus den Sportradar-Ereignissen
    pos = {r['player']: r.get('position') for r in main.get('roster', [])}
    tlf = data / 'timeline-stats.json'
    sr2 = {v: k for k, v in (json.loads(tlf.read_text()).get('playerMap', {}) if tlf.exists() else {}).items()}
    ot = defaultdict(lambda: [0.0, 0, 0])  # xGOT, Würfe aufs Tor, Tore
    def cat(e, pid):
        stt = e.get('shot_type')
        if e.get('method') == 'penalty' or e['type'] == 'seven_m_missed': return 'sevenMetre'
        if stt == 'fast_break': return 'fastBreak'
        if stt == 'pivot': return 'pivot'
        if stt == 'breakthrough': return 'rest'
        pp = pos.get(pid)
        return 'wing' if pp in ('LW', 'RW') else 'pivot' if pp == 'P' else 'nineMetre'
    for fr in (data / 'match-reports').glob('*.json'):
        if fr.name == 'index.json':
            continue
        for e in json.loads(fr.read_text()).get('timeline', []):
            ps = e.get('players', [])
            if e['type'] == 'score_change':
                sid = (e.get('scorer') or {}).get('id'); goal = 1
                if not any(x.get('type') == 'goalkeeper' for x in ps):  # leeres Tor: aufs Tor = sicheres Tor (xGOT 1,0); xG-Annahme 0,95 siehe live_xg.py
                    pid = sr2.get(sid)
                    if pid: ot[pid][0] += 1.0; ot[pid][1] += 1; ot[pid][2] += 1
                    continue
            elif e['type'] in ('shot_saved', 'seven_m_missed'):
                if not any(x.get('type') == 'saved' for x in ps): continue
                sid = (e.get('player') or {}).get('id') or next((x.get('id') for x in ps if x.get('type') == 'shot'), None); goal = 0
            else:
                continue
            pid = sr2.get(sid)
            if not pid: continue
            k = cat(e, pid); ot[pid][0] += rates[k]['goalOnTarget']; ot[pid][1] += 1; ot[pid][2] += goal

    # Feldspieler
    players = []
    for row in main.get('field', []):
        s = flat(row); at = attempts(s); shots = sum(a for a, g in at.values())
        if shots < 1:
            continue
        xg = xg_of(s); x7 = at['sevenMetre'][0] * rates['sevenMetre']['conv']
        players.append({'id': row['player'], 'name': PN.get(row['player']), 'team': row['team'],
                        'games': int(_n(s.get('games'))), 'shots': round(shots), 'goals': int(_n(s.get('goalsScored'))),
                        'xg': round(xg, 1), 'xgNp': round(xg - x7, 1), 'goalsNp': int(_n(s.get('goalsScored')) - at['sevenMetre'][1]),
                        'diff': round(_n(s.get('goalsScored')) - xg, 1),
                        'xgot': round(ot[row['player']][0], 1) if row['player'] in ot else None, 'sot': ot[row['player']][1] if row['player'] in ot else None,
                        'gOt': ot[row['player']][2] if row['player'] in ot else None,
                        'mix': {k: [round(a), round(g)] for k, (a, g) in at.items() if a >= 0.5}})

    # Torhüter
    keepers = []
    for row in main.get('keeper', []):
        s = flat(row); fc = faced(s); tot = sum(f for f, sv in fc.values())
        if tot < 1:
            continue
        xga = sum(f * rates[k]['goalOnTarget'] for k, (f, sv) in fc.items())
        ga = _n(s.get('goalKeeperGoalsAgainst')); sv = _n(s.get('goalKeeperShotsSaved'))
        keepers.append({'id': row['player'], 'name': PN.get(row['player']), 'team': row['team'], 'games': int(_n(s.get('games'))),
                        'faced': round(tot), 'saves': int(sv), 'ga': int(ga), 'xga': round(xga, 1), 'xgotAgainst': round(xga, 1), 'prevented': round(xga - ga, 1),
                        'svPct': round(100 * sv / tot, 1) if tot else None, 'xSvPct': round(100 * (1 - xga / tot), 1) if tot else None,
                        'mix': {k: [round(f), round(v)] for k, (f, v) in fc.items() if f >= 0.5}})

    return {'version': 2, 'seasons': used,
            'method': 'Trefferquote je Abschlussart, gepoolt über die laufende und die drei vorherigen Spielzeiten (HBL-Statistik).',
            'rates': rates, 'teams': sorted(team_out, key=lambda t: -t['xg']),
            'players': sorted(players, key=lambda p: -p['xg']), 'keepers': sorted(keepers, key=lambda k: -k['prevented'])}


if __name__ == '__main__':
    data = Path(__file__).resolve().parent.parent / 'site' / 'data'
    out = build(json.loads((data / 'main.json').read_text()), data)
    (data / 'xg.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    print('Saisons:', ', '.join(out['seasons']))
    for k, r in out['rates'].items():
        print(f"  {r['label']:20s} Quote {100*r['conv']:5.1f} % ({r['attempts']} Würfe) · aufs Tor {100*r['goalOnTarget']:5.1f} % ({r['faced']})")
