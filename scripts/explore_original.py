"""Einmalige Erkundung: Original-Seite rendern (Screenshots, Quellcode, Datenquellen) und Bild-URL-Varianten testen.
Ergebnis: docs/original/"""
import json, re, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright

START = "https://hbl-analysezentrum-96.y2j-champion.chatgpt.site/?league=hbl"
OUT = Path("docs/original"); (OUT / "shots").mkdir(parents=True, exist_ok=True); (OUT / "files").mkdir(exist_ok=True)
log, saved = [], {}

def safe(u): return re.sub(r"[^A-Za-z0-9._-]+", "_", u.split("//", 1)[-1])[:120]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 900}, locale="de-DE")
    pg = ctx.new_page()
    def on_resp(r):
        try:
            ct = r.headers.get("content-type", "")
            body = None
            if any(k in ct for k in ("json", "javascript", "css", "html", "text", "zip", "octet")):
                try: body = r.body()
                except Exception: body = None
            log.append(f"{r.status} {r.request.method} {ct.split(';')[0]:28} {len(body) if body is not None else '-':>9} {r.url[:200]}")
            if body is not None and r.url not in saved and len(body) < 3_000_000 and "zip" not in ct:
                fn = OUT / "files" / safe(r.url); fn.write_bytes(body); saved[r.url] = str(fn)
        except Exception as e:
            log.append(f"FEHLER {e}")
    pg.on("response", on_resp)
    pg.goto(START, wait_until="networkidle", timeout=90000); pg.wait_for_timeout(5000)
    pg.screenshot(path=str(OUT / "shots/00_start_full.png"), full_page=True)
    (OUT / "dom_start.html").write_text(pg.content()[:1_500_000], encoding="utf-8")
    hrefs = pg.eval_on_selector_all("a[href]", "els=>[...new Set(els.map(e=>e.getAttribute('href')))]")
    tabs = [h for h in hrefs if h and h.startswith("#")][:16]
    log.append("TABS: " + json.dumps(tabs))
    for i, h in enumerate(tabs, 1):
        try:
            pg.goto(START.split("#")[0] + h, wait_until="networkidle", timeout=60000); pg.wait_for_timeout(2500)
            name = f"{i:02d}_{h.strip('#') or 'x'}"
            pg.screenshot(path=str(OUT / f"shots/{name}.png"), full_page=True)
            (OUT / f"shots/{name}.txt").write_text(pg.inner_text("body")[:20000], encoding="utf-8")
        except Exception as e:
            log.append(f"Tab {h} Fehler: {e}")
    mp = ctx.new_page(); mp.set_viewport_size({"width": 390, "height": 844})
    mp.goto(START, wait_until="networkidle"); mp.wait_for_timeout(3000)
    mp.screenshot(path=str(OUT / "shots/99_mobile_start.png"), full_page=True)
    b.close()
(OUT / "network.txt").write_text("\n".join(log), encoding="utf-8")

# Datenbank-ZIP der Original-Seite
subprocess.run(["curl", "-sS", "-m", "60", "-o", "/tmp/db.zip", "https://hbl-analysezentrum-96.y2j-champion.chatgpt.site/download/HBL_Datenbank.zip"])
z = subprocess.run(["unzip", "-l", "/tmp/db.zip"], capture_output=True, text=True)
(OUT / "datenbank_inhalt.txt").write_text(z.stdout + z.stderr, encoding="utf-8")

# Bild-Test
hpi = json.loads(Path("data/hbl_hpi.json").read_text(encoding="utf-8"))
u = next(x["bild"] for x in hpi if x["bild"])
variants = {"original (size=800)": u, "size=96": u.replace("size=800", "size=96"), "size=100": u.replace("size=800", "size=100"),
            "size=200": u.replace("size=800", "size=200")}
res = []
for name, url in variants.items():
    for ref in (None, "https://hpi.handball-bundesliga.de/"):
        cmd = ["curl", "-s", "-o", "/dev/null", "-m", "30", "-w", "%{http_code} %{content_type} %{size_download}", url]
        if ref: cmd[1:1] = ["-e", ref]
        r = subprocess.run(cmd, capture_output=True, text=True)
        res.append(f"{name:22} Referer={'ja ' if ref else 'nein'} -> {r.stdout}")
(OUT / "bildtest.txt").write_text(u + "\n" + "\n".join(res), encoding="utf-8")
print("\n".join(res))
