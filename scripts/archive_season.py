"""Saisonarchiv (Originallogik): baut history/<saison>.json aus dem finalen main.json."""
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
