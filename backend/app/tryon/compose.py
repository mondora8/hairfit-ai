"""Prepare the crop sent to the model, then check and merge what comes back.

Image models drift: they nudge the head, relight skin, soften features. So the model's picture is never shown
as is. It is aligned to the original by facial landmarks, rejected if the face changed or the hair didn't, and only
its hair region is blended in. Eyes, nose, mouth, clothes and far background stay the user's own pixels.
"""
import cv2
import numpy as np

from .. import vision
from ..vision import FACE_SKIN, HAIR

STABLE = [33, 133, 362, 263, 1, 4, 98, 327, 168, 61, 291, 199, 152, 70, 300]  # eyes, nose, mouth corners, chin, brows
SIDE = 1024
MAX_DRIFT = .045      # landmark error after alignment, in eye distances
MIN_HAIR_CHANGE = 7.0  # mean Lab difference in the hair region


class QualityError(Exception):
    def __init__(self, code, message, metrics=None):
        super().__init__(message)
        self.code, self.message, self.metrics = code, message, metrics or {}


def crop_box(bgr) -> tuple[int, int, int]:
    f = vision.faces(bgr)
    if not f:
        raise QualityError("no_face", "We couldn't find your face in the photo.")
    p = f[0]["pts"]
    ck = np.linalg.norm(p[234, :2] - p[454, :2])
    h, w = bgr.shape[:2]
    side = int(min(3.3 * ck, w, h))
    cx, cy = p[[234, 454], 0].mean(), p[10, 1] + .35 * ck  # leaves room above for tall styles
    return int(np.clip(cx - side / 2, 0, w - side)), int(np.clip(cy - side / 2, 0, h - side)), side


def prepare(bgr):
    x, y, s = crop_box(bgr)
    crop = bgr[y:y + s, x:x + s]
    return cv2.resize(crop, (SIDE, SIDE), interpolation=cv2.INTER_AREA if s > SIDE else cv2.INTER_CUBIC), (x, y, s)


def _soft_hair(img):
    return vision.segment(img)[:, :, [HAIR, FACE_SKIN]]


def merge(sent: np.ndarray, generated: np.ndarray) -> tuple[np.ndarray, dict]:
    fo, fg = vision.faces(sent), vision.faces(generated)
    if not fo:
        raise QualityError("no_face", "We couldn't find your face in the photo.")
    if not fg:
        raise QualityError("face_lost", "The preview didn't keep your face, so we discarded it.")
    po, pg = fo[0]["pts"][:, :2], fg[0]["pts"][:, :2]
    m, _ = cv2.estimateAffinePartial2D(pg[STABLE].astype(np.float32), po[STABLE].astype(np.float32), method=cv2.LMEDS)
    if m is None:
        raise QualityError("face_changed", "The preview changed your face too much, so we discarded it.")
    eye = np.linalg.norm(po[33] - po[263])
    fitted = pg[STABLE] @ m[:, :2].T + m[:, 2]
    drift = float(np.sqrt(np.mean(np.sum((fitted - po[STABLE]) ** 2, 1))) / eye)
    if drift > MAX_DRIFT:
        raise QualityError("face_changed", "The preview changed your face too much, so we discarded it.", dict(drift=round(drift, 3)))

    h, w = sent.shape[:2]
    gen = cv2.warpAffine(generated, m, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    valid = cv2.warpAffine(np.ones(generated.shape[:2], np.float32), m, (w, h))
    so, sg = _soft_hair(sent), _soft_hair(gen)

    # match overall colour using skin both pictures share
    lo, lg = (cv2.cvtColor(a, cv2.COLOR_BGR2LAB).astype(np.float32) for a in (sent, gen))
    skin = (so[:, :, 1] > .8) & (sg[:, :, 1] > .8)
    if skin.sum() > 500:
        lg += np.clip(np.median(lo[skin], 0) - np.median(lg[skin], 0), -14, 14)
        gen = cv2.cvtColor(np.clip(lg, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)

    hair = np.maximum(so[:, :, 0], sg[:, :, 0])
    region = (hair > .35).astype(np.uint8)
    ck = np.linalg.norm(po[234] - po[454])
    k = max(3, int(ck * .09)) | 1
    region = cv2.dilate(region, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    # scalp between the brows and crown is always allowed to change (new hairline, faded temples)
    scalp = np.zeros((h, w), np.uint8)
    top = po[10] - (po[152] - po[10]) * .18
    cv2.ellipse(scalp, (tuple(map(float, (po[[234, 454]].mean(0) + top) / 2)), (float(ck * 1.12), float(np.linalg.norm(top - po[1]) * 1.1)),
                        float(np.degrees(np.arctan2(*(po[454] - po[234])[::-1])))), 1, -1)
    region |= scalp
    # protected: brows down to chin, inside the cheek line
    core = np.zeros((h, w), np.uint8)
    ids = [70, 63, 105, 66, 107, 336, 296, 334, 293, 300, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
           172, 58, 132, 93, 234, 127]
    c = po[ids].mean(0)
    poly = c + (po[ids] - c) * .95
    cv2.fillPoly(core, [poly.astype(np.int32)], 1)
    keep = core.astype(np.float32) * (1 - so[:, :, 0])  # hair that fell over the face may be removed
    keep = keep * (1 - sg[:, :, 0] * (sg[:, :, 0] > .6))  # and a new fringe may cover it
    alpha = region.astype(np.float32) * (1 - keep) * (valid > .99)
    sig = max(2.0, ck * .022)
    alpha = np.clip(cv2.GaussianBlur(alpha, (0, 0), sig), 0, 1)

    zone = (hair > .5)
    change = float(np.abs(lo - lg).mean(2)[zone].mean()) if zone.sum() > 500 else 0.0
    inter = float((np.minimum(so[:, :, 0], sg[:, :, 0]) > .5).sum() / max(1, zone.sum()))
    metrics = dict(drift=round(drift, 3), hair_change=round(change, 1), hair_overlap=round(inter, 2))
    if change < MIN_HAIR_CHANGE and inter > .93:
        raise QualityError("unchanged", "The preview looked almost the same as your photo, so we discarded it.", metrics)

    out = sent * (1 - alpha[..., None]) + gen * alpha[..., None]
    return np.clip(out, 0, 255).astype(np.uint8), metrics


def finish(photo: np.ndarray, merged: np.ndarray, box) -> np.ndarray:
    """Put the edited square back into the full photo."""
    x, y, s = box
    patch = cv2.resize(merged, (s, s), interpolation=cv2.INTER_AREA if s < SIDE else cv2.INTER_CUBIC).astype(np.float32)
    a = np.ones((s, s), np.float32)
    f = max(2, s // 40)
    h, w = photo.shape[:2]
    ramp = np.linspace(0, 1, f)
    # feather only edges that lie inside the photo
    if x > 0: a[:, :f] *= ramp
    if x + s < w: a[:, -f:] *= ramp[::-1]
    if y > 0: a[:f] *= ramp[:, None]
    if y + s < h: a[-f:] *= ramp[::-1][:, None]
    out = photo.copy()
    roi = photo[y:y + s, x:x + s].astype(np.float32)
    out[y:y + s, x:x + s] = np.clip(roi * (1 - a[..., None]) + patch * a[..., None], 0, 255).astype(np.uint8)
    return out
