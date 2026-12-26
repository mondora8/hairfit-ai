"""Photo -> visible facial proportions, hair measurements and an estimated face shape.

Everything returned is derived from pixels. Millimetre figures assume an average 140 mm adult cheekbone width,
because a single photograph has no scale, so they are labelled as approximate everywhere they are shown.
"""
import cv2
import numpy as np

from . import vision
from .catalogue_build import SHAPES, TEXTURES
from .security import err
from .vision import FACE_SKIN, HAIR, OTHER

# Aligned head crop: eyes level, cheekbone width = CK pixels, chin at CHIN_Y
W, H, CK, CX, CHIN_Y = 480, 660, 200, 240, 540
MM = 140 / CK

# Mean and spread of pose-corrected MediaPipe ratios over a small set of portraits (see docs/ANALYSIS.md).
BASE = {
    "length": (1.265, .085), "forehead": (.873, .022), "jaw": (.790, .024), "chin": (.435, .033), "jaw_angle": (147.0, 4.0),
}
# Prototype for each shape in spreads from the mean:  length forehead jaw chin jaw_angle(+ = softer)
PROTOTYPES = {
    "oval": (.45, .1, -.35, -.3, .4), "round": (-1.3, 0, .1, .3, .9), "square": (-.7, .3, 1.2, .9, -1.1),
    "oblong": (1.6, .1, .3, .2, 0), "heart": (.2, 1.1, -1.1, -1.1, .3), "diamond": (.5, -1.3, -.8, -.8, .2),
    "triangle": (-.1, -1.1, 1.3, .9, -.4),
}
WEIGHTS = np.array([1.2, 1.0, 1.1, .7, .7])


def shape_probabilities(ratios: dict) -> dict:
    z = np.array([np.clip((ratios[k] - m) / s, -2.6, 2.6) for k, (m, s) in BASE.items()])
    d = np.array([np.sum(WEIGHTS * (z - np.array(PROTOTYPES[s])) ** 2) for s in SHAPES])
    p = np.exp(-(d - d.min()) / 2.2)
    p /= p.sum()
    return {s: round(float(v), 4) for s, v in zip(SHAPES, p)}


def ratios_from_points(p: np.ndarray) -> dict:
    """p: Nx3 pose-corrected landmarks, any scale."""
    d = lambda a, b: float(np.linalg.norm(p[a] - p[b]))

    def ang(a, b, c):
        u, v = p[a][:2] - p[b][:2], p[c][:2] - p[b][:2]
        return float(np.degrees(np.arccos(np.clip(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)), -1, 1))))
    ck = d(234, 454)
    return dict(length=d(10, 152) / ck, forehead=d(54, 284) / ck, jaw=d(172, 397) / ck, chin=d(149, 378) / ck,
                jaw_angle=(ang(58, 172, 152) + ang(288, 397, 152)) / 2)


def head_align(pts: np.ndarray) -> np.ndarray:
    """2x3 matrix from photo to the aligned head crop."""
    eye_r, eye_l = pts[[33, 133], :2].mean(0), pts[[263, 362], :2].mean(0)
    a = np.degrees(np.arctan2(*(eye_l - eye_r)[::-1]))
    s = CK / np.linalg.norm(pts[234, :2] - pts[454, :2])
    m = cv2.getRotationMatrix2D(tuple(map(float, pts[152, :2])), a, s)
    m[:, 2] += np.array([CX, CHIN_Y]) - pts[152, :2]
    # centre on the face, not on the chin point
    mid = m @ np.append(pts[[234, 454], :2].mean(0), 1)
    m[0, 2] += CX - mid[0]
    return m


def apply(m, pts):
    return pts[:, :2] @ m[:, :2].T + m[:, 2]


def _column_hairline(lab, x, y_brow):
    """First hair pixel above the brow in a column (None = no hair above), requiring a run so specks don't count."""
    col = lab[:y_brow, x][::-1]
    run = 0
    for i, v in enumerate(col):
        run = run + 1 if v == HAIR else 0
        if run >= 5:
            return y_brow - (i - 4)
    return None


def _texture(gray, mask):
    """Curl estimate from how consistently strands run in one direction. A weak signal: always confirmed by the user."""
    core = cv2.erode(mask.astype(np.uint8), np.ones((7, 7))) > 0
    if core.sum() < 900:
        return None, 0.0, {}
    g = cv2.GaussianBlur(gray, (0, 0), 1.0).astype(np.float32)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    b = lambda a: cv2.GaussianBlur(a, (0, 0), 5)
    jxx, jyy, jxy = b(gx * gx), b(gy * gy), b(gx * gy)
    e = jxx + jyy
    coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (e + 1e-3)
    energy = float(np.sqrt(np.median(e[core])))
    c = float(np.average(coh[core], weights=e[core] + 1e-3))
    centres = np.array([.66, .54, .43, .33])
    p = np.exp(-((c - centres) / .1) ** 2 / 2)
    p /= p.sum()
    strength = float(np.clip((energy - 4) / 14, 0, 1))  # flat or blown-out hair carries no strand information
    conf = float(np.clip(p.max() * strength, 0, .6))
    return TEXTURES[int(p.argmax())], conf, dict(coherence=round(c, 3), detail=round(energy, 1))


def analyse(bgr: np.ndarray) -> dict:
    found = vision.faces(bgr)
    if not found:
        raise err(422, "no_face", "We couldn't find a face. Use a front-facing photo with your whole face in view and close enough to fill most of the frame.")
    if len(found) > 1 and found[1]["size"] > .35 * found[0]["size"]:
        raise err(422, "many_faces", "There's more than one face in this photo. Crop it so only you are in it.")
    f = found[0]
    pts, warnings, quality = f["pts"], [], 1.0

    def warn(code, text, factor):
        nonlocal quality
        warnings.append(dict(code=code, message=text))
        quality *= factor

    ck_px = float(np.linalg.norm(pts[234, :2] - pts[454, :2]))
    if ck_px < 70:
        raise err(422, "face_small", "Your face is too small in this photo to measure. Move closer or crop in.")
    if ck_px < 130:
        warn("face_small", "Your face is small in this photo, so the measurements are less exact.", .85)

    # --- head pose; landmarks are rotated back to face-on before measuring
    r = f["rot"]
    yaw = float(np.degrees(np.arctan2(r[0, 2], r[2, 2])))
    nose = pts[1, :2]
    turn = abs(np.linalg.norm(nose - pts[234, :2]) - np.linalg.norm(nose - pts[454, :2])) / ck_px
    if turn > .55 or abs(yaw) > 45:
        raise err(422, "turned", "Your head is turned too far to the side. Face the camera and try again.")
    if turn > .25:
        warn("turned", "Your head is turned slightly. A straight-on photo gives a better estimate.", .8)
    if f["blend"].get("jawOpen", 0) > .35:
        warn("mouth_open", "Your mouth is open, which makes your face look longer.", .8)
    elif (f["blend"].get("mouthSmileLeft", 0) + f["blend"].get("mouthSmileRight", 0)) / 2 > .6:
        warn("smiling", "A big smile widens the cheeks and jaw. A relaxed face measures better.", .9)

    flipped = pts * np.array([1, -1, -1])
    ratios = ratios_from_points(flipped @ r)

    # --- aligned crop
    m = head_align(pts)
    crop = cv2.warpAffine(bgr, m, (W, H), flags=cv2.INTER_AREA if ck_px > CK else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    inside = cv2.warpAffine(np.full(bgr.shape[:2], 255, np.uint8), m, (W, H)) > 0
    q = apply(m, pts)
    seg = vision.segment(crop)
    seg[~inside] = 0
    seg[~inside, 0] = 1
    lab = seg.argmax(2)
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)

    face_poly = np.zeros((H, W), np.uint8)
    cv2.fillConvexPoly(face_poly, cv2.convexHull(q.astype(np.int32)), 1)
    fg = gray[face_poly > 0]
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F)[face_poly > 0].std())
    if sharp < 4:
        warn("blurry", "This photo is blurry. A sharper one will measure better.", .7)
    if fg.mean() < 45:
        warn("dark", "This photo is dark, so some details may be missed.", .8)
    elif np.mean(fg > 250) > .2:
        warn("bright", "Parts of your face are overexposed.", .85)

    # --- things covering the face
    brow_y = int(min(q[[105, 334], 1]))
    eye = np.zeros((H, W), np.uint8)
    for ids in ([33, 160, 158, 133, 153, 144], [263, 387, 385, 362, 380, 373]):
        cv2.fillConvexPoly(eye, cv2.convexHull(q[ids].astype(np.int32)), 1)
    eye = cv2.dilate(eye, np.ones((9, 9)))
    if np.mean(lab[eye > 0] == OTHER) > .45:
        warn("glasses", "Your eyes look covered. Take off sunglasses for a better reading.", .8)
    head_zone = lab[max(0, brow_y - 170):brow_y - 10, CX - 90:CX + 90]
    hat = float(np.mean(head_zone == OTHER))
    covered_head = hat > .2
    if covered_head:
        warn("head_covered", "Something seems to be covering your hair. Take off hats or headwear so we can see it.", .7)

    # --- hairline
    xs_mid = [CX + int(v * CK) for v in np.linspace(-.12, .12, 7)]
    mids = [_column_hairline(lab, x, brow_y) for x in xs_mid]
    hits = [v for v in mids if v is not None]
    hairline = {"visible": False, "shape": "not_visible", "note": "Your hairline isn't clearly visible, so we haven't judged it."}
    hy = None
    chin_y, brow_to_chin = q[152, 1], q[152, 1] - brow_y
    hair_mask = lab == HAIR
    above = hair_mask[:brow_y]
    has_hair = above.sum() > 1200
    if covered_head:
        pass
    elif len(hits) >= 4:
        hy = float(np.median(hits))
        forehead_ratio = (brow_y - hy) / brow_to_chin
        if forehead_ratio < .16:
            hairline = {"visible": False, "shape": "covered", "note": "Hair is covering your forehead, so your hairline can't be seen."}
            hy = None
        else:
            temples = [[_column_hairline(lab, CX + sgn * int(v * CK), brow_y) for v in (.26, .3, .34)] for sgn in (-1, 1)]
            t = [np.median([v for v in side if v is not None]) if any(v is not None for v in side) else None for side in temples]
            # corners sitting higher than the centre are what a recessed (M-shaped) front looks like
            lifts = [(hy - v) / CK for v in t if v is not None]
            shape, note = "even", "Your visible hairline looks fairly even."
            if len(lifts) == 2 and min(lifts) > .06:
                shape, note = "higher_corners", "The corners of your visible hairline look higher than the centre."
            elif forehead_ratio > .62:
                shape, note = "high", "Your visible hairline sits fairly high."
            elif len(lifts) == 2 and np.mean(lifts) < -.12:
                shape, note = "rounded", "Your visible hairline looks rounded."
            hairline = {"visible": True, "shape": shape, "note": note, "forehead_ratio": round(float(forehead_ratio), 3)}
    elif not has_hair:
        hairline["note"] = "We can't see hair above your forehead, so we haven't judged a hairline."

    # --- visible hair length
    hair = dict(hairline=hairline, texture=None, texture_confidence=0.0, length=None, top_mm=None, side_mm=None, density=None, density_note="")
    ears_y = int(q[[234, 454], 1].mean())
    if covered_head:
        hair["length"] = None
    elif not has_hair:
        hair.update(length="shaved", top_mm=1)
    else:
        rows = np.where(hair_mask[:, CX - 60:CX + 60].sum(1) > 6)[0]
        top_y = int(rows[0]) if len(rows) else 0
        edge = apply(m, np.array([[0, 0, 0]]))[0][1]
        cut_off = top_y <= max(2, edge + 3)
        if cut_off:
            warn("cropped_top", "The top of your hair is outside the photo, so please tell us its length.", .95)
        # Average crown sits about 95 mm above the brow; anything beyond that is hair standing up.
        rise = max(0.0, (brow_y - top_y) * MM - 95)
        band = hair_mask[brow_y - 20:ears_y]
        side = float(np.median([max(0, q[234, 0] - np.argmax(b)) if b[:CX].any() else 0 for b in band] +
                               [max(0, W - 1 - np.argmax(b[::-1]) - q[454, 0]) if b[CX:].any() else 0 for b in band])) * MM
        below = hair_mask[int(q[172, 1]):, :].sum() / CK**2
        covered = hairline["shape"] == "covered"
        fringe = 45 if covered else 0
        if below > .12:
            length, top = "long", max(120, rise)
        else:
            top = max(rise * 1.4 + 6, fringe)
            length = "very_short" if top < 12 else "short" if top < 40 else "medium"
        tex, conf, detail = _texture(gray, hair_mask & (np.arange(H)[:, None] < ears_y))
        if length == "very_short":
            conf *= .7  # curl barely shows at this length
        if cut_off:
            length, top = None, 40  # ask instead of guessing
        hair.update(length=length, top_mm=int(round(top)), side_mm=int(round(side)), texture=tex,
                    texture_confidence=round(conf * quality, 2), texture_detail=detail)
        if sharp >= 6 and ck_px >= 130 and length not in (None, "very_short"):
            zone = np.zeros((H, W), np.uint8)
            y0 = int(hy or brow_y - 60)
            zone[top_y + 8:max(top_y + 9, y0 - 8), CX - 60:CX + 60] = 1
            cov = float((seg[:, :, HAIR] * zone).sum() / max(1, zone.sum()))
            hair["density"] = "even" if cov > .85 else "varied"
            hair["density_note"] = "Coverage on top looks even in this photo." if cov > .85 else "Coverage on top looks uneven in this photo. Lighting and styling can cause that."

    # --- shape and confidence
    probs = shape_probabilities(ratios)
    ranked = sorted(probs, key=probs.get, reverse=True)
    confidence = round(probs[ranked[0]] * min(1.0, quality) * .9, 2)  # never claims full certainty from one photo
    mm = lambda v: int(round(v * 140 / 5) * 5)
    measurements = dict(
        ratios={k: round(v, 3) for k, v in ratios.items()},
        relative={k: round(float((ratios[k] - m_) / s), 2) for k, (m_, s) in BASE.items()},
        approx_mm=dict(face_length=mm(ratios["length"]) if hy is None else int(round((chin_y - hy) * MM / 5) * 5),
                       face_width=140, forehead=mm(ratios["forehead"]), cheekbones=140, jaw=mm(ratios["jaw"])),
        length_from="hairline" if hy is not None else "upper forehead",
        chin="narrow" if ratios["chin"] < .41 else "broad" if ratios["chin"] > .465 else "medium",
        jawline="angular" if ratios["jaw_angle"] < 144 else "soft" if ratios["jaw_angle"] > 150 else "balanced",
        photo_quality=round(quality, 2))
    outline = [[round(float(x), 4), round(float(y), 4)] for x, y in
               pts[[10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
                    172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109], :2] / np.array([bgr.shape[1], bgr.shape[0]])]
    return dict(face_shape=ranked[0], shape_probabilities=probs, confidence=confidence,
                uncertain=confidence < .4 or probs[ranked[0]] - probs[ranked[1]] < .08,
                measurements=measurements, hair=hair, warnings=warnings, _outline=outline)
