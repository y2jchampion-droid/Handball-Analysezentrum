# HBL Analysezentrum

Statische Analyse-Seite zur Handball-Bundesliga, veröffentlicht über GitHub Pages:
https://y2jchampion-droid.github.io/Handball-Analysezentrum/

Die Daten werden zweimal täglich automatisch neu erzeugt (05:17 und 23:47 Uhr MEZ). ChatGPT ist nicht mehr beteiligt.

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
| `timeline-stats.json` | Team- und Spielerkennzahlen aus der Timeline plus offizielle HBL-Quoten |
| `half-scores.json` | Halbzeitstände |
| `player-bios.json` | Größe und Gewicht |
| `predictions.json` | Prognosen: feste Modellparameter vom Training, täglich neu berechnete Merkmale und Wahrscheinlichkeiten |
| `history/*.json` | Frühere Saisons (statisch) |

### Genauigkeit der Nachbildung (geprüft gegen den letzten ChatGPT-Stand)

* Vorlagennetz, Wurfszenen, Ereignisfolgen, Halbzeitstände: identisch.
* Timeline-Kennzahlen: identisch bis auf „direkte Tore nach Ballgewinn“ (eigene Definition: Tor innerhalb von 10 s nach
  eigenem Steal oder technischem Ballfehler des Gegners) und eine Sekunde Unterschied bei der mittleren Angriffsdauer.
* Prognosen: Teamstärke, Heimvorteil/Erholung, Ergebnishistorie, Abwehr und Tracking identisch; Abschluss- und Torhüterwerte
  ≈0,04 Tore, HPI-Merkmale ≈0,2 Tore Abweichung je Spiel. Ein Neutraining des Modells ist noch nicht eingebaut.

## Lokal testen

    cd site && python3 -m http.server 8000      # http://localhost:8000/

Daten neu erzeugen (braucht Internetzugang zu den Quellen):

    SPORTRADAR_KEY=... python3 scripts/build_site_data.py

## Rechtliches

`site/impressum.html` und `site/datenschutz.html` enthalten Platzhalter, die vor einer Bewerbung der Seite ausgefüllt werden müssen.
Die Nutzung von HBL-, HPI- und Sportradar-Daten sowie von Logos und Spielerfotos ist für eine öffentliche oder kommerzielle Seite
lizenzrechtlich zu klären.
