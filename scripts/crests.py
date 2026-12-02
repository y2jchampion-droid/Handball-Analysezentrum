"""Vereinswappen: hochauflösend laden und einheitlich zuschneiden (randlos, quadratisch, transparent)."""
from io import BytesIO
from pathlib import Path
from PIL import Image

SIZE, FILL = 512, 0.94  # Kantenlänge und Anteil, den das Wappen an der längeren Seite einnimmt


def normalize(img):
    img = img.convert('RGBA')
    alpha = img.getchannel('A').point(lambda v: 255 if v > 16 else 0)
    box = alpha.getbbox()
    if box:
        img = img.crop(box)
    w, h = img.size
    scale = SIZE * FILL / max(w, h)
    img = img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    out = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
    out.paste(img, ((SIZE - img.width) // 2, (SIZE - img.height) // 2), img)
    return out


def update(teams, folder, session):
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    done = 0
    for t in teams:
        path = folder / f"{t['id']}.png"
        if path.exists() and Image.open(path).size[0] >= SIZE:
            continue
        img = None
        if t.get('logo'):
            try:
                r = session.get(t['logo'].split('?')[0], params={'size': 800, 'format': 'png'}, timeout=40)
                if r.ok and r.content:
                    img = Image.open(BytesIO(r.content))
            except Exception:
                img = None
        if img is None and path.exists():
            img = Image.open(path)
        if img is not None:
            normalize(img).save(path, optimize=True); done += 1
    return done
