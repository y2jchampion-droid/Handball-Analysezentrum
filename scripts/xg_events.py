"""xG für einzelne Spiele aus den Sportradar-Ereignissen (Spielanalyse, Live-Stand).

Die Quoten je Wurfart werden aus allen Spielberichten der laufenden Saison (site/data/match-reports)
berechnet, mit genau der Einteilung, die auch das einzelne Spiel bekommt. Dadurch passen Wurfart und
Quote zusammen (das Saisonmodell in xg.py nutzt dagegen die HBL-Statistik über vier Spielzeiten).

Wurfarten: Siebenmeter, Gegenstoß, Kreis, Durchbruch, Freiwurf; Würfe ohne Wurfart nach Position des
Werfers: Außen, Rückraum, Kreisläufer, sonstige.
Leeres Tor: Tore ohne Torhüter zählen bei Toren, Würfen und Würfen aufs Tor mit, xG = 0,95, xGOT = 1,0;
für Torhüter zählen sie nicht. In die Quoten gehen sie nicht ein.
"""
import json
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / 'site' / 'data'
EMPTY_XG = 0.95
SHOTS = ('score_change', 'shot_saved', 'shot_off_target', 'shot_blocked', 'seven_m_missed')
LABEL = {'sevenMetre': '7 m', 'fastBreak': 'Gegenstoß', 'pivot': 'Kreis', 'breakthrough': 'Durchbruch', 'freeThrow': 'Freiwurf',
         'wing': 'Außen (ohne Wurfart)', 'back': 'Rückraum (ohne Wurfart)', 'pivotPos': 'Kreisläufer (ohne Wurfart)', 'other': 'sonstige'}


def _maps(main=None):
    main = main or json.loads((DATA / 'main.json').read_text(encoding='utf-8'))
    tl = json.loads((DATA / 'timeline-stats.json').read_text(encoding='utf-8'))
    sr2 = {v: k for k, v in (tl.get('playerMap') or {}).items()}
    pos = {r['player']: r.get('position') for r in main.get('roster', [])}
    return sr2, pos


def shot(e):
    """(Werfer-ID, Tor?, aufs Tor?, Torhüter-Name oder None, leeres Tor?) für ein Wurfereignis, sonst None."""
    t = e.get('type')
    if t not in SHOTS:
        return None
    ps = e.get('players', [])
    if t == 'score_change':
        gk = next((x for x in ps if x.get('type') == 'goalkeeper'), None)
        return (e.get('scorer') or {}).get('id'), 1, True, gk, gk is None
    who = (e.get('player') or {}).get('id') or next((x.get('id') for x in ps if x.get('type') == 'shot'), None)
    gk = next((x for x in ps if x.get('type') == 'saved'), None)
    on = t == 'shot_saved' or (t == 'seven_m_missed' and gk is not None)
    return who, 0, on, gk, False


def category(e, srid, sr2, pos):
    if e.get('method') == 'penalty' or e.get('type') == 'seven_m_missed':
        return 'sevenMetre'
    st = e.get('shot_type')
    if st == 'fast_break': return 'fastBreak'
    if st == 'pivot': return 'pivot'
    if st == 'breakthrough': return 'breakthrough'
    if st == 'direct_free_throw': return 'freeThrow'
    p = pos.get(sr2.get(srid))
    return 'wing' if p in ('LW', 'RW') else 'back' if p in ('LB', 'CB', 'RB') else 'pivotPos' if p == 'P' else 'other'


def rates(main=None, reports=None):
    """Quoten je Wurfart aus allen Spielberichten: conv = Tore/Würfe, goalOnTarget = Tore/Würfe aufs Tor."""
    sr2, pos = _maps(main)
    c = defaultdict(lambda: [0, 0, 0])  # Würfe, aufs Tor, Tore
    files = reports or [p for p in (DATA / 'match-reports').glob('*.json') if p.name != 'index.json']
    for f in files:
        rep = json.loads(Path(f).read_text(encoding='utf-8')) if not isinstance(f, dict) else f
        for e in rep.get('timeline', []):
            s = shot(e)
            if not s or s[4]:
                continue
            k = category(e, s[0], sr2, pos); c[k][0] += 1; c[k][1] += s[2]; c[k][2] += s[1]
    tot = [sum(v[i] for v in c.values()) for i in range(3)]
    out = {}
    for k, (a, on, g) in c.items():
        if a < 30:  # zu wenige Würfe: Ligaschnitt aller Würfe
            out[k] = {'conv': tot[2] / tot[0], 'goalOnTarget': tot[2] / tot[1], 'attempts': a}
        else:
            out[k] = {'conv': g / a, 'goalOnTarget': g / max(1, on), 'attempts': a}
    out['_all'] = {'conv': tot[2] / tot[0], 'goalOnTarget': tot[2] / tot[1], 'attempts': tot[0]}
    return out


def game(rep, R=None, main=None):
    """xG eines Spiels: teams[home|away], players[sr-ID], keepers[sr-ID] (Torhüter, nur Würfe gegen ihn)."""
    sr2, pos = _maps(main)
    R = R or rates(main)
    T = {x: dict(tore=0, wuerfe=0, aufsTor=0, xg=0.0, xgot=0.0, leeresTor=0) for x in ('home', 'away')}
    P = defaultdict(lambda: dict(team=None, name='', tore=0, wuerfe=0, xg=0.0, leeresTor=0))
    K = defaultdict(lambda: dict(team=None, name='', paraden=0, gegentore=0, xgot=0.0))
    for e in rep.get('timeline', []):
        s = shot(e)
        if not s:
            continue
        who, goal, on, gk, empty = s; c = e.get('competitor')
        if c not in T:
            continue
        r = R.get(category(e, who, sr2, pos), R['_all'])
        xg = EMPTY_XG if empty else r['conv']
        xgot = (1.0 if empty else r['goalOnTarget']) if on else 0.0
        t = T[c]; t['tore'] += goal; t['wuerfe'] += 1; t['aufsTor'] += on; t['xg'] += xg; t['xgot'] += xgot; t['leeresTor'] += empty
        if who:
            nm = (e.get('scorer') or e.get('player') or {}).get('name') or next((x.get('name') for x in e.get('players', []) if x.get('id') == who), '')
            p = P[who]; p['team'] = c; p['name'] = p['name'] or nm; p['tore'] += goal; p['wuerfe'] += 1; p['xg'] += xg; p['leeresTor'] += empty
        if gk and on and not empty:
            k = K[gk['id']]; k['team'] = 'away' if c == 'home' else 'home'; k['name'] = gk.get('name', '')
            k['xgot'] += xgot; k['gegentore'] += goal; k['paraden'] += 1 - goal
    for k in K.values():
        k['verhindert'] = k['xgot'] - k['gegentore']
    return {'teams': T, 'players': dict(P), 'keepers': dict(K), 'sr2hbl': sr2}


if __name__ == '__main__':
    R = rates()
    for k, v in sorted(R.items(), key=lambda x: -x[1]['attempts']):
        print(f"{LABEL.get(k, k):28s} Würfe {v['attempts']:5d}  Tore/Wurf {100 * v['conv']:5.1f} %  Tore/Wurf aufs Tor {100 * v['goalOnTarget']:5.1f} %")
