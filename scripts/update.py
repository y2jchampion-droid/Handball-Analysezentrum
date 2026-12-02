"""HBL-Update: Quelle -> normalisierte Spiele -> Tabelle/Kennzahlen -> JSON für die Webseite.
Läuft komplett ohne KI. Inkrementell: bereits bekannte Spiele bleiben erhalten,
nur neue/geänderte Spiele werden ergänzt."""
import csv, json, os, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
OUT = ROOT / "data"

# ---------- 1. Quelle laden ----------
def fetch_matches(league_key, src):
    """Normalformat: id, spieltag, date, home, away, home_goals, away_goals (None = nicht gespielt), status"""
    t = src["type"]
    if t == "sportradar_file":
        p = ROOT / src["path"]
        if not p.exists():
            print(f"[{league_key}] Eingabedatei fehlt: {p}"); return []
        return parse_sportradar(json.loads(p.read_text(encoding="utf-8")))
    if t == "sportradar_url":
        import requests
        key = os.environ.get("SPORTRADAR_KEY")
        if not key:
            raise RuntimeError("Umgebungsvariable SPORTRADAR_KEY fehlt")
        r = requests.get(src["url"], headers={"x-api-key": key}, timeout=30)
        r.raise_for_status()
        return parse_sportradar(r.json())
    if t == "sportradar_season":
        return parse_sportradar({"summaries": fetch_season_summaries(src)})
    if t == "local_csv":
        p = ROOT / src["path"]
        with p.open(encoding="utf-8") as f:
            return [normalize(r) for r in csv.DictReader(f)]
    raise ValueError(f"Unbekannter Quellentyp: {t}")

def fetch_season_summaries(src):
    """Sportradar Handball v2: GET /{access_level}/v2/{lang}/seasons/{season_id}/summaries.json
    Paginierung: limit max. 100, start = Offset. Key aus SPORTRADAR_KEY (Header x-api-key).
    Bei 401/403 wird einmal die andere Zugriffsstufe (trial/production) probiert."""
    import time, requests
    key = os.environ.get("SPORTRADAR_KEY")
    if not key:
        raise RuntimeError("Umgebungsvariable SPORTRADAR_KEY fehlt")
    levels = [src.get("access_level", "trial")]
    levels.append("production" if levels[0] == "trial" else "trial")
    lang = src.get("language", "en")
    for li, level in enumerate(levels):
        base = f"https://api.sportradar.com/handball/{level}/v2/{lang}/seasons/{src['season_id']}/summaries.json"
        out, start = [], 0
        while True:
            for attempt in range(3):
                r = requests.get(base, params={"start": start, "limit": 100},
                                 headers={"x-api-key": key}, timeout=60)
                if r.status_code != 429:
                    break
                time.sleep(2 + attempt * 3)
            if r.status_code in (401, 403) and li == 0 and start == 0:
                print(f"Zugriffsstufe '{level}' abgelehnt ({r.status_code}), versuche '{levels[1]}'")
                break
            r.raise_for_status()
            page = r.json().get("summaries", [])
            out += page
            if len(page) < 100:
                print(f"Sportradar ({level}): {len(out)} Spiele geladen")
                return out
            start += 100
            time.sleep(1.1)           # Trial-Limit: ca. 1 Anfrage pro Sekunde
    raise RuntimeError("Sportradar-Abruf fehlgeschlagen (Key, Zugriffsstufe oder Season-ID prüfen)")

def parse_sportradar(data):
    """Sportradar-Handball 'summaries' -> Normalformat.
    Tore aus sport_event_status.home_score/away_score, nur wenn status closed/ended.
    Unentschieden: gleiche Tore (Sportradar setzt zusätzlich match_tie=true)."""
    out = []
    for sm in data.get("summaries", []):
        ev, st = sm["sport_event"], sm.get("sport_event_status", {})
        comp = {c["qualifier"]: c for c in ev["competitors"]}
        done = st.get("status") in ("closed", "ended")
        out.append({
            "id": ev["id"],
            "spieltag": int(ev["sport_event_context"].get("round", {}).get("number", 0)),
            "date": ev["start_time"][:10],
            "home": comp["home"]["name"], "away": comp["away"]["name"],
            "home_goals": st.get("home_score") if done else None,
            "away_goals": st.get("away_score") if done else None,
            "status": st.get("status", ""),
        })
    # Manche Wettbewerbe liefern für alle Spiele round.number == 1 -> Spieltag aus der
    # Spielreihenfolge ableiten: pro Team chronologisch zählen, Spieltag = höherer Zähler.
    if len(out) > 1 and len({m["spieltag"] for m in out}) == 1:
        cnt = {}
        for m in sorted(out, key=lambda m: (m["date"], m["id"])):
            cnt[m["home"]] = cnt.get(m["home"], 0) + 1
            cnt[m["away"]] = cnt.get(m["away"], 0) + 1
            m["spieltag"] = max(cnt[m["home"]], cnt[m["away"]])
    return out

def normalize(r):
    def num(x):
        return int(x) if str(x).strip().isdigit() else None
    return {
        "id": str(r["id"]), "spieltag": int(r["spieltag"]), "date": r.get("date", ""),
        "home": r["home"].strip(), "away": r["away"].strip(),
        "home_goals": num(r.get("home_goals", "")), "away_goals": num(r.get("away_goals", "")),
        "status": r.get("status", ""),
    }

# ---------- 2. Inkrementell zusammenführen ----------
def merge(old, new):
    by_id = {m["id"]: m for m in old}
    changed = 0
    for m in new:
        if by_id.get(m["id"]) != m:
            # Alt-Import (z. B. aus ChatGPT-Export) mit anderer ID, aber gleichem Spiel -> ersetzen
            for oid, o in list(by_id.items()):
                if oid != m["id"] and (o["home"], o["away"], o["date"]) == (m["home"], m["away"], m["date"]):
                    del by_id[oid]
            by_id[m["id"]] = m; changed += 1
    return sorted(by_id.values(), key=lambda m: (m["spieltag"], m["date"], m["id"])), changed

# ---------- 3. Kennzahlen (deterministisch, ohne KI) ----------
def table(matches):
    pw, pd = CFG["points_win"], CFG["points_draw"]
    t = {}
    def row(team):
        return t.setdefault(team, dict(team=team, sp=0, s=0, u=0, n=0, tore=0, gegentore=0, punkte=0))
    for m in matches:
        if m["home_goals"] is None or m["away_goals"] is None:
            continue
        for team, gf, ga in ((m["home"], m["home_goals"], m["away_goals"]),
                             (m["away"], m["away_goals"], m["home_goals"])):
            r = row(team)
            r["sp"] += 1; r["tore"] += gf; r["gegentore"] += ga
            if gf > ga: r["s"] += 1; r["punkte"] += pw
            elif gf == ga: r["u"] += 1; r["punkte"] += pd
            else: r["n"] += 1
    rows = list(t.values())
    for r in rows:
        r["diff"] = r["tore"] - r["gegentore"]
    rows.sort(key=lambda r: (-r["punkte"], -r["diff"], -r["tore"]))
    for i, r in enumerate(rows, 1):
        r["platz"] = i
    return rows

def hpi(player_stats):
    """Platzhalter: HPI-Formel hier eintragen, sobald sie vorliegt."""
    raise NotImplementedError

# ---------- 4. Kompakter Fakten-Block für optionale KI-Kommentare ----------
def spieltag_facts(matches, tab):
    played = [m for m in matches if m["home_goals"] is not None]
    if not played:
        return {}
    last = max(m["spieltag"] for m in played)
    return {
        "spieltag": last,
        "ergebnisse": [f'{m["home"]} {m["home_goals"]}:{m["away_goals"]} {m["away"]}'
                       for m in played if m["spieltag"] == last],
        "top3": [r["team"] for r in tab[:3]],
        "letzte3": [r["team"] for r in tab[-3:]],
    }

POSITIONEN = {"Right Back": "Rückraum Rechts", "Left Back": "Rückraum Links", "Center Back": "Rückraum Mitte",
              "Centre Back": "Rückraum Mitte", "Playmaker": "Rückraum Mitte", "Left Wing": "Linksaußen",
              "Right Wing": "Rechtsaußen", "Pivot": "Kreisläufer", "Goalkeeper": "Torwart"}

def norm_name(txt):
    """Vergleichsschlüssel für Spielernamen: ohne Akzente/Satzzeichen, kleingeschrieben, Wörter sortiert."""
    import unicodedata, re
    t = unicodedata.normalize("NFKD", txt or "").encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.findall(r"[a-z0-9]+", t)))

# ---------- Sportradar: Spielerstatistiken je Verein ----------
STAT_MAP = {"games_played": "spiele", "goals_scored": "tore", "field_goals": "feldtore", "seven_m_goals": "siebenmeter_tore",
            "assists": "assists", "steals": "ballgewinne", "blocks": "blocks", "saves": "paraden",
            "goals_conceded": "gegentore", "suspensions": "zeitstrafen", "yellow_cards": "gelb",
            "red_cards": "rot", "technical_fouls": "technische_fehler"}

def fetch_player_stats(src):
    """Season Competitors + Seasonal Competitor Statistics (je Verein eine Anfrage, ca. 19 Anfragen).
    Liefert (spielerliste, {numerische Sportradar-Vereins-ID: Vereinsname})."""
    import time, requests
    key = os.environ.get("SPORTRADAR_KEY")
    if not key:
        raise RuntimeError("Umgebungsvariable SPORTRADAR_KEY fehlt")
    levels = [src.get("access_level", "trial")]
    levels.append("production" if levels[0] == "trial" else "trial")
    state = {"level": None}
    def get(path):
        for level in ([state["level"]] if state["level"] else levels):
            for attempt in range(3):
                time.sleep(1.1)
                r = requests.get(f"https://api.sportradar.com/handball/{level}/v2/en/{path}",
                                 headers={"x-api-key": key}, timeout=60)
                if r.status_code != 429:
                    break
                time.sleep(3 + attempt * 3)
            if r.status_code in (401, 403) and not state["level"]:
                continue
            r.raise_for_status()
            state["level"] = level
            return r.json()
        raise RuntimeError("Sportradar-Zugriff abgelehnt (Key/Zugriffsstufe prüfen)")
    sid = src["season_id"]
    comps = get(f"seasons/{sid}/competitors.json")["season_competitors"]
    rows, teams = [], {}
    for c in comps:
        data = get(f"seasons/{sid}/competitors/{c['id']}/statistics.json")
        team = data["competitor"]["name"]
        teams[c["id"].split(":")[-1]] = team
        for pl in data["statistics"].get("players", []):
            st = pl.get("statistics", {})
            last, _, first = (pl["name"] or "").partition(", ")
            row = {"id": pl["id"], "name": f"{first} {last}".strip() if first else last, "team": team}
            for k, v in STAT_MAP.items():
                row[v] = st.get(k, 0)
            rows.append(row)
    print(f"Spielerstatistik: {len(rows)} Spieler von {len(comps)} Vereinen")
    return rows, teams

# ---------- HBL-HPI: Saisonwerte, Bilder, frühere Saisons ----------
def _hpi_get(url):
    import requests
    hdr = {"User-Agent": "hbl-analysezentrum/1.0 (taeglicher Abruf, kontakt: github.com/y2jchampion-droid)"}
    r = requests.get(url, headers=hdr, timeout=60)
    r.raise_for_status()
    return r.json()

def _hpi_rows(data, team_names=None):
    team_names = team_names or {}
    rows = []
    for pl in data:
        ix = pl.get("index") or {}
        if ix.get("avg") is None:
            continue
        ex7 = pl.get("index_ex7m") or {}
        tm = pl.get("team") or {}
        rows.append({
            "name": f'{pl["firstname"]} {pl["lastname"]}'.strip(),
            "team": team_names.get(str(tm.get("sportradar_id")), tm.get("name", "")),
            "position": POSITIONEN.get(pl.get("position"), pl.get("position") or ""),
            "spieltage": ix.get("matchdays"),
            "hpi": round(ix["avg"], 1),
            "hpi_max": round(ix["max"], 1) if ix.get("max") is not None else None,
            "hpi_ohne_7m": round(ex7["avg"], 1) if ex7.get("avg") is not None else None,
            "letzter": round(ix["last"], 1) if ix.get("last") is not None else None,
            "trend": ix.get("trend"),
            "qualifiziert": (ix.get("matchdays") or 0) >= (ix.get("matchdays_needed") or 0),
            "bild": pl.get("image") or "",
            "logo": tm.get("logo") or "",
        })
    rows.sort(key=lambda x: -x["hpi"])
    return rows

def fetch_hpi(cfg, team_names=None):
    """Aktuelle HPI-Saisonwerte (angezeigter HPI = Durchschnitt aller Spieltage, gerundet).
    Liefert (zeilen, saisonliste[{year,id}])."""
    base = cfg.get("base_url", "https://hpi.handball-bundesliga.de/api")
    t = _hpi_get(f"{base}/tournament/{cfg.get('tournament_id', 1)}")
    seasons = [{"year": x["year"], "id": x["id"]} for x in t["data"]["seasons"]]
    cur = [x for x in seasons if x["year"] == cfg["season_year"]]
    if not cur:
        raise RuntimeError(f"HPI-Saison {cfg['season_year']} nicht gefunden")
    rows = _hpi_rows(_hpi_get(f"{base}/index/season/{cur[-1]['id']}")["data"], team_names)
    print(f"HPI: {len(rows)} Spieler (Saison-ID {cur[-1]['id']})")
    return rows, seasons

def fetch_hpi_history(key, cfg, seasons):
    """Frühere Saisons einmalig laden (Dateien bleiben danach unverändert). Gibt die Saisonliste zurück."""
    import time
    base = cfg.get("base_url", "https://hpi.handball-bundesliga.de/api")
    out = []
    for s in sorted(seasons, key=lambda x: x["year"], reverse=True):
        if s["year"] == cfg["season_year"]:
            out.append({"year": s["year"], "datei": f"{key}_hpi.json"}); continue
        fn = f"{key}_hpi_{s['year'].replace('/', '-')}.json"
        if not (OUT / fn).exists():
            time.sleep(1)
            rows = _hpi_rows(_hpi_get(f"{base}/index/season/{s['id']}")["data"])
            dump(OUT / fn, rows)
            print(f"HPI-Historie {s['year']}: {len(rows)} Spieler")
        out.append({"year": s["year"], "datei": fn})
    return out

def enrich_players(spieler, hpi):
    """Position und Bild aus den HPI-Daten zu den Sportradar-Spielern ergänzen (Abgleich über den Namen)."""
    idx = {}
    for h in hpi:
        idx.setdefault(norm_name(h["name"]), []).append(h)
    hit = 0
    for p in spieler:
        c = idx.get(norm_name(p["name"]), [])
        if len(c) > 1:
            c = [h for h in c if norm_name(h["team"]) == norm_name(p["team"])] or c[:1]
        if c:
            p["position"], p["bild"] = c[0]["position"], c[0]["bild"]
            p["hpi"] = c[0]["hpi"]
            hit += 1
        else:
            p["position"] = "Torwart" if p["paraden"] > 0 else ""
    print(f"Abgleich Spieler/HPI: {hit} von {len(spieler)}")

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

def main():
    only = sys.argv[1:] or list(CFG["leagues"])
    mp = OUT / "meta.json"
    meta = json.loads(mp.read_text(encoding="utf-8")).get("ligen", {}) if mp.exists() else {}
    for key in only:
        lg = CFG["leagues"][key]
        mf = OUT / f"{key}_spiele.json"
        old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else []
        matches, changed = merge(old, fetch_matches(key, lg["source"]))
        tab = table(matches)
        dump(mf, matches)
        dump(OUT / f"{key}_tabelle.json", tab)
        dump(OUT / f"{key}_fakten.json", spieltag_facts(matches, tab))
        spieler, team_names = None, {}
        if lg.get("spieler") and lg["source"]["type"] in ("sportradar_season",):
            try:
                spieler, team_names = fetch_player_stats(lg["source"])
            except Exception as e:
                print(f"[{key}] WARNUNG: Spielerstatistik fehlgeschlagen, alter Stand bleibt: {e}")
        hpi = None
        if lg.get("hpi"):
            try:
                hpi, seasons = fetch_hpi(lg["hpi"], team_names)
                dump(OUT / f"{key}_hpi.json", hpi)
                dump(OUT / f"{key}_hpi_saisons.json", fetch_hpi_history(key, lg["hpi"], seasons))
                teams = {}
                for h in hpi:
                    teams.setdefault(h["team"], h["logo"])
                dump(OUT / f"{key}_teams.json", [{"name": n, "logo": l} for n, l in sorted(teams.items())])
            except Exception as e:
                print(f"[{key}] WARNUNG: HPI-Abruf fehlgeschlagen, alter Stand bleibt: {e}")
                hp = OUT / f"{key}_hpi.json"
                hpi = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else None
        if spieler:
            if hpi:
                enrich_players(spieler, hpi)
            dump(OUT / f"{key}_spieler.json", spieler)
        meta[key] = {"name": lg["name"], "spiele": len(matches), "geaendert": changed}
        print(f"[{key}] {len(matches)} Spiele, {changed} neu/geändert")
    dump(OUT / "meta.json", {"season": CFG["season"], "stand": date.today().isoformat(), "ligen": meta})

if __name__ == "__main__":
    main()
