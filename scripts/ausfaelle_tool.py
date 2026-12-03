"""Hilfswerkzeug für die Pflege von config/ausfaelle.json.

  python3 scripts/ausfaelle_tool.py kader [Verein]   Kader mit HBL-IDs (zum Zuordnen von Namen)
  python3 scripts/ausfaelle_tool.py suche NAME       Spieler per Namensteil finden
  python3 scripts/ausfaelle_tool.py pruefen          Liste prüfen (IDs, Status, Datumsangaben) und Wirkung anzeigen
"""
import json
import sys
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'site' / 'data'
LIST = ROOT / 'config' / 'ausfaelle.json'
STATUS = {'fällt aus', 'fraglich', 'zurück'}
ORIGIN = {'recherche', 'manuell'}


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ' '.join(s.split())


def load():
    main = json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    teams = {t['id']: t['name'] for t in main['teams']}
    people = {p['id']: ' '.join(p['name'].split()) for p in main['players']}
    roster = [(r['team'], r['player'], r.get('position', '')) for r in main['roster']]
    return main, teams, people, roster


def kader(arg):
    _, teams, people, roster = load()
    for tid, tname in sorted(teams.items(), key=lambda x: x[1]):
        if arg and norm(arg) not in norm(tname):
            continue
        print(f'\n{tname}  team={tid}')
        for t, p, pos in sorted(roster, key=lambda r: people.get(r[1], '')):
            if t == tid:
                print(f'  {people.get(p, "?"):32s} {pos:3s} player={p}')


def suche(arg):
    _, teams, people, roster = load()
    team_of = {p: t for t, p, _ in roster}
    hits = [(n, p) for p, n in people.items() if norm(arg) in norm(n) and p in team_of]
    for n, p in sorted(hits):
        print(f'{n:32s} {teams.get(team_of[p], "?"):28s} player={p} team={team_of[p]}')
    if not hits:
        print('kein Treffer')


def pruefen():
    main, teams, people, roster = load()
    team_of = {p: t for t, p, _ in roster}
    data = json.loads(LIST.read_text(encoding='utf-8'))
    errors = []
    for i, e in enumerate(data.get('entries', [])):
        tag = f'Eintrag {i + 1} ({e.get("name", "?")})'
        if e.get('player') not in team_of:
            errors.append(f'{tag}: unbekannte player-ID')
        elif e.get('team') and e['team'] != team_of[e['player']]:
            errors.append(f'{tag}: team passt nicht zum Kader ({teams.get(team_of[e["player"]])})')
        if e.get('status') not in STATUS:
            errors.append(f'{tag}: status muss einer von {sorted(STATUS)} sein')
        if e.get('origin') not in ORIGIN:
            errors.append(f'{tag}: origin muss "recherche" oder "manuell" sein')
        for k in ('reported', 'until'):
            if e.get(k):
                try:
                    date.fromisoformat(e[k])
                except ValueError:
                    errors.append(f'{tag}: {k} kein Datum (YYYY-MM-DD)')
        if e.get('origin') == 'recherche' and not (e.get('source') or '').startswith('http'):
            errors.append(f'{tag}: Quelle (URL) fehlt')
        if e.get('origin') == 'recherche' and not e.get('reported'):
            errors.append(f'{tag}: Meldungsdatum fehlt')
    if errors:
        print('FEHLER:\n  ' + '\n  '.join(errors))
        sys.exit(1)
    sys.path.insert(0, str(ROOT / 'scripts'))
    import absences
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    pred = json.loads((DATA / 'predictions.json').read_text(encoding='utf-8'))
    reports = []
    for p in sorted((DATA / 'match-reports').glob('*.json')):
        if p.stem != 'index':
            r = json.loads(p.read_text(encoding='utf-8'))
            if r.get('sport_event_status', {}).get('status') in ('closed', 'ended'):
                reports.append(r)
    active = absences.build(main, tl, reports, pred, data)
    print(f'OK: {len(data.get("entries", []))} Einträge in der Liste, {len(active)} aktive Ausfälle (inkl. Spielberichte):')
    for a in sorted(active, key=lambda a: teams.get(a['team'], '')):
        print(f'  {teams.get(a["team"], "?")[:24]:24s} {a["name"]:28s} {a["status"]:22s} {a["origin"]:13s} Effekt {a["effect"]}')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    arg = ' '.join(sys.argv[2:])
    {'kader': lambda: kader(arg), 'suche': lambda: suche(arg), 'pruefen': pruefen}.get(cmd, lambda: print(__doc__))()
