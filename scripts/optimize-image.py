"""Uso: python3 scripts/optimize-image.py foto.jpg public/assets/nombre"""
from pathlib import Path
import sys
from PIL import Image, ImageOps
if len(sys.argv) != 3:
 raise SystemExit(__doc__)
source, target = sys.argv[1:]
im = ImageOps.exif_transpose(Image.open(source)).convert('RGB')
base = Path(target)
base.parent.mkdir(parents=True, exist_ok=True)
for size in (640, 1280, 1920):
 out = im.copy()
 out.thumbnail((size, size))
 path = base.parent / f'{base.name}-{size}.webp'
 out.save(path, 'WEBP', quality=85)
 print(path)
