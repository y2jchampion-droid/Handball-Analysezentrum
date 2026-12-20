"""Expected Goals (xG) für Teams, Feldspieler und Torhüter aus den HBL-Wurfstatistiken.

Jeder Wurf erhält die Trefferwahrscheinlichkeit seiner Abschlussart. Die Quoten je Abschlussart
werden über die laufende und die drei vorherigen Spielzeiten gepoolt (geglättet).

Abschlussarten (HBL): Außen, Rückraum (9 m), Kreis, Gegenstoß, Fernwurf (eigene Hälfte), Siebenmeter
und „Durchbruch/sonstige“ = Feldwürfe ohne eigene Kategorie (überwiegend Durchbrüche).

- Team xG: Würfe je Abschlussart × Ligaquote. Team xGA: xG der jeweiligen Gegner (aus den Spieltagsdaten).
- Spieler xG: wie Team. Würfe einer Art ohne Treffer kennt die HBL-Statistik nicht einzeln
  (Quote 0 % ohne Wurfzahl); sie fallen in „Durchbruch/sonstige“.
- Torhüter: Würfe aufs Tor je Art × (1 − Ligaparadenquote der Art) = erwartete Gegentore;
  verhinderte Tore = erwartete − tatsächliche Gegentore.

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
                              'ga': 0, 'xga': 0.0, 'gaGames': 0}
    opp = {}
    for x in main.get('matches', []):
        if x.get('heimtore') is not None:
            opp[(x['spieltag'], x['homeId'])] = x['awayId']; opp[(x['spieltag'], x['awayId'])] = x['homeId']
    for n in main.get('rounds', []):
        f = data / f'round-{n}.json'
        if not f.exists():
            continue
        rows = {r['team']: flat(r) for r in json.loads(f.read_text()).get('team', [])}
        for tid, s in rows.items():
            o = opp.get((n, tid))
            if o in teams and _n(s.get('games')):
                teams[o]['xga'] += xg_of(s); teams[o]['ga'] += int(_n(s.get('goalsScored'))); teams[o]['gaGames'] += 1
    team_out = []
    for t in teams.values():
        g = max(1, t['games'])
        team_out.append({**t, 'xg': round(t['xg'], 1), 'xgNp': round(t['xgNp'], 1), 'xga': round(t['xga'], 1),
                         'diff': round(t['goals'] - t['xg'], 1), 'xgPerGame': round(t['xg'] / g, 2),
                         'xgaPerGame': round(t['xga'] / max(1, t['gaGames']), 2)})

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
                        'faced': round(tot), 'saves': int(sv), 'ga': int(ga), 'xga': round(xga, 1), 'prevented': round(xga - ga, 1),
                        'svPct': round(100 * sv / tot, 1) if tot else None, 'xSvPct': round(100 * (1 - xga / tot), 1) if tot else None,
                        'mix': {k: [round(f), round(v)] for k, (f, v) in fc.items() if f >= 0.5}})

    return {'version': 1, 'seasons': used,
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
