"""Hängt beim Veröffentlichen eine neue Versionskennung an alle lokalen Skript-, Stil- und Datendateien,
damit Browser nach jedem Update sofort die neue Fassung laden."""
import re, sys
from pathlib import Path

root, ver = Path(sys.argv[1]), sys.argv[2]
pat = re.compile(r"""((?:\./|\.\./)?[A-Za-z0-9_\-/]+\.(?:mjs|js|css|json))(?:\?v=[^'"`&]*)?(?=['"`])""")
count = 0
for f in list(root.glob('*.html')) + list(root.glob('*.js')) + list(root.glob('*.mjs')):
    s = f.read_text(encoding='utf-8')
    new, n = pat.subn(lambda m: m.group(1) + '?v=' + ver if not m.group(1).startswith(('http', '//')) else m.group(0), s)
    if n:
        f.write_text(new, encoding='utf-8'); count += n
print(f'{count} Verweise mit Version {ver} versehen')
