# HBL Analysezentrum – Automatisierung

Ablauf: Sportradar -> `scripts/update.py` -> `data/*.json` -> `site/index.html` liest nur diese Dateien -> GitHub Pages veröffentlicht. ChatGPT ist nicht mehr beteiligt.

## Einmalige Übergabe von ChatGPT
1. `docs/PROMPT_CHATGPT_UEBERGABE.md` in ChatGPT einfügen, ZIP mit dem Bestand herunterladen und entpacken.
2. Prüfen: `python scripts/import_legacy.py <ordner>`; übernehmen: `... --write`.
3. HPI-Formel (`HPI_Formel.md`) an Claude geben -> wird in `hpi()` umgesetzt.

## Einrichtung
1. Repo auf GitHub anlegen, Projektinhalt hochladen.
2. Settings > Secrets > Actions: `SPORTRADAR_KEY` anlegen.
3. Settings > Pages > Source: "GitHub Actions".
4. In `config.json` pro Liga `source` auf `sportradar_url` mit Endpunkt stellen (siehe unten).
5. Actions > "HBL Update und Veröffentlichung" > Run workflow.

## Quellen (`config.json`, `source.type`)
- `sportradar_season` (aktiv): `{ "type": "sportradar_season", "season_id": "sr:season:143352", "access_level": "trial" }`. Ruft `/handball/{trial|production}/v2/en/seasons/{season_id}/summaries.json` seitenweise ab (limit 100), Key aus `SPORTRADAR_KEY` (Header x-api-key). Bei 401/403 wird die andere Zugriffsstufe einmal probiert.
- `sportradar_url`: `{ "type": "sportradar_url", "url": "<Endpunkt>" }`, Key nur aus Umgebungsvariable `SPORTRADAR_KEY`.
- `sportradar_file`: gespeicherte Antwort (zum Testen, Beispiele in `data/input/`).
- `local_csv`: einfache CSV.

## Lokal testen
    python scripts/update.py hbl
    mkdir -p _site/data && cp site/index.html _site/ && cp data/*.json _site/data/
    cd _site && python -m http.server 8000      # http://localhost:8000/?league=hbl

## Sportradar-Format (an echten Daten geprüft, Bundesliga und Schweizer Liga)
Beendet: `status: closed`, `home_score`, `away_score` (Unentschieden: `match_tie: true`). Offen: `not_started`. Liefert eine Liga überall `round.number = 1`, leitet der Parser den Spieltag aus der Spielreihenfolge ab.

## Dateien
- `docs/DATENVERTRAG.md`: Format aller Datendateien.
- `scripts/update.py`: Abruf, Zusammenführen, Tabelle.
- `scripts/import_legacy.py`: Prüfung und Übernahme des ChatGPT-Exports.
- `site/index.html`: Seite (Überblick, Ergebnisse, Tabelle, Teams, Spieler mit Profil und Radar-Diagramm, HPI mit Saisonauswahl, Dark Mode, Ligenwahl).

## Offen
- Weitere Ligen (jeweils Season-ID), Wurfkarten/Vorlagen-Maps (Quelle klären).

## HPI und Spielerdaten
- HPI wird nicht berechnet, sondern täglich von `hpi.handball-bundesliga.de` (öffentliche JSON-Schnittstelle der HPI-Seite) abgerufen, inklusive Spielerbildern und früherer Saisons.
- Spielerstatistiken kommen von Sportradar (je Verein eine Anfrage). Den Radar rechnet die Seite aus Prozenträngen im Vergleich zur Position.
- Ausfälle einer Quelle lassen den letzten guten Stand stehen; der Lauf läuft weiter.

## Oberfläche (Stand 2.12.2026)
`site/` enthält die ursprüngliche HBL-Analysezentrum-Oberfläche (16 Bereiche, Radar, Prognosen, Spielberichte), für statisches Hosting angepasst:
- Alle Pfade sind relativ; `/api/data?file=X` wird in `site/league.mjs` auf `data/X` umgeleitet, andere `/api/`-Aufrufe liefern eine Fehlermeldung.
- Spielerbilder und Wappen liegen lokal unter `site/assets/`.
- Der Button „Daten aktualisieren“ lädt nur die Seite neu; die Daten werden vom täglichen Lauf erneuert.
- Die Daten in `site/data/` sind der gespiegelte Stand vom 30.11.2026 (22:31). Die tägliche Erneuerung dieser Dateien (main.json, predictions.json, round-N.json, timeline-stats.json, situations.json, assist-network.json, half-scores.json, player-bios.json, match-reports/, history/) muss noch nachgebaut werden. Quellen laut Original: opel-hbl.de/api/synergy, hpi.handball-bundesliga.de, Sportradar embed-api (fixture_detail, Wurfzonen).
- Nur die 1. Bundesliga ist aktiv; 2. Bundesliga, EHF und Quickline sind ausgeblendet.
- `docs/original/` enthält Screenshots der Original-Seite als Referenz, `scripts/mirror_original.py` die einmalige Spiegelung.
