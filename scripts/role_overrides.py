"""Redaktionelle Kaderrollen aus site/role-overrides.mjs für die Python-Skripte (eine Quelle für App und Grafiken)."""
import re
from pathlib import Path
SRC = Path(__file__).resolve().parent.parent / 'site' / 'role-overrides.mjs'

LONG = {'LW': 'Left Wing', 'LB': 'Left Back', 'CB': 'Centre Back', 'RB': 'Right Back', 'RW': 'Right Wing', 'P': 'Pivot', 'G': 'Goalkeeper'}

def load():
    txt = SRC.read_text(encoding='utf-8')
    return [dict(zip(('player', 'team', 'position'), m)) for m in
            re.findall(r"player:\s*'([^']+)',\s*team:\s*'([^']+)',\s*position:\s*'([^']+)'", txt)]

def apply(main, network=None, timeline=None):
    """Setzt die Positionen in main.json-Daten (Kader, HPI) und optional in den Rollen des Vorlagennetzes."""
    ov = load()
    for o in ov:
        for r in main.get('roster', []):
            if r['player'] == o['player'] and r['team'] == o['team']:
                r['position'] = o['position']
        for h in main.get('hpi', []):
            if h.get('dc_id') == o['player']:
                h['position'] = LONG.get(o['position'], o['position'])
        if network is not None:
            sr = (network.get('playerMap') or {}).get(o['player']) or ((timeline or {}).get('playerMap') or {}).get(o['player'])
            if sr and 'roles' in network:
                network['roles'][sr] = o['position']
    return ov
