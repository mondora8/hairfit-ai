EDGE = {"natural": "Keep the front hairline natural and soft.", "crisp": "Give the front hairline a crisp barber edge-up without moving it.", None: ""}


def build(style: dict, texture: str | None, options: dict, strict: bool) -> str:
    m = style["metadata"]
    lines = [
        "Edit this photograph of a man. Change ONLY the hair on his head. This must look like the same photograph taken after a haircut.",
        f"New haircut: {m['prompt']}.",
        f"Length on top about {m['top_mm'][0] / 10:g}-{m['top_mm'][1] / 10:g} cm, sides about {m['sides_mm'][0] / 10:g}-{m['sides_mm'][1] / 10:g} cm.",
        f"His natural hair texture is {texture}; keep it." if texture else "Keep his natural hair texture.",
        f"Hair colour: {options['colour']}." if options.get("colour") else "Keep his natural hair colour.",
        EDGE.get(options.get("edge"), ""),
        "Fit the cut to his real head size, angle and hairline. Do not lower or fill in the hairline.",
        "Keep identical: face, bone structure, skin tone and texture, eyes, eyebrows, nose, lips, ears, facial hair, expression, clothing, "
        "background, framing, camera angle and lighting. Do not beautify, slim or retouch.",
        "Photorealistic individual strands, natural scalp visibility in faded areas, matching light, shadow, focus and grain. "
        "Output one full image with the same framing. No text, borders, or side-by-side.",
    ]
    if strict:
        lines.append("Important: the previous attempt failed because the face moved or the haircut barely changed. "
                     "Keep the head in exactly the same position and make the new haircut clearly visible.")
    return "\n".join(x for x in lines if x)
