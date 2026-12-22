"""Prüft die EHF-Seiten (CL/EL) auf Vereinslogos, Kader-API und Spielerfotos. Gibt nur Strukturen aus."""
import re, json, requests
H = {'User-Agent': 'Mozilla/5.0 7Scouting'}
for root in ('https://ehfcl.eurohandball.com', 'https://ehfel.eurohandball.com'):
    url = root + '/men/2026-27/clubs/'
    r = requests.get(url, headers=H, timeout=60); print('\n=====', url, r.status_code, len(r.text))
    h = r.text
    ids = list(dict.fromkeys(re.findall(r'/clubs/details/([-\w]+)/', h))); print('Club-IDs:', len(ids), ids[:3])
    for k in ('competitionId', 'contentId', 'roundId', 'clubdetailsapi', 'logo', 'data-'):
        for m in list(re.finditer(k, h))[:3]:
            print(k, '…', re.sub(r'\s+', ' ', h[max(0, m.start() - 120):m.start() + 160]))
    imgs = re.findall(r'<img[^>]+src="([^"]+)"[^>]*alt="([^"]*)"', h)
    print('Bilder:', len(imgs), imgs[:5])
    if ids:
        d = requests.get(root + f'/men/2026-27/clubs/details/{ids[0]}/', headers=H, timeout=60); hd = d.text
        print('Detailseite', d.status_code, len(hd))
        for k in ('competitionId', 'contentId', 'roundId', 'Players', 'api/'):
            for m in list(re.finditer(k, hd))[:2]:
                print(' D', k, '…', re.sub(r'\s+', ' ', hd[max(0, m.start() - 150):m.start() + 200]))
