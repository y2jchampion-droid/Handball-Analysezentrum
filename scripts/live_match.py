"""Lädt Spielverlauf und Statistik eines laufenden oder heutigen Spiels (Sportradar) nach <out>/live/.
Aufruf im Workflow live-match.yml: python scripts/live_match.py --team Hannover --out _intern"""
import argparse, json, os, time
from datetime import datetime, timezone
from pathlib import Path
import requests

ap = argparse.ArgumentParser(); ap.add_argument('--team', default='Hannover'); ap.add_argument('--out', required=True)
A = ap.parse_args()
CFG = json.load(open('config.json'))['leagues']['hbl']['sportradar']
base = f"https://api.sportradar.com/handball/{CFG['access_level']}/v2/en"; hdr = {'x-api-key': os.environ['SPORTRADAR_KEY']}
summ, start = [], 0
while True:
    r = requests.get(f"{base}/seasons/{CFG['season_id']}/summaries.json", params={'start': start, 'limit': 100}, headers=hdr, timeout=60); r.raise_for_status()
    page = r.json().get('summaries', []); summ += page
    if len(page) < 100: break
    start += 100; time.sleep(1.2)
today = datetime.now(timezone.utc).date().isoformat()
cand = [s for s in summ if s['sport_event'].get('start_time', '')[:10] == today and any(A.team.lower() in c['name'].lower() for c in s['sport_event']['competitors'])]
if not cand: raise SystemExit('Kein Spiel heute gefunden')
ev = cand[0]['sport_event']['id']; time.sleep(1.2)
r = requests.get(f'{base}/sport_events/{ev}/timeline.json', headers=hdr, timeout=60); r.raise_for_status()
out = Path(A.out) / 'live'; out.mkdir(parents=True, exist_ok=True)
(out / 'match.json').write_text(json.dumps(r.json(), ensure_ascii=False))
st = r.json().get('sport_event_status', {})
print('Abgerufen:', st.get('status'), st.get('match_status'), f"{len(r.json().get('timeline', []))} Ereignisse")
