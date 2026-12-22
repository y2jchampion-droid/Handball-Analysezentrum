"""Welche Handball-Wettbewerbe (Männer) liefert Sportradar mit welcher Datentiefe? Gibt nur Abdeckung und Zählwerte aus."""
import json, os, time
from pathlib import Path
import requests
cfg = json.loads((Path(__file__).resolve().parent.parent / 'config.json').read_text())
BASE = f"https://api.sportradar.com/handball/{next(iter(cfg['leagues'].values()))['sportradar']['access_level']}/v2/en"
H = {'x-api-key': os.environ['SPORTRADAR_KEY']}
def get(p):
    for i in range(4):
        r = requests.get(BASE + p, headers=H, timeout=60); time.sleep(1.2)
        if r.status_code == 429: time.sleep(4); continue
        return r.json() if r.status_code == 200 else None
comps = [c for c in (get('/competitions.json') or {}).get('competitions', []) if c.get('gender', 'men') == 'men' and 'Women' not in c['name'] and 'U1' not in c['name'] and 'U2' not in c['name']]
print('Wettbewerbe Männer:', len(comps))
rows = []
for c in comps:
    ss = sorted((get(f"/competitions/{c['id']}/seasons.json") or {}).get('seasons', []), key=lambda s: s.get('start_date', ''))
    if not ss or ss[-1].get('end_date', '') < '2026-09-01': continue
    s = ss[-1]; info = get(f"/seasons/{s['id']}/info.json") or {}
    cov = (info.get('coverage') or {}).get('sport_event_properties') or {}
    row = [c['name'], (c.get('category') or {}).get('name', ''), s['name'], int(bool(cov.get('basic_play_by_play'))), int(bool(cov.get('basic_player_stats'))), int(bool(cov.get('basic_team_stats'))), int(bool(cov.get('lineups'))), '', '']
    if cov.get('basic_play_by_play') and cov.get('basic_player_stats'):
        sm = (get(f"/seasons/{s['id']}/summaries.json?limit=60") or {}).get('summaries', [])
        closed = [x for x in sm if x.get('sport_event_status', {}).get('status') == 'closed']
        if closed:
            tl = (get(f"/sport_events/{closed[-1]['sport_event']['id']}/timeline.json") or {}).get('timeline', [])
            shots = [e for e in tl if e['type'] in ('score_change', 'shot_saved', 'shot_off_target', 'shot_blocked')]
            row[7] = f"{len(tl)} Ereign."; row[8] = f"Wurfart {sum(1 for e in shots if e.get('shot_type'))}/{len(shots)} · Zone {sum(1 for e in shots if e.get('zone'))} · TW-Wechsel {sum(1 for e in tl if e['type']=='substitution')}"
    rows.append(row); print(' | '.join(map(str, row)), flush=True)
