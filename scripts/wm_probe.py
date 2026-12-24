"""Prüft, welche Daten Sportradar zur Handball-WM 2027 und zu Länderspielen (Vorbereitung) liefert. Gibt nur Namen, IDs und Zählwerte aus."""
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
comps = (get('/competitions.json') or {}).get('competitions', [])
KEY = ('world', 'friendl', 'international', 'nations', 'test', 'cup', 'trophy', 'golden league', 'four nations', 'euro cup')
cand = [c for c in comps if any(k in c['name'].lower() for k in KEY) and 'women' not in c['name'].lower() and c.get('gender', 'men') != 'women' and not any(u in c['name'] for u in ('U1', 'U2', 'Youth', 'Junior', 'Beach'))]
print('Kandidaten:', len(cand))
for c in cand:
    ss = sorted((get(f"/competitions/{c['id']}/seasons.json") or {}).get('seasons', []), key=lambda s: s.get('start_date', ''))
    rel = [s for s in ss if s.get('end_date', '') >= '2026-11-01']
    print(f"\n# {c['name']} | {(c.get('category') or {}).get('name','')} | {c['id']} | Saisons gesamt {len(ss)}")
    for s in rel[-2:]:
        info = get(f"/seasons/{s['id']}/info.json") or {}
        cov = (info.get('coverage') or {}).get('sport_event_properties') or {}
        sm = (get(f"/seasons/{s['id']}/summaries.json?limit=200") or {}).get('summaries', [])
        win = [x for x in sm if '2026-12-01' <= x['sport_event'].get('start_time', '')[:10] <= '2027-02-01']
        comp = sorted({c_['name'] for x in win for c_ in x['sport_event'].get('competitors', [])})
        print(f"  Saison {s['name']} {s['id']} {s.get('start_date')}–{s.get('end_date')} · PbP {int(bool(cov.get('basic_play_by_play')))} Spielerstat {int(bool(cov.get('basic_player_stats')))} Lineups {int(bool(cov.get('lineups')))} · Spiele {len(sm)}, davon Dez/Jan {len(win)}")
        if win: print('   Teams Dez/Jan:', ', '.join(comp[:40]))
        if win: print('   Beispiele:', ' ; '.join(f"{x['sport_event']['start_time'][:10]} {' – '.join(c_['name'] for c_ in x['sport_event'].get('competitors', []))}" for x in win[:12]))
        if 'World' in c['name'] and sm:
            gs = get(f"/seasons/{s['id']}/competitors.json") or {}
            print('   Teilnehmer:', len(gs.get('season_competitors', [])))
            st = get(f"/seasons/{s['id']}/standings.json") or {}
            print('   Tabellen/Gruppen:', len((st.get('standings') or [{}])[0].get('groups', [])) if st.get('standings') else 0)
