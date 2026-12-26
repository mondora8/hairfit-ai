"""Contact sheet of every illustration, for review: python tools/sheet.py out.jpg"""
import json
import sys

from PIL import Image, ImageDraw

s = json.load(open("backend/data/hairstyles.json"))
W = 7
sh = Image.new("RGB", (W * 230, 5 * 260))
for i, x in enumerate(s):
    im = Image.open(f"backend/assets/styles/{x['slug']}.jpg").resize((230, 259))
    ImageDraw.Draw(im).text((5, 5), x["slug"], fill="white")
    sh.paste(im, (i % W * 230, i // W * 260))
sh.save(sys.argv[1])
