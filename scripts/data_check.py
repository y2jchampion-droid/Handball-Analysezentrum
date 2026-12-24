"""Datenprüfung nach dem Update: meldet Lücken, bevor sie in Analysen oder Posts landen.

Schreibt site/data/health.json (nur Zählwerte) und gibt Warnungen als GitHub-Annotationen aus.
Bricht nie ab: das Update läuft weiter, die Warnungen stehen im Lauf und in der App unter „Datenstand“.
"""
import json, datetime as dt
from pathlib import Path
D = Path(__file__).resolve().parent.parent / 'site' / 'data'
load = lambda n: json.loads((D / n).read_text(encoding='utf-8')) if (D / n).exists() else None
m = load('main.json'); warn = []; info = {}
conf = [x for x in m['matches'] if x.get('status') == 'CONFIRMED']
info['beendete Spiele'] = len(conf)
# 1) Sportradar-Spielberichte: Tore im Verlauf = Endstand?
idx = load('match-reports/index.json') or []
gaps = []
for e in idx:
    f = D / 'match-reports' / (e['id'].split(':')[-1] + '.json')
    if not f.exists() or not e.get('score'): continue
    r = json.loads(f.read_text(encoding='utf-8'))
    goals = sum(1 for t in r.get('timeline', []) if t.get('type') == 'score_change')
    diff = sum(e['score']) - goals
    if diff: gaps.append((e.get('round'), e['home'], e['away'], diff))
info['Spielberichte'] = len(idx); info['Spielberichte mit fehlenden Toren'] = len(gaps)
if len(idx) < len(conf): warn.append(f'{len(conf) - len(idx)} beendete Spiele ohne Sportradar-Spielbericht')
for rd, h, a, d in gaps[-5:]: warn.append(f'Spieltag {rd}: {h} – {a}, ' + (f'{d} Tor(e) fehlen im Spielverlauf' if d > 0 else f'{-d} Tor(e) zu viel im Spielverlauf (doppelt erfasst)'))
# 2) Kader: Feldspieler mit Einsätzen, aber ohne Position
pos = {(r['team'], r['player']): r.get('position') for r in m['roster']}
nopos = [r for r in m['field'] if (r['stats'].get('games') or 0) > 0 and not pos.get((r['team'], r['player']))]
info['Spieler ohne Position'] = len(nopos)
names = {p['id']: p['name'] for p in m.get('players', [])}
if nopos: warn.append(f'{len(nopos)} Spieler mit Einsatz, aber ohne Kaderposition: ' + ', '.join(names.get(r['player'], '?') for r in nopos[:6]))
# 3) Kaderdaten (HBL-Spielberichtsbögen) aktuell?
sq = load('squad.json')
info['Spiele mit Kaderdaten'] = sq['games'] if sq else 0
if not sq or sq['games'] < len(conf) - 2: warn.append(f"Kaderdaten veraltet: {info['Spiele mit Kaderdaten']} von {len(conf)} Spielen")
# 4) Spielverläufe (Wurfarten, Durchbrüche, Siebenmeter)
tl = load('timeline-stats.json')
tg = max((t.get('games', 0) for t in (tl or {}).get('teams', {}).values()), default=0) if tl else 0
info['Spielverläufe (max. je Team)'] = tg
# 5) HPI je Spieltag vorhanden?
rounds = sorted({x['spieltag'] for x in conf})
nohpi = [r for r in rounds if not (D / f'round-{r}.json').exists() or not (load(f'round-{r}.json') or {}).get('hpi')]
info['Spieltage ohne HPI'] = len(nohpi)
if nohpi: warn.append('HPI fehlt für Spieltag ' + ', '.join(map(str, nohpi)))
# 6) Aktualität
ab = m['meta'].get('abruf_utc', '')[:19]
info['Abruf'] = ab
out = {'stand': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), 'ok': not warn, 'warnungen': warn, 'werte': info}
(D / 'health.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
for k, v in info.items(): print(f'{k}: {v}')
for w in warn: print(f'::warning::Datenprüfung: {w}')
print('Datenprüfung: ' + ('alles in Ordnung' if not warn else f'{len(warn)} Hinweis(e)'))
