# 7Scouting

Statische Analyse-Seite zur Handball-Bundesliga, veröffentlicht über GitHub Pages:
https://y2jchampion-droid.github.io/Handball-Analysezentrum/

Die Daten werden einmal täglich automatisch neu erzeugt (23:47 Uhr MEZ, abends nach den Spielen; GitHub startet oft bis zu 1,5 Stunden später). ChatGPT ist nicht mehr beteiligt.

## Ablauf

```
HBL Synergy-API ─┐
HPI-API ─────────┼─> scripts/build_site_data.py ─> site/data/*.json ─> GitHub Pages
Sportradar v2 ───┘        (derive.py, predict_live.py)
```

Workflow: `.github/workflows/update.yml` („HBL Update und Veröffentlichung“). Bei Änderungen an `site/`, `scripts/` oder
`config.json` wird nur die Seite neu veröffentlicht. Zeitgesteuert oder per „Run workflow“ werden zusätzlich die Daten neu abgerufen.

## Quellen

| Quelle | Inhalt |
|---|---|
| `opel-hbl.de/api/synergy/*` | Spielplan, Kader, Personen (inkl. Größe/Gewicht), Spieler- und Teamstatistik je Saison und Spieltag |
| `hpi.handball-bundesliga.de/api/*` | HPI-Saisonwerte, HPI je Spieltag, Crunchtime, HPI-Mannschaft des Spieltags |
| Sportradar Handball v2 (`SPORTRADAR_KEY`) | Spielberichte mit Timeline (Tore, Vorlagen, Wurfzonen, Paraden, Fehler, Auszeiten) |

Der Sportradar-Schlüssel liegt nur als GitHub-Secret `SPORTRADAR_KEY` vor. Aktuell wird die Trial-Stufe genutzt
(`config.json` → `leagues.hbl.sportradar.access_level`). Für eine kommerzielle Nutzung ist eine Produktionslizenz nötig.

## Erzeugte Dateien (`site/data/`)

| Datei | Herkunft |
|---|---|
| `main.json` | HBL + HPI: Teams, Spieler, Kader, Spiele, Saisonstatistik, HPI, Crunchtime, HPI-Verläufe |
| `round-N.json` | HBL + HPI je Spieltag; abgeschlossene, ältere Spieltage werden wiederverwendet |
| `match-reports/*.json`, `index.json` | Sportradar-Timeline je beendetem Spiel |
| `assist-network.json` | Vorlagennetz (aus Spielberichten) |
| `situations.json` | Wurfszenen und Ereignisfolgen (aus Spielberichten) |
| `xg.json` | Expected Goals für Teams, Feldspieler und Torhüter; Quoten je Abschlussart aus der laufenden und den drei vorherigen Spielzeiten (`scripts/xg.py`) |
| `timeline-stats.json` | Team- und Spielerkennzahlen aus der Timeline plus offizielle HBL-Quoten |
| `half-scores.json` | Halbzeitstände |
| `player-bios.json` | Größe und Gewicht |
| `predictions.json` | Prognosen: Modell bei jedem Lauf neu trainiert |
| `history/*.json` | Frühere Saisons (statisch) |

### Berechnung

* Vorlagennetz, Wurfszenen, Ereignisfolgen, Halbzeitstände: aus den Spielberichten, identisch mit dem bisherigen Stand.
* Timeline-Kennzahlen: Originalcode (`scripts/timeline_stats.py`, aus der ChatGPT-Übergabe).
* Prognosen: Das Modell wird bei jedem Datenabruf mit dem Originalcode neu trainiert (`scripts/train_model.py`,
  Ridge-Regression, numpy 2.3.5, deterministisch). Schlägt das Training fehl, schreibt `scripts/predict_live.py`
  die Prognosen mit den letzten Parametern fort.
* Team Score v2 (`scripts/team_score.py`, in `timeline-stats.json` → `teamScores`): Tore je Angriff und Gegentore je
  Gegenangriff (gegnerbereinigt, Faktor = Zuverlässigkeit der Gegnermittel), Paraden-, Ballverlust-, Ballgewinnquote, HPI;
  robuste z-Werte über alle Team-Spiele, Skala 50–100 wie beim HPI. Saisonwert = Mittel der Spielwerte.
* Ausfälle (`scripts/absences.py`): `config/ausfaelle.json` (täglich per geplanter Claude-Aufgabe aus Medienberichten
  gepflegt, manuelle Einträge mit `"origin": "manuell"` bleiben) plus Schlüsselspieler, die in den letzten Spielberichten
  fehlten. Effekt über die HPI-Sensitivität des Modells (Top-3-Feld-HPI bzw. Torhüter-HPI), geschrumpft und mit dem
  Einsatzanteil gewichtet; fraglich = halbes Gewicht. Ergebnis in `predictions.json` (fixtures[].absences) und `ausfaelle.json`.
* Torsummen-Abgleich (`scripts/total_calibration.py`): Die erwartete Torsumme wird zur Hälfte durch die bisherigen
  Torsummen beider Teams ersetzt (Tordifferenz bleibt gleich). Rücktest über 88 Spiele: Fehler der Torsumme 5,35 → 5,26 Tore;
  sehr niedrige Modellprognosen (< 57) lagen vorher im Schnitt 6 Tore zu tief. Einzelne Torsummen zählen höchstens
  ±10 Tore um den Ligaschnitt. Geprüft (Dez. 2026, intern `TOTALS_TEST`): Median, gestutzte Schnitte, andere Gewichte und
  eine Mischung mit der Pinnacle-Linie – keine Variante war messbar besser (bestes Modellgewicht neben dem Markt 0,9).
* Ergebnismodell über alle Saisons (`scripts/results_model.py`, `scripts/margin_model.py`): Die erwartete Tordifferenz
  kommt aus einer zeitlich gewichteten Ridge-Regression über alle Spiele seit 2018/19 (Halbwertszeit 180 Tage, λ = 2,
  abgestimmt an 2025/26, Heimvorteil je Team mit λ = 8). Rücktest gegen Pinnacle-Schlussquoten: Tordifferenz-MAE 3,14 (alt 3,54, Pinnacle 3,08),
  Brier Sieg 0,153 (alt 0,185, Pinnacle 0,158), Handicap 0,248 (alt 0,279, Pinnacle 0,251). Geprüft, nicht übernommen:
  Streuung je Favoritenvorsprung, Ruhetage inkl. Europapokal (site/data/ec-games.json), Mischung mit dem alten Modell. Torsumme bleibt beim alten Modell.
* Interner Marktvergleich: `scripts/odds_pinnacle.py` (PinnOdds, laufend), `scripts/odds_history.py` (OddsPapi, Schlussquoten),
  `scripts/model_vs_market.py` (Rücktest und Diagnose). Quoten liegen nur im privaten Repo `7scouting-intern`.
* Wett-Tagebuch (intern): `wetten/wetten.csv` im privaten Repo; `scripts/wetten.py` rechnet bei jedem Daten- und Quotenlauf
  Ausgang, Gewinn und Closing Line Value gegen die Pinnacle-Schlussquote aus (`wetten/auswertung.csv`, `wetten/zusammenfassung.json`).
* Formkurve: zusätzlich zu den Ergebnissen der letzten 3 Spiele wurden gegnerbereinigte Formmerkmale (Tordifferenz,
  Effizienz, Team Score, gewichtet) im Rücktest über 88 Spiele geprüft. Keines verbesserte die Prognosen; sie bleiben draußen.
* Saisonarchiv: Sobald alle Spiele bestätigt sind, legt `scripts/archive_season.py` `history/<Saison>.json` an.
  Danach muss die Saisonliste in `site/season-history.mjs` ergänzt werden.

Die vollständige Übergabe von ChatGPT (Code, Definitionen, Saison-IDs, weitere Ligen) liegt in `docs/chatgpt/`.

## Spielanalyse als Grafikserie

    python3 scripts/spielanalyse.py [--team Hannover] [--spiel sr:sport_event:…] [--out analyse]

Erzeugt 1080×1350-Grafiken (Überblick, Phasenprofil mit Auszeiten, Spielverlauf und Serien, Auszeiten-Wirkung,
Über-/Unterzahl, Wurfbild und Torhüter, Spielerwerte, Spieltags-Radare der drei HPI-stärksten Spieler) und `post.txt`.
Datenlücken (Tore ohne Ereignis) werden gegen den Endstand geprüft und ausgewiesen.

## Lokal testen

    cd site && python3 -m http.server 8000      # http://localhost:8000/

Daten neu erzeugen (braucht Internetzugang zu den Quellen):

    SPORTRADAR_KEY=... python3 scripts/build_site_data.py

## Rechtliches

`site/impressum.html` und `site/datenschutz.html` enthalten Platzhalter, die vor einer Bewerbung der Seite ausgefüllt werden müssen.
Die Nutzung von HBL-, HPI- und Sportradar-Daten sowie von Logos und Spielerfotos ist für eine öffentliche oder kommerzielle Seite
lizenzrechtlich zu klären.
