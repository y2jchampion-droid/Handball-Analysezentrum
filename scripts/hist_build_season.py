"""Baut site/data/history/<saison>.json für eine ältere HBL-Saison direkt aus der HBL-Schnittstelle.
Aufruf: python scripts/hist_build_season.py <seasonId> <saison, z.B. 2017-18>
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site_data as B
import archive_season

sid, name = sys.argv[1], sys.argv[2]
B.SEASON = sid
roster_data, teams_resp, fixtures_resp, rounds_resp, po_field, po_keeper, team_ov = B.fetch_hbl()
teams = B.build_teams(teams_resp)
names = {t['id']: t['name'] for t in teams}
roster = [{'team': r['entityId'], 'player': r['personId'], 'position': r.get('position'), 'bib': r.get('bib')} for r in roster_data]
persons = {**B.includes(po_field, 'persons'), **B.includes(po_keeper, 'persons')}
players = [B.person_row(pid, p, B.ISO_NOW) for pid, p in persons.items()]
matches = B.build_matches(fixtures_resp, names, {})
d = {'players': players, 'teams': teams, 'roster': roster, 'matches': matches, 'hpi': [], 'crunch': [],
     'field': B.stat_rows(po_field), 'keeper': B.stat_rows(po_keeper), 'team': B.stat_rows(team_ov, with_player=False)}
h = archive_season.archive(d)
out = B.ROOT / 'site' / 'data' / 'history' / f'{name}.json'
out.write_text(json.dumps(h, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
keys = sorted({k for r in h['field'] for k in r})
print(f'{name}: Teams {len(teams)}, Spiele {len(h["matches"])}, Feldspieler {len(h["field"])}, Torhüter {len(h["keeper"])}, Kader {len(h["roster"])}')
print('Feldspieler-Felder:', keys)
print('Positionen:', sorted({r.get("position") for r in roster if r.get("position")}))
