"""Einmalige Erkundung der Sportradar-Spielerdaten (nur zur Ermittlung der Antwortstruktur).
Schreibt docs/sportradar_probe.json. Der API-Key wird nie ausgegeben."""
import json, os, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["leagues"]["hbl"]["source"]
sid, key = cfg["season_id"], os.environ["SPORTRADAR_KEY"]
res = {}

def get(level, path, **params):
    time.sleep(1.2)
    r = requests.get(f"https://api.sportradar.com/handball/{level}/v2/en/{path}", params=params,
                     headers={"x-api-key": key}, timeout=60)
    return r

level = cfg.get("access_level", "trial")
r = get(level, f"seasons/{sid}/competitors.json")
if r.status_code in (401, 403):
    level = "production" if level == "trial" else "trial"
    r = get(level, f"seasons/{sid}/competitors.json")
res["level"] = level
res["competitors_status"] = r.status_code
comps = r.json() if r.ok else {}
res["competitors"] = comps
cid = None
for k in ("season_competitors", "competitors"):
    if comps.get(k):
        cid = comps[k][0]["id"]; break
res["first_competitor"] = cid
if cid:
    r = get(level, f"seasons/{sid}/competitors/{cid}/statistics.json")
    res["statistics_status"] = r.status_code
    res["statistics"] = r.json() if r.ok else r.text[:500]
r = get(level, f"seasons/{sid}/players.json", limit=5)
res["players_status"] = r.status_code
res["players"] = r.json() if r.ok else r.text[:500]
Path("docs").mkdir(exist_ok=True)
Path("docs/sportradar_probe.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print({k: v for k, v in res.items() if k.endswith("_status") or k in ("level", "first_competitor")})
