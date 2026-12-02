Ich ziehe die Pflege des "HBL Analysezentrum" (https://hbl-analysezentrum-96.y2j-champion.chatgpt.site/?league=hbl) komplett zu einem anderen Entwickler um. Deine einzige Aufgabe: Übergib mir den bisherigen Bestand vollständig und unverändert. Baue nichts um, erfinde nichts, runde nichts.

LIEFERE ALS DOWNLOAD (eine ZIP mit diesen Dateien):

1. Quellcode der Seite: index.html und alle zugehörigen CSS-/JS-Dateien, unverändert.
2. Alle bisher gespeicherten Daten als JSON, getrennt nach Liga (hbl = 1. Bundesliga, hbl2 = 2. Bundesliga, ehf = EHF European League, qhl = Quickline Handball League). Nur Ligen, für die Daten existieren:
   - <liga>_spiele.json: Liste mit id (Sportradar-ID "sr:sport_event:..." falls vorhanden, sonst leer), spieltag, date (YYYY-MM-DD), home, away, home_goals, away_goals (null wenn nicht gespielt), status
   - <liga>_spieler.json: Liste mit name, team, position, spiele, tore, wuerfe, siebenmeter_tore, siebenmeter_versuche, assists, zeitstrafen, rote_karten (nur vorhandene Felder)
   - <liga>_hpi.json: Liste mit name, team, hpi und alle Teilwerte als eigene Zahlenfelder
   - <liga>_tracking.json: Liste flacher Objekte, genau so wie sie auf der Seite im Bereich "Tracking" stehen
   Teamnamen überall exakt gleich schreiben.
3. HPI_Formel.md: die vollständige Berechnung des HPI (Formel, Gewichte, Schwellen, Mindestspielzahl, Sonderfälle), so genau, dass man sie in Python nachbauen kann.
4. Tracking_Beschreibung.md: Was bedeutet der Bereich "Tracking", welche Spalten gibt es, wie werden sie befüllt?
5. Seitenbeschreibung.md: Alle Bereiche und Funktionen der Seite (Menüpunkte, Filter, Diagramme, Sortierungen, Dark Mode, Download-Button) als Liste.
6. Datenquellen.md: Von welcher HBL-Seite und welchen Sportradar-Endpunkten (nur URLs/Pfade, KEIN API-Key) kamen die Daten, und wie oft wurde abgerufen?

REGELN: Keine Zusammenfassungen statt Daten. Wenn etwas nicht existiert, schreibe "nicht vorhanden". Wenn Daten zu groß sind, liefere mehrere ZIPs. Gib am Ende eine Liste aller gelieferten Dateien mit Zeilenanzahl.
