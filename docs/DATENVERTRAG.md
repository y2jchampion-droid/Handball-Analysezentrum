# Datenvertrag (alles in `data/`, UTF-8-JSON)

Die Seite liest ausschließlich diese Dateien. `<liga>` ist ein Kürzel: `hbl`, `hbl2`, `ehf`, `qhl`.

| Datei | Inhalt | Erzeugt von |
|---|---|---|
| `meta.json` | `{season, stand, ligen:{<liga>:{name,spiele,geaendert}}}` | update.py |
| `<liga>_spiele.json` | Liste: `id, spieltag, date (YYYY-MM-DD), home, away, home_goals, away_goals (null = offen), status` | update.py (Sportradar) |
| `<liga>_tabelle.json` | Liste: `platz, team, sp, s, u, n, tore, gegentore, diff, punkte` | update.py |
| `<liga>_fakten.json` | Kurzblock zum letzten Spieltag | update.py |
| `<liga>_spieler.json` | Liste: `name, team, position, spiele, tore, wuerfe, siebenmeter_tore, siebenmeter_versuche, assists, zeitstrafen, rote_karten` (fehlende Felder weglassen) | Import / Sportradar |
| `<liga>_hpi.json` | Liste: `name, team, hpi` plus beliebige Teilwerte als weitere Zahlenfelder | Import / hpi() |
| `<liga>_tracking.json` | Liste von Objekten, flache Felder (Text/Zahl); jede Zeile wird als Tabellenzeile gezeigt | Import |

Regeln: keine Umlaut-Escapes nötig, Zahlen als Zahlen, Datum ISO, Teamnamen überall identisch geschrieben.
