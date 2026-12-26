"""Barber reference card as a PNG."""
import io

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import ROOT

INK, PAPER, MUTED, LINE, BLUE = "#0d0f14", "#f5f6f8", "#5a6172", "#d5d9e2", "#2f4dff"
GUARDS = [(1, "skin"), (2, "0.5"), (3, "1"), (6, "2"), (10, "3"), (13, "4"), (16, "5"), (19, "6"), (22, "7"), (25, "8")]


def _font(name, size):
    return ImageFont.truetype(str(ROOT / "assets" / "fonts" / name), size)


def cm(r):
    a, b = r
    return f"{a / 10:g} to {b / 10:g} cm"


def guard(mm):
    if mm >= 26:
        return "scissors"
    g = min(GUARDS, key=lambda x: abs(x[0] - mm))[1]
    return "skin" if g == "skin" else f"#{g}"


def sides_text(m):
    a, b = m["sides_mm"]
    lo, hi = guard(a), guard(b)
    return cm((a, b)) + (f" ({lo} to {hi} guard)" if hi != "scissors" and lo != hi else "")


def fade_text(m):
    t, h = m["fade_type"], m["fade_height"]
    if t == "none":
        return "No fade"
    if t == "undercut":
        return "Undercut, disconnected"
    name = {"fade": "Fade", "taper": "Taper"}.get(t, t.capitalize() + " fade")
    return f"{name}, {h} height"


EDGE = {"natural": "Keep it natural", "crisp": "Crisp edge-up", None: "Ask me first"}


def fields(style, options) -> list[tuple[str, str]]:
    m = style["metadata"]
    return [("Fade", fade_text(m)), ("Top", cm(m["top_mm"])), ("Sides and back", sides_text(m)),
            ("Hairline", EDGE.get(options.get("edge"), EDGE[None])), ("Styling", m["routine"]), ("Products", ", ".join(m["products"]))]


def _wrap(d, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = f"{cur} {w}".strip()
        if d.textlength(t, font=font) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    return lines + [cur]


def card(style: dict, options: dict, preview: bytes | None, reference: bytes | None, reference_kind: str) -> bytes:
    W, P = 1200, 64
    im = Image.new("RGB", (W, 2400), PAPER)
    d = ImageDraw.Draw(im)
    disp, body, bold = "BigShoulders-Bold.ttf", "Figtree-Regular.ttf", "Figtree-SemiBold.ttf"
    d.rectangle((0, 0, W, 210), fill=INK)
    d.text((P, 40), "HAIRFIT AI", font=_font(bold, 26), fill="#9fb0ff")
    size = 100
    while d.textlength(style["name"], font=_font(disp, size)) > W - 2 * P:
        size -= 4
    d.text((P, 72), style["name"], font=_font(disp, size), fill="white")
    y = 210 + 40
    pics = []
    if preview:
        pics.append((preview, "AI preview on my photo (an estimate)"))
    if reference:
        pics.append((reference, "Reference photo" if reference_kind == "photo" else "Reference illustration"))
    if pics:
        w = (W - 2 * P - 24 * (len(pics) - 1)) // len(pics)
        w = min(w, 640)
        h = int(w * 1.15)
        for i, (data, label) in enumerate(pics):
            x = P + i * (w + 24)
            pic = ImageOps.fit(Image.open(io.BytesIO(data)).convert("RGB"), (w, h), Image.LANCZOS, centering=(.5, .3))
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 20, fill=255)
            im.paste(pic, (x, y), mask)
            d.text((x, y + h + 12), label, font=_font(body, 24), fill=MUTED)
        y += h + 70
    big, small = _font(bold, 34), _font(body, 26)
    d.text((P, y), "Ask for", font=_font(bold, 26), fill=BLUE)
    y += 38
    for ln in _wrap(d, style["metadata"]["barber_instructions"], big, W - 2 * P):
        d.text((P, y), ln, font=big, fill=INK)
        y += 46
    y += 24
    for k, v in fields(style, options):
        d.line((P, y, W - P, y), fill=LINE, width=2)
        y += 18
        d.text((P, y + 3), k, font=small, fill=MUTED)
        for ln in _wrap(d, v, _font(body, 30), W - 2 * P - 270):
            d.text((P + 270, y), ln, font=_font(body, 30), fill=INK)
            y += 40
        y += 14
    d.line((P, y, W - P, y), fill=LINE, width=2)
    y += 26
    for ln in _wrap(d, "Lengths are starting points. Adjust them together with your barber to suit your hair, crown and head shape.", small, W - 2 * P):
        d.text((P, y), ln, font=small, fill=MUTED)
        y += 34
    im = im.crop((0, 0, W, y + 40))
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()
