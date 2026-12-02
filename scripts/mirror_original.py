"""Einmalig: spiegelt die Original-Seite (eigene Seite des Nutzers) nach site/ — Programmcode, Daten, Wappen, Spielerbilder.
Läuft auf GitHub Actions (freier Internetzugang)."""
import json, re, hashlib, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse
import requests

BASE = "https://hbl-analysezentrum-96.y2j-champion.chatgpt.site"
SITE = Path("site"); SITE.mkdir(exist_ok=True)
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0 (hbl-analysezentrum mirror)"
log, saved, conflicts = [], {}, []

def get(url, **kw):
    for _ in range(3):
        try:
            r = S.get(url, timeout=60, **kw)
            if r.status_code < 500: return r
        except Exception as e:
            err = e
    return None

def save(rel, content):
    rel = rel.lstrip("/")
    if not rel or rel.endswith("/"):
        return False
    dest = SITE / rel; dest.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.md5(content).hexdigest()
    if rel in saved and saved[rel] != h:
        conflicts.append(rel); return False
    saved[rel] = h; dest.write_bytes(content); return True

# 1. HTML + Code + CSS (transitiv)
html = get(BASE + "/?league=hbl").text
save("index.html", html.encode("utf-8"))
queue, seen = [], set()
def enqueue(u):
    u = u.split("#")[0]
    if u and u not in seen and urlparse(u).netloc in ("", urlparse(BASE).netloc) and not u.startswith("data:"):
        seen.add(u); queue.append(u)
for m in re.findall(r'(?:src|href)="([^"]+)"', html): enqueue(urljoin(BASE + "/", m))
while queue:
    url = queue.pop(0)
    path = urlparse(url).path
    if path.startswith("/api/") or path.startswith("/cdn-cgi/"): continue
    r = get(url)
    if r is None or r.status_code != 200:
        log.append(f"FEHLT {r.status_code if r is not None else '-'} {url}"); continue
    save(path, r.content)
    if path.endswith((".js", ".mjs")):
        t = r.text
        for pat in (r'from\s*[\'"]([^\'"]+)[\'"]', r'import\(\s*[\'"]([^\'"]+)[\'"]\s*\)', r'import\s*[\'"]([^\'"]+)[\'"]'):
            for m in re.findall(pat, t):
                if m.startswith(("/", "./", "../")): enqueue(urljoin(url, m))
    elif path.endswith(".css"):
        for m in re.findall(r'url\(\s*[\'"]?([^\'")]+)', r.text) + re.findall(r'@import\s+[\'"]([^\'"]+)', r.text):
            if not m.startswith("data:"): enqueue(urljoin(url, m))

# 2. Daten
main = get(BASE + "/api/data?file=main.json&league=hbl").content
save("data/main.json", main); D = json.loads(main); V = D["meta"]["version"]
pred = get(BASE + f"/api/data?file=predictions.json&version={V}&league=hbl")
if pred is not None and pred.status_code == 200: save("data/predictions.json", pred.content)
for r in range(1, 41):
    x = get(BASE + f"/api/data?file=round-{r}.json&version={V}&league=hbl")
    if x is not None and x.status_code == 200: save(f"data/round-{r}.json", x.content)
for f in ("assist-network", "timeline-stats", "situations", "half-scores", "player-bios"):
    x = get(BASE + f"/data/{f}.json")
    log.append(f"data/{f}.json -> {x.status_code if x is not None else '-'}")
    if x is not None and x.status_code == 200: save(f"data/{f}.json", x.content)
idx = get(BASE + "/data/match-reports/index.json")
ids = []
if idx is not None and idx.status_code == 200:
    save("data/match-reports/index.json", idx.content)
    ids = sorted(set(re.findall(r"sport_event:(\d+)", idx.text)) | set(re.findall(r'"(?:id|fixtureId|matchId)"\s*:\s*"?(\d{6,})', idx.text)))
def rep(i):
    x = get(BASE + f"/data/match-reports/{i}.json")
    if x is not None and x.status_code == 200: save(f"data/match-reports/{i}.json", x.content); return 1
    return 0
with ThreadPoolExecutor(8) as ex: n = sum(ex.map(rep, ids))
log.append(f"Spielberichte: {n} von {len(ids)}")
def hist(y):
    s = f"{y}-{str(y + 1)[2:]}"
    x = get(BASE + f"/data/history/{s}.json")
    if x is not None and x.status_code == 200: save(f"data/history/{s}.json", x.content); return s
with ThreadPoolExecutor(8) as ex: hs = [h for h in ex.map(hist, range(2000, 2026)) if h]
log.append(f"Archiv-Saisons: {hs}")

# 3. Wappen und Spielerbilder (Original liefert sie über einen Bild-Proxy)
team_ids = {t.get("id") or t.get("team_id") for t in D["teams"]} | {m.get("homeId") for m in D["matches"]} | {m.get("awayId") for m in D["matches"]}
def crest(t):
    if not t: return 0
    x = get(BASE + f"/assets/crests/{t}.png")
    if x is not None and x.status_code == 200: save(f"assets/crests/{t}.png", x.content); return 1
    return 0
with ThreadPoolExecutor(8) as ex: nc = sum(ex.map(crest, team_ids))
log.append(f"Wappen: {nc} von {len(team_ids)}")
def photo(p):
    ok = 0
    for size, suffix in ((120, ""), (360, "_l")):
        x = get(BASE + f"/api/player-image?league=hbl&photo=2&id={p['id']}&size={size}&v={V}")
        if x is not None and x.status_code == 200 and x.headers.get("content-type", "").startswith("image"):
            save(f"assets/players/{p['id']}{suffix}.webp", x.content); ok += 1
    return ok
with ThreadPoolExecutor(8) as ex: np_ = sum(ex.map(photo, D["players"]))
log.append(f"Spielerbilder: {np_} Dateien für {len(D['players'])} Spieler")
log.append("KONFLIKTE (gleicher Pfad, anderer Inhalt): " + json.dumps(conflicts))
log.append(f"Dateien gesamt: {len(saved)}")
Path("docs/original/mirror_log.txt").write_text("\n".join(log), encoding="utf-8")
print("\n".join(log))
