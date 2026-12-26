"""Convert illustrate.mjs output into the site's WebP and the barber card's JPEG."""
import glob
from pathlib import Path

from PIL import Image

for f in glob.glob("/tmp/ill-*.png"):
    slug = Path(f).stem[4:]
    im = Image.open(f).convert("RGB")
    im.save(f"frontend/public/styles/{slug}.webp", quality=82, method=6)
    im.save(f"backend/assets/styles/{slug}.jpg", quality=88)
