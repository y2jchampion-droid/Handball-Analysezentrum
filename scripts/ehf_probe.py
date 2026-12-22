import re, json, requests, html as H_
H = {'User-Agent': 'Mozilla/5.0 7Scouting'}
for root, comp in (('https://ehfel.eurohandball.com', '0LdFJEv4Xeq34p7ZoHYnNQ'), ('https://ehfcl.eurohandball.com', '-Gd1tlJGDXtuVGsp4I0Chg')):
    h = requests.get(root + '/men/2026-27/clubs/', headers=H, timeout=60).text
    links = re.findall(r'href="(/men/2026-27/clubs/details/[^"]+)"', h)
    print('\n=====', root, 'Links', len(links))
    d = requests.get(root + H_.unescape(links[0]), headers=H, timeout=60); hd = d.text; print('Detail', d.status_code, len(hd))
    for m in list(re.finditer(r'(roundid|round-id|roundId|contentid|contentId|clubid|clubId|competitionid|competitionId)\W{1,4}([-\w]+)', hd))[:12]: print('ID', m.group(0)[:100])
    for m in list(re.finditer(r'umbraco/api/[^"\'\s]{0,160}', hd))[:10]: print('API', m.group(0))
    cid = re.search(r'/clubs/details/([-\w]+)/', links[0]).group(1)
    for path in ('clubdetailsapi/Players',):
        for rid in ('Xg2Ubz1_S9dxy0p0unxCBg', ''):
            r = requests.get(root + '/umbraco/api/' + path, params={'culture': 'en-US', 'competitionId': comp, 'clubId': cid, 'roundId': rid, 'contentId': 138796}, headers=H, timeout=60)
            print(path, rid, r.status_code, r.text[:400].replace('\n', ' '))
