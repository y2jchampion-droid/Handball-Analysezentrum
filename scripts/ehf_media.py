"""Vereinslogos und Spielerfotos/-daten von den offiziellen EHF-Seiten (Champions League, European League).

Ordnet EHF-Spieler den Sportradar-Spielern zu (Geburtsdatum + Nachname, sonst Nachname + Vorname im selben Team),
Vereine über die Mehrheit ihrer zugeordneten Spieler. Logos und Fotos werden verkleinert nach site/assets/ec/ gelegt
(nur fehlende), die Zuordnung steht in site/data/ec/ehf-media.json.

    python3 scripts/ehf_media.py          # braucht Netzzugang zu eurohandball.com (GitHub Actions)
"""
import html, io, json, re, time, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import requests
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
EC = ROOT / 'site' / 'data' / 'ec'; ASSETS = ROOT / 'site' / 'assets' / 'ec'
(ASSETS / 'crests').mkdir(parents=True, exist_ok=True); (ASSETS / 'players').mkdir(parents=True, exist_ok=True)
H = {'User-Agent': 'Mozilla/5.0 (7Scouting Fan-Analyse)'}
SITES = {'cl': ('https://ehfcl.eurohandball.com', '-Gd1tlJGDXtuVGsp4I0Chg'), 'el': ('https://ehfel.eurohandball.com', '0LdFJEv4Xeq34p7ZoHYnNQ')}
POSMAP = {'Goalkeeper': 'G', 'Left Wing': 'LW', 'Right Wing': 'RW', 'Left Back': 'LB', 'Right Back': 'RB', 'Centre Back': 'CB', 'Center Back': 'CB', 'Line Player': 'P'}


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)


def safe(s):
    return re.sub(r'[^-\w]', '_', s)


def get(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60, **kw)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 + 2 * i)
    return None


def save_img(url, path, size):
    if path.exists():
        return True
    r = get(url)
    if not r:
        return False
    try:
        im = Image.open(io.BytesIO(r.content))
        im = im.convert('RGBA') if 'crests' in str(path) else im.convert('RGB')
        im.thumbnail((size, size))
        im.save(path, 'PNG' if path.suffix == '.png' else 'JPEG', **({} if path.suffix == '.png' else {'quality': 82}))
        return True
    except Exception:
        return False


media = json.loads((EC / 'ehf-media.json').read_text(encoding='utf-8')) if (EC / 'ehf-media.json').exists() else {'teams': {}, 'players': {}}
for key, (root, comp) in SITES.items():
    sr = json.loads((EC / f'{key}.json').read_text(encoding='utf-8'))
    srp = [p for p in sr['players']]
    by_dob = defaultdict(list); by_last = defaultdict(list)
    for p in srp:
        last, _, first = (p.get('name') or '').partition(',')
        p['_last'], p['_first'] = norm(last), norm(first)
        if p.get('dob'):
            by_dob[p['dob'][:10]].append(p)
        by_last[p['_last']].append(p)
    page = get(root + '/men/2026-27/clubs/')
    if not page:
        print(key, 'Vereinsseite nicht erreichbar'); continue
    clubs = re.findall(r'<a href="/men/2026-27/clubs/details/([-\w]+)/[^"]*" class="tg-item" title="([^"]*)">\s*<img[^>]*data-src="([^"]+)"[^>]*alt="([^"]*)"', page.text)
    print(key, 'EHF-Vereine', len(clubs))
    n_pl = n_match = 0
    for cid, title, logo, alt in clubs:
        name = html.unescape(title); country = (re.search(r'\((\w{3})\)', html.unescape(alt)) or [None, None])[1]
        r = get(root + '/umbraco/api/clubdetailsapi/Players', params={'culture': 'en-US', 'competitionId': comp, 'clubId': cid, 'contentId': 138796})
        if not r:
            continue
        data = r.json(); votes = Counter(); matched = []
        for p in (data.get('players') or []) + (data.get('goalKeepers') or []):
            per = p.get('person') or {}; n_pl += 1
            last, first, dob = norm(per.get('lastName')), norm(per.get('firstName')), (per.get('dateOfBirth') or '')[:10]
            cand = [q for q in by_dob.get(dob, []) if q['_last'] == last or last in q['_last'] or q['_last'] in last]
            if not cand:
                cand = [q for q in by_last.get(last, []) if q['_first'][:3] == first[:3]]
            if len(cand) != 1:
                continue
            q = cand[0]; votes[q['team']] += 1; n_match += 1
            photo = (p.get('photos') or {}).get('w360') or (p.get('newPhoto') or {}).get('w360')
            fn = ASSETS / 'players' / (safe(p['id']) + '.jpg')
            ok = bool(photo) and save_img(photo, fn, 320)
            matched.append(q['id'])
            media['players'][q['id']] = {'photo': f'assets/ec/players/{fn.name}' if ok else None, 'shirt': p.get('shirtNumber'), 'pos': POSMAP.get(p.get('playingPosition')),
                                         'dob': per.get('dateOfBirth'), 'height': per.get('height'), 'weight': per.get('weight'), 'nation': per.get('nationAbbreviation'), 'ehf': p['id']}
        if votes:
            tid, n = votes.most_common(1)[0]
            fn = ASSETS / 'crests' / (safe(cid) + '.png')
            ok = save_img(html.unescape(logo), fn, 160)
            media['teams'][tid] = {'logo': f'assets/ec/crests/{fn.name}' if ok else None, 'ehfName': name, 'country': country, 'ehf': cid}
        time.sleep(0.5)
    print(key, 'EHF-Spieler', n_pl, 'zugeordnet', n_match)
(EC / 'ehf-media.json').write_text(json.dumps(media, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
print('Teams mit Logo', sum(1 for t in media['teams'].values() if t.get('logo')), '· Spieler mit Foto', sum(1 for p in media['players'].values() if p.get('photo')))
