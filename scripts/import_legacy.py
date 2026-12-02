"""Prüft und übernimmt den ChatGPT-Export nach data/.
Aufruf: python scripts/import_legacy.py <ordner_mit_export> [--write]
Ohne --write wird nur geprüft (Trockenlauf)."""
import json, re, sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LIGEN = {"hbl", "hbl2", "ehf", "qhl"}
REQ = {
    "spiele": ["spieltag", "date", "home", "away", "home_goals", "away_goals"],
    "spieler": ["name", "team"],
    "hpi": ["name", "team", "hpi"],
    "tracking": [],
}

def check(kind, rows, f):
    errs = []
    if not isinstance(rows, list):
        return [f"{f}: muss eine Liste sein"]
    for i, r in enumerate(rows):
        for k in REQ[kind]:
            if k not in r:
                errs.append(f"{f} Zeile {i}: Feld '{k}' fehlt")
        if kind == "spiele" and r.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r["date"])):
            errs.append(f"{f} Zeile {i}: Datum nicht ISO ({r['date']})")
        if len(errs) > 15:
            errs.append("… weitere Fehler ausgelassen"); break
    return errs

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src, write = Path(sys.argv[1]), "--write" in sys.argv
    problems, todo = [], []
    for f in sorted(src.rglob("*.json")):
        m = re.fullmatch(r"([a-z0-9]+)_(spiele|spieler|hpi|tracking)\.json", f.name)
        if not m or m.group(1) not in LIGEN:
            continue
        liga, kind = m.groups()
        rows = json.loads(f.read_text(encoding="utf-8"))
        errs = check(kind, rows, f.name)
        if kind == "spiele":
            for r in rows:                      # fehlende IDs ersetzen: stabile Ersatz-ID
                if not r.get("id"):
                    r["id"] = f"legacy:{liga}:{r['date']}:{r['home']}:{r['away']}"
                r.setdefault("status", "closed" if r.get("home_goals") is not None else "not_started")
        problems += errs
        todo.append((f, liga, kind, rows))
        print(f"{f.name}: {len(rows)} Zeilen, {len(errs)} Probleme")
    if not todo:
        sys.exit("Keine passenden Dateien gefunden (erwartet z. B. hbl_spiele.json).")
    for p in problems:
        print("  !", p)
    if problems:
        sys.exit("Bitte zuerst die Probleme beheben (oder ChatGPT neu auffordern).")
    if write:
        DATA.mkdir(exist_ok=True)
        for f, liga, kind, rows in todo:
            (DATA / f"{liga}_{kind}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        legacy = DATA / "legacy"; legacy.mkdir(exist_ok=True)
        for f in src.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".html", ".css", ".js"):
                shutil.copy(f, legacy / f.name)
        print("Übernommen nach data/ (Quellcode und Beschreibungen nach data/legacy/).")
        print("Danach: python scripts/update.py  -> berechnet Tabellen neu.")
    else:
        print("Trockenlauf OK. Mit --write übernehmen.")

if __name__ == "__main__":
    main()
