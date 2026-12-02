"""Einmalige Erkundung: Von welchen Adressen lädt hpi.handball-bundesliga.de seine Tabellendaten?
Öffnet die Seite headless, protokolliert JSON-Antworten (URL, Methode, Statuscode, Kopf der Antwort)
und den sichtbaren Tabellentext. Ergebnis: docs/hpi_discovery.txt"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://hpi.handball-bundesliga.de/"
out = []
def log(*a): out.append(" ".join(str(x) for x in a))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 1600}, locale="de-DE")
    def on_resp(r):
        try:
            ct = r.headers.get("content-type", "")
            if r.request.resource_type in ("xhr", "fetch") or "json" in ct:
                body = ""
                try: body = r.text()[:1500]
                except Exception as e: body = f"<nicht lesbar: {e}>"
                log("\n--- ANTWORT", r.request.method, r.status, r.url, "\n    content-type:", ct, "\n    Beginn:", body)
        except Exception as e:
            log("Fehler beim Protokollieren:", e)
    pg.on("response", on_resp)
    pg.on("requestfailed", lambda r: log("FEHLGESCHLAGEN:", r.url))
    pg.goto(URL, wait_until="networkidle", timeout=60000)
    pg.wait_for_timeout(3000)
    log("\n=== Titel:", pg.title())
    log("\n=== Sichtbarer Text (Anfang) ===\n", pg.inner_text("body")[:3000])
    log("\n=== Auswahlfelder/Buttons ===")
    for sel in ("select", "button", "[role=tab]", "[role=combobox]"):
        for el in pg.query_selector_all(sel)[:25]:
            try: log(sel, "|", (el.inner_text() or "").strip()[:60].replace("\n", " "))
            except Exception: pass
    log("\n=== Skripte ===")
    for s in pg.query_selector_all("script[src]"):
        log(s.get_attribute("src"))
    b.close()

Path("docs").mkdir(exist_ok=True)
Path("docs/hpi_discovery.txt").write_text("\n".join(out), encoding="utf-8")
print("\n".join(out)[:4000])
