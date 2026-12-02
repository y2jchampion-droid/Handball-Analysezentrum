# Saisonarchiv und Abschluss 2026/27

Datenstand: veröffentlichter Projektstand f4d3bab vom 02.12.2026 (1. HBL, 124 Timelines). Die ursprüngliche einmalige Exportdatei der acht historischen Saisons ist im Repository nicht überliefert. Die folgende Zuordnung stammt aus den beiden Anbieterregistern. Die Zahlen in den letzten Spalten stammen direkt aus den ausgelieferten Archivdateien.

| Saison | Synergy seasonId | HPI season | Spiele | HPI-Zeilen | Crunch-Zeilen |
|---|---|---:|---:|---:|---:|
| 2018/19 | c5b05bfc-3956-11ef-b762-b908c60af10a | kein Eintrag | 306 | 0 | 0 |
| 2019/20 | c62c2376-3956-11ef-ab47-31ee98cd6ec9 | kein Eintrag | 240 | 0 | 0 |
| 2020/21 | c6af4477-3956-11ef-8a59-d7d20f00d915 | 86 | 380 | 416 | 0 |
| 2021/22 | c7a62b94-3956-11ef-b16c-c5be6d4b9d5e | 103 | 306 | 386 | laufend |
| 2022/23 | c8ae2056-3956-11ef-98d2-2b14b522d449 | 232 | 306 | 382 | laufend |
| 2023/24 | c916976b-3956-11ef-abdc-2b14b522d449 | 237 | 306 | 375 | 314 |
| 2024/25 | cabcf509-4373-11ef-a370-9d3c1e90234a | 245 | 306 | 377 | 359 |
| 2025/26 | b23932f0-5ca5-11f0-a95f-55240abd96d4 | 247 | 306 | 390 | 361 |
| 2026/27 | c4a3125f-79f2-11f1-9a19-5f7c8c2ed877 | 260 | laufend | laufend | laufend |

## Abrufe für jede Tabellenzeile

Die GET-Antworten sind JSON. S und H durch die IDs derselben Zeile ersetzen. Die Pfade beschreiben den belegten HBL-Importer. Ein einzelnes Abrufprotokoll für jede alte Datei ist nicht enthalten.

- Synergy-Register: https://www.opel-hbl.de/api/synergy/seasons?competitionId=4c445e5c-3956-11ef-9d0e-b74f5c057367
- HPI-Register: https://hpi.handball-bundesliga.de/api/tournament/1 → data.seasons (year).
- Basis https://www.opel-hbl.de/api/synergy/ mit season/fixtures?seasonId=S, season/teams-in-season?seasonId=S, season/roster?seasonId=S&offset=0 und team/season-roster?seasonId=S&teamId=T je Team.
- Saisonstatistik: season-statistic/player-overview?seasonId=S&statisticType=fieldplayer bzw. goalkeeper, season-statistic/team-overview?seasonId=S. Für Saisonsummen roundCode weglassen.
- https://hpi.handball-bundesliga.de/api/index/season/H und https://hpi.handball-bundesliga.de/api/crunchtime/season/H liefern data. Leere historische Abschnitte als [] erhalten.

## GitHub-Job zum Saisonabschluss

Folgender neuer Adapter baut aus eurem finalen main.json die Archivstruktur. Übergib den letzten bestätigten Stand der ganzen Saison, die zugehörigen Halbzeitergebnisse in den Matchzeilen und die für diese Saison belegten Kaderbilder. Die neueren Archivdateien haben optionale Felder, insbesondere standings und halves. Eine spätere Spieleraufnahme lässt sich aus einem aktuellen Bildlink nicht auf die abgeschlossene Saison zurückdatieren.

```python
import json
from pathlib import Path

def archive(d):
    people = {p["id"]: p for p in d["players"]}
    teams = {t["id"]: t["name"] for t in d["teams"]}
    result = {}
    for kind in ("field", "keeper", "team"):
        rows = []
        for r in d[kind]:
            row = dict(r["stats"], team_id=r["team"], team=teams[r["team"]])
            if kind != "team":
                row.update(spieler_id=r["player"], spieler=people.get(r["player"], {}).get("name"))
            rows.append(row)
        result[kind] = rows
    for kind, field in (("hpi", "index"), ("crunch", "crunchtime")):
        result[kind] = []
        for p in d.get(kind, []):
            pid = p.get("dc_id")
            row = dict(p.get(field) or {}, spieler_id=pid, team_id=(p.get("team") or {}).get("dc_id"),
                       spieler=people.get(pid, {}).get("name"), position=p.get("position"))
            if kind == "hpi":
                for k, v in (p.get("index_ex7m") or {}).items():
                    row["ohne_7m_" + k] = v
            result[kind].append(row)
    result["roster"] = [dict(r, name=people.get(r["player"], {}).get("name"),
                             image=r.get("image") or people.get(r["player"], {}).get("image"))
                        for r in d["roster"]]
    result["matches"] = [dict(spiel_id=m["spiel_id"], spieltag=m["spieltag"], datum_utc=m["anwurf_utc"],
                              heim_id=m["homeId"], gast_id=m["awayId"], heim=teams[m["homeId"]],
                              gast=teams[m["awayId"]], heimtore=m["heimtore"], gasttore=m["auswaertstore"],
                              zuschauer=m.get("zuschauer"), halves=m.get("halves"))
                         for m in d["matches"] if m["status"] == "CONFIRMED"]
    return result

if __name__ == "__main__":
    root = Path("public/data")
    d = json.loads((root / "main.json").read_text())
    assert d["meta"]["saison_id"] == "c4a3125f-79f2-11f1-9a19-5f7c8c2ed877"
    result = archive(d)
    ids = {m["spiel_id"] for m in result["matches"]}
    if len(ids) != 306 or len(ids) != len(result["matches"]):
        raise SystemExit("Saison 2026/27 noch nicht vollständig")
    target = root / "history/2026-27.json"
    target.parent.mkdir(exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False))
    tmp.replace(target)
```

Beim Saisonwechsel die Saisonliste in public/season-history.mjs aktualisieren und die Spieler-Bitmaske in public/profile-seasons.mjs aus allen Saisonkadern neu bilden: Für jede Position i in der absteigend sortierten Liste das Bit 1 << i setzen, wenn der Spieler in jener Saison geführt wird. Die aktive Saison belegt Index 0. Vorjahre verschieben sich um ein Bit. Vereinswechsel über Spieler-ID und Team-ID trennen. Spiel-ID im Archiv bewahren, damit die Detailansicht öffnen kann.
