"""Deterministic recommendation engine.

score = weighted mean of the components below, 0-100. Every number shown to the user comes from here, the
breakdown is stored with the score, and explanations are written from the components that actually moved it.
"""
import numpy as np

from .catalogue_build import SHAPES, TEXTURES

W = dict(face=30, proportions=20, texture=25, feasible=10, hairline=7, preferences=8)
LENGTH_MM = {"shaved": 1, "very_short": 8, "short": 28, "medium": 65, "long": 130}
GROWTH_MM_PER_MONTH = 12.5
PREFS = {"low-maintenance", "professional", "trendy", "short", "longer-top"}
SHAPE_NAME = {"oblong": "rectangular (oblong)"}


def context(analysis: dict, confirmed: dict) -> dict:
    """Merge what was measured with what the user told us. The user's word wins and is treated as certain."""
    hair, m = analysis["hair"], analysis["measurements"]
    probs = analysis["shape_probabilities"]
    if confirmed.get("face_shape"):
        probs = {s: .9 if s == confirmed["face_shape"] else .1 / 6 for s in SHAPES}
    if confirmed.get("texture"):
        tex = {t: float(t == confirmed["texture"]) for t in TEXTURES}
    elif hair.get("texture"):
        # spread an unsure estimate over the neighbouring textures
        i, c = TEXTURES.index(hair["texture"]), max(.35, hair["texture_confidence"])
        raw = np.array([c if j == i else (1 - c) / (1.2 * abs(i - j)) for j in range(4)])
        tex = dict(zip(TEXTURES, (raw / raw.sum()).tolist()))
    else:
        tex = dict.fromkeys(TEXTURES, .25)
    if confirmed.get("length"):
        top = LENGTH_MM[confirmed["length"]]
    else:
        top = hair.get("top_mm")
    receding = {"receding": 1.0, "full": 0.0}.get(confirmed.get("hairline"))
    if receding is None:
        receding = {"higher_corners": .6, "high": .4}.get(hair["hairline"]["shape"], .1)
    return dict(probs=probs, shape=max(probs, key=probs.get), texture=tex, top_mm=top, receding=receding, rel=m["relative"],
                forehead_ratio=hair["hairline"].get("forehead_ratio"),
                texture_known=bool(confirmed.get("texture")), length_known=bool(confirmed.get("length")))


def _target(ctx):
    """Desired added height / side width / fringe from this person's own ratios."""
    r = ctx["rel"]
    height = np.clip(.5 - .19 * r["length"] + .06 * r["jaw"], .08, .95)
    width = np.clip(.35 + .12 * r["length"] - .06 * r["forehead"] - .05 * r["jaw"], .05, .7)
    fringe = .15 + .12 * max(0, r["length"])
    if ctx["forehead_ratio"]:
        fringe += 1.6 * max(0, ctx["forehead_ratio"] - .5)
    return float(height), float(width), float(np.clip(fringe, 0, .85))


def score_style(style: dict, ctx: dict, prefs: set) -> dict:
    m = style["metadata"]
    g = m["geometry"]
    th, tw, tf = _target(ctx)
    c = {}
    c["face"] = sum(p * m["face_shapes"][s] for s, p in ctx["probs"].items())
    c["proportions"] = max(0.0, 1 - (.5 * abs(g["height"] - th) + .3 * abs(g["width"] - tw) + .2 * abs(g["fringe"] - tf)) * 1.7)
    c["texture"] = sum(p * m["textures"][t] for t, p in ctx["texture"].items())
    short_by = 0 if ctx["top_mm"] is None else max(0, m["min_length_mm"] - ctx["top_mm"] * 1.1)
    months = short_by / GROWTH_MM_PER_MONTH
    c["feasible"] = float(np.exp(-months / 3))
    c["hairline"] = 1 - ctx["receding"] * (1 - m["receding_fit"])
    weights = dict(W)
    if prefs:
        c["preferences"] = len(prefs & set(m["tags"])) / len(prefs)
        weights["preferences"] = 8 + 4 * len(prefs)
    else:
        weights.pop("preferences")
    total = sum(weights[k] * c[k] for k in weights) / sum(weights.values())
    # Texture and length are practical limits, not taste: a good average can't rescue a cut the hair can't do.
    gate = min(1.0, .25 + 1.25 * c["texture"]) * min(1.0, .45 + .75 * c["feasible"])
    return dict(slug=style["slug"], score=round(100 * total * gate, 1), months=round(months, 1),
                breakdown={k: round(100 * v) for k, v in c.items()}, gate=round(gate, 2))


def _texture_word(ctx, m):
    t = max(ctx["texture"], key=ctx["texture"].get)
    v = m["textures"][t]
    return t, "Excellent" if v >= .9 else "Good" if v >= .7 else "Workable" if v >= .45 else "Difficult"


def _silhouette(g):
    """Plain words for what this cut does: (top, sides)."""
    top = ("a heavy fringe" if g["fringe"] >= .6 else "real height on top" if g["height"] >= .75 else "moderate height on top" if g["height"] >= .45
           else "a low top" if g["height"] >= .15 else "a flat, close top")
    sides = "very tight sides" if g["width"] <= .12 else "close sides" if g["width"] <= .32 else "tapered sides" if g["width"] <= .5 else "fuller sides"
    return top, sides


def _shape_reason(shape, g):
    """Why this silhouette helps this face shape. None when the silhouette doesn't actually do the job."""
    tall, tight, fringe = g["height"] >= .5, g["width"] <= .32, g["fringe"] >= .5
    return {
        "round": "make a rounder outline look longer" if tall and tight else None,
        "oblong": ("shorten a longer face" if fringe else "avoid adding length to a longer face") if g["height"] <= .5 else None,
        "square": "leave a strong jaw as the main feature" if g["height"] <= .5 else "add some length above a strong jaw",
        "heart": "soften the wider upper half of a heart-shaped face" if fringe or g["width"] >= .4 else None,
        "diamond": "fill out a narrower forehead" if fringe or g["width"] >= .4 else None,
        "triangle": "balance a wider jaw with shape up top" if g["height"] >= .4 else None,
        "oval": "show off balanced proportions" if tall else "keep balanced proportions as they are",
    }[shape]


def _measured_reason(r, g, forehead_ratio):
    """One sentence tied to this person's own measurements, or None."""
    options = []
    if r["length"] > .6 and g["height"] <= .45:
        options.append((r["length"], "Your face measures longer than average, so it helps that this cut adds little height."))
    if r["length"] < -.6 and g["height"] >= .5:
        options.append((-r["length"], "Your face measures wider for its length than average, and the extra height offsets that."))
    if r["jaw"] > .6 and g["height"] >= .4:
        options.append((r["jaw"], "Your jaw measures wider than average, and the volume above it evens things out."))
    if r["jaw"] < -.6 and g["width"] <= .32:
        options.append((-r["jaw"], "Your jaw measures narrower than average, so sides without bulk keep the top from looking wide."))
    if r["forehead"] > .6 and (g["fringe"] >= .5 or g["width"] <= .3):
        options.append((r["forehead"], "Your forehead measures wider than average, and " + ("the fringe covers part of it." if g["fringe"] >= .5 else "tight sides avoid adding to it.")))
    if r["forehead"] < -.6 and g["width"] >= .4:
        options.append((-r["forehead"], "Your forehead measures narrower than average, and hair left at the temples fills it out."))
    if forehead_ratio and forehead_ratio > .55 and g["fringe"] >= .5:
        options.append((1.0, "Your visible forehead is on the taller side, and hair worn forward shortens it."))
    return max(options)[1] if options else None


def explain(style, s, ctx, prefs):
    m, r = style["metadata"], ctx["rel"]
    g = m["geometry"]
    top, sides = _silhouette(g)
    name = SHAPE_NAME.get(ctx["shape"], ctx["shape"])
    article = "an" if name[0] in "aeiou" else "a"
    why = _shape_reason(ctx["shape"], g) if m["face_shapes"][ctx["shape"]] >= .75 else None
    out = [f"With {top} and {sides}, it can {why}." if why else
           f"It has {top} and {sides}, a combination that suits {article} {name} face well." if m["face_shapes"][ctx["shape"]] >= .8 else
           f"It has {top} and {sides}. It isn't a classic pick for {article} {name} face, but it fits your hair."]
    measured = _measured_reason(r, g, ctx["forehead_ratio"])
    if measured:
        out.append(measured)
    t, word = _texture_word(ctx, m)
    if word in ("Excellent", "Good"):
        verb = "is made for" if word == "Excellent" and sum(v >= .7 for v in m["textures"].values()) <= 2 else "works with"
        out.append(f"It {verb} {t} hair" + ("." if ctx["texture_known"] else ", which is what your photo suggests."))
    if ctx["receding"] >= .4 and m["receding_fit"] >= .75:
        out.append("It's also comfortable with a higher or uneven hairline.")
    if s["months"] >= .5:
        n = max(1, round(s["months"]))
        out.append(f"You'd likely need about {n} more month{'s' if n > 1 else ''} of growth on top first.")
    hit = prefs & set(m["tags"])
    if hit:
        out.append("Matches your preference for " + " and ".join(sorted({"short": "a short cut", "longer-top": "length on top", "low-maintenance": "low maintenance"}.get(p, f"a {p} look") for p in hit)) + ".")
    return " ".join(out)


def recommend(styles: list[dict], analysis: dict, confirmed: dict, prefs: set, n=5) -> dict:
    ctx = context(analysis, confirmed)
    by = {s["slug"]: s for s in styles}
    ranked = sorted((score_style(s, ctx, prefs) for s in styles), key=lambda r: (-r["score"], r["slug"]))
    # Keep the five varied: near-identical cuts (same family and silhouette) don't fill several places.
    top, skipped = [], []
    for r in ranked:
        g = by[r["slug"]]["metadata"]["geometry"]
        close = [t for t in top if sum(abs(g[k] - by[t["slug"]]["metadata"]["geometry"][k]) for k in g) < .22]
        (skipped if close else top).append(r)
        if len(top) == n:
            break
    top = sorted(top + skipped[:n - len(top)], key=lambda r: -r["score"])
    for i, r in enumerate(top):
        s = by[r["slug"]]
        t, word = _texture_word(ctx, s["metadata"])
        r.update(rank=i + 1, explanation=explain(s, r, ctx, prefs), texture=t, texture_fit=word)
    return dict(top=top, all={r["slug"]: r["score"] for r in ranked})
