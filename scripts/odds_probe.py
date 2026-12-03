"""Einmaliger Test: Pinnacle-Schlusslinie eines beendeten Spiels suchen (keine Schlüssel-Ausgabe)."""
import json, os, requests
H = {'x-portal-apikey': os.environ['PINNACLE_KEY']}
B = 'https://pinnodds.com'
def get(path, **p):
    r = requests.get(B + path, headers=H, params=p, timeout=30)
    print('GET', path, p, '->', r.status_code)
    try: return r.json()
    except ValueError: print(r.text[:300]); return None
for mode in ('prematch', 'live'):
    d = get('/api/drops', mode=mode, sport_id=15, min_drop_pct=0, max_age_sec=172800)
    txt = json.dumps(d, ensure_ascii=False)
    print('Antwort-Länge', len(txt), 'Ausschnitt:', txt[:600])
    items = d if isinstance(d, list) else (d or {}).get('drops') or (d or {}).get('data') or []
    hits = [x for x in items if 'stuttgart' in json.dumps(x).lower() or 'goppingen' in json.dumps(x).lower() or 'göppingen' in json.dumps(x).lower()]
    print('Treffer Stuttgart/Göppingen:', len(hits))
    for x in hits[:15]:
        print(json.dumps(x, ensure_ascii=False)[:500])
    ids = sorted({x.get('event_id') for x in hits if isinstance(x, dict) and x.get('event_id')})
    for eid in ids[:2]:
        det = get('/kit/v1/details', event_id=eid)
        print(json.dumps(det, ensure_ascii=False)[:1500])
