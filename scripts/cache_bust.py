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

# Versionsprüfung: index.html kann bis zu 10 Minuten im Browser-Cache liegen. Die Seite fragt deshalb beim Öffnen
# version.json ohne Cache ab und lädt sich einmal mit neuer Adresse neu, wenn eine neuere Version veröffentlicht ist.
(root / 'version.json').write_text('{"v":"%s"}' % ver, encoding='utf-8')
check = ("<script>(function(){var B='%s';try{var u=new URL(location.href);if(u.searchParams.get('_v')){u.searchParams.delete('_v');"
         "history.replaceState(null,'',u.pathname+(u.search||'')+u.hash)}}catch(e){}"
         "fetch('version.json?t='+Date.now(),{cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(j){"
         "if(!j||!j.v||j.v===B)return;var k='7s-reload-'+j.v;try{if(sessionStorage.getItem(k))return;sessionStorage.setItem(k,'1')}catch(e){}"
         "var u=new URL(location.href);u.searchParams.set('_v',j.v);location.replace(u.href)}).catch(function(){})})();</script>") % ver
idx = root / 'index.html'
if idx.exists():
    s = idx.read_text(encoding='utf-8')
    s = s.replace('<head>', '<head>' + check, 1) if '<head>' in s else check + s
    idx.write_text(s, encoding='utf-8')
    print('Versionsprüfung eingebaut')
