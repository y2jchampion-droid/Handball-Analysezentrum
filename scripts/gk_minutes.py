"""Einsatzzeit der Torhüter aus einem Sportradar-Spielverlauf (Sekunden je Spieler-ID).

Startkeeper = Torhüter, der vor dem ersten Wechsel seines Teams zuerst bei einem Wurf gegen das Team auftaucht
(oder als erster ausgewechselt wird). Wechsel (substitution, nur Torhüter) schalten um. Phasen mit leerem Tor
(empty_net bis goalkeeper_back) zählen nicht als Einsatzzeit. Spielende: letzte Spieluhr, mindestens 60:00.
"""
import xg_events as X


def sec(c):
    a, b = (c or '0:0').split(':'); return int(a) * 60 + int(b)


def keeper_seconds(rep):
    tl = [e for e in rep.get('timeline', [])]
    end = max([sec(e['match_clock']) for e in tl if e.get('match_clock')] + [3600])
    end = max(end, 3600)
    out = {}
    for side in ('home', 'away'):
        first = None
        for e in tl:  # Startkeeper suchen
            if e.get('type') == 'substitution' and e.get('competitor') == side:
                o = next((p for p in e.get('players', []) if p.get('type') == 'substituted_out'), None)
                first = first or (o and o['id']); break
            s = X.shot(e)
            if s and e.get('competitor') not in (side, None) and s[3]:
                first = s[3]['id']; break
        if not first:
            continue
        cur, t0, empty_from = first, 0, None
        for e in tl:
            if e.get('competitor') != side or not e.get('match_clock'):
                continue
            t = sec(e['match_clock'])
            if e['type'] == 'empty_net' and empty_from is None:
                empty_from = t
            elif e['type'] == 'goalkeeper_back' and empty_from is not None:
                out[cur] = out.get(cur, 0) - (t - empty_from); empty_from = None
            elif e['type'] == 'substitution':
                o = next((p for p in e.get('players', []) if p.get('type') == 'substituted_out'), None)
                i = next((p for p in e.get('players', []) if p.get('type') == 'substituted_in'), None)
                if i:
                    out[cur] = out.get(cur, 0) + (t - t0); cur, t0 = i['id'], t
        if empty_from is not None:
            out[cur] = out.get(cur, 0) - (end - empty_from)
        out[cur] = out.get(cur, 0) + (end - t0)
    return out
