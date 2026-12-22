import re, json, requests
H = {'User-Agent': 'Mozilla/5.0 7Scouting'}
for root in ('https://ehfcl.eurohandball.com', 'https://ehfel.eurohandball.com'):
    h = requests.get(root + '/men/2026-27/clubs/', headers=H, timeout=60).text
    print('\n=====', root)
    for m in list(re.finditer(r'umbraco/api[^"\'\s]{0,200}', h))[:8]: print('API', m.group(0))
    for m in list(re.finditer(r'(competition|round|content|club)[A-Za-z]*["\']?\s*[:=]\s*["\']?([-\w]{6,})', h, re.I))[:15]: print('ID', m.group(0)[:120])
    for m in list(re.finditer(r'/clubs/details/[-\w]+/[^"]*', h))[:2]: print('LINK', m.group(0)[:150])
    ids = list(dict.fromkeys(re.findall(r'/clubs/details/([-\w]+)/', h)))
    # Beispiel: Link-Text um eine Club-ID
    i = h.find(ids[0]); print('KONTEXT', re.sub(r'\s+', ' ', h[i - 600:i + 600]))
# EL bekannte Endpunkte (aus ehf-core.mjs)
r = requests.get('https://ehfel.eurohandball.com/umbraco/api/competitionapi/GetStandingMatches', params={'culture': 'en-US', 'competitionId': '0LdFJEv4Xeq34p7ZoHYnNQ', 'contentId': 138797}, headers=H, timeout=60)
print('\nEL Spielplan-API', r.status_code, r.text[:300])
try:
    j = r.json(); m = j['matches'][0]; print('Felder match:', list(m.keys())); print('homeTeam:', json.dumps(m['homeTeam']['team'])[:400])
except Exception as e: print('Fehler', e)
