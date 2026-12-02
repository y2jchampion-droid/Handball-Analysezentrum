# Datenvertrag (alles in `data/`, UTF-8-JSON)

Die Seite liest ausschließlich diese Dateien. `<liga>` ist ein Kürzel (derzeit `hbl`). Alle Dateien erzeugt `scripts/update.py`.

| Datei | Inhalt | Quelle |
|---|---|---|
| `meta.json` | `{season, stand, ligen:{<liga>:{name,spiele,geaendert}}}` | update.py |
| `<liga>_spiele.json` | `id, spieltag, date, home, away, home_goals, away_goals (null = offen), status` | Sportradar Season Summaries |
| `<liga>_tabelle.json` | `platz, team, sp, s, u, n, tore, gegentore, diff, punkte` | berechnet aus den Spielen |
| `<liga>_fakten.json` | Kurzblock zum letzten Spieltag | berechnet |
| `<liga>_spieler.json` | `id, name, team, spiele, tore, feldtore, siebenmeter_tore, assists, ballgewinne, blocks, paraden, gegentore, zeitstrafen, gelb, rot, technische_fehler` plus `position, bild, hpi` (aus HPI ergänzt) | Sportradar Seasonal Competitor Statistics |
| `<liga>_hpi.json` | aktuelle Saison: `name, team, position, spieltage, hpi, hpi_max, hpi_ohne_7m, letzter, trend, qualifiziert, bild, logo` | hpi.handball-bundesliga.de (`/api/index/season/<id>`) |
| `<liga>_hpi_<jj>-<jj>.json` | frühere Saisons, gleiches Format, werden einmalig geladen und danach nicht mehr verändert | HPI-Schnittstelle |
| `<liga>_hpi_saisons.json` | `[{year, datei}]`, neueste zuerst | update.py |
| `<liga>_teams.json` | `[{name, logo}]` | HPI-Schnittstelle |

Hinweise: Teamnamen der Spiele- und Spielerdaten stammen von Sportradar (z. B. "Fuchse Berlin"). HPI-Teams werden über die Sportradar-ID darauf abgebildet. Der Abgleich Spieler/HPI läuft über den normalisierten Namen. Sportradar liefert keine Wurfversuche oder Siebenmeter-Versuche, daher gibt es keine Wurfquote.
