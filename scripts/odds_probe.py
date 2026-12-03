"""Einmaliger Test OddsPapi: Turnier-ID, Spiel-ID Stuttgart–Göppingen, Pinnacle-Verlauf (ohne Schlüssel-Ausgabe)."""
import json, os, requests
K = os.environ['ODDSPAPI_KEY']; B = 'https://api.oddspapi.io/v4'
def get(path, **p):
    r = requests.get(B + path, params={'apiKey': K, **p}, timeout=60)
    print('GET', path, p, '->', r.status_code, {k: v for k, v in r.headers.items() if 'limit' in k.lower() or 'remaining' in k.lower()})
    try: return r.json()
    except ValueError: print(r.text[:300]); return None
t = get('/tournaments', sportId=22)
lst = t if isinstance(t, list) else (t or {}).get('data', [])
de = [x for x in lst if 'germany' in json.dumps(x).lower()]
print('Turniere Deutschland:', json.dumps(de, ensure_ascii=False)[:1200])
f = get('/fixtures', sportId=22, **{'from': '2026-11-27', 'to': '2026-12-05'})
fl = f if isinstance(f, list) else (f or {}).get('data', [])
print('Fixtures:', len(fl), 'Beispiel:', json.dumps(fl[:1], ensure_ascii=False)[:700])
hit = [x for x in fl if 'stuttgart' in json.dumps(x).lower() and 'pping' in json.dumps(x).lower()]
print('Stuttgart–Göppingen:', json.dumps(hit, ensure_ascii=False)[:800])
if hit:
    fid = hit[0].get('fixtureId')
    h = get('/historical-odds', fixtureId=fid, bookmakers='pinnacle')
    txt = json.dumps(h, ensure_ascii=False)
    print('Länge', len(txt))
    bo = ((h or {}).get('bookmakers') or (h or {}).get('bookmakerOdds') or {}) if isinstance(h, dict) else {}
    pin = bo.get('pinnacle') if isinstance(bo, dict) else None
    print('Schlüssel oben:', list(h)[:15] if isinstance(h, dict) else type(h))
    if pin:
        mk = pin.get('markets', {})
        print('Märkte Pinnacle:', list(mk)[:60])
        for mid in list(mk)[:8]:
            for oid, o in mk[mid].get('outcomes', {}).items():
                snaps = (o.get('players') or {}).get('0')
                if isinstance(snaps, list):
                    print(mid, oid, 'Stände', len(snaps), 'erster', snaps[0], 'letzter', snaps[-1])
                else:
                    print(mid, oid, json.dumps(o)[:200])
    else:
        print(txt[:2000])
    m = get('/markets', sportId=22)
    ml = m if isinstance(m, list) else (m or {}).get('data', [])
    want = set(pin.get('markets', {}).keys()) if pin else set()
    print('Marktnamen:', json.dumps([x for x in ml if str(x.get('marketId')) in want][:40], ensure_ascii=False)[:3000])
