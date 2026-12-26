import io

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import settings
from .security import err

Image.MAX_IMAGE_PIXELS = 50_000_000
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MAX_SIDE = 2048
MIN_SIDE = 400


def load_upload(data: bytes) -> bytes:
    """Validate by decoding (not by file name), apply rotation, drop all metadata and re-encode as JPEG."""
    if len(data) > settings().max_upload_mb * 1024 * 1024:
        raise err(413, "too_large", f"That photo is over {settings().max_upload_mb} MB. Choose a smaller one.")
    try:
        im = Image.open(io.BytesIO(data), formats=list(FORMATS))
        if im.width * im.height > Image.MAX_IMAGE_PIXELS:
            raise err(413, "too_large", "That photo has too many pixels. Choose a smaller one.")
        im = ImageOps.exif_transpose(im)
        im.load()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise err(415, "bad_image", "We couldn't read that file. Use a JPEG, PNG or WebP photo.")
    if min(im.size) < MIN_SIDE:
        raise err(422, "too_small", f"That photo is too small. It needs to be at least {MIN_SIDE} pixels on each side.")
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGBA", im.size, "white")
        im = Image.alpha_composite(bg, im)
    im = im.convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
    return encode(np.asarray(im)[:, :, ::-1], 93)


def decode(data: bytes) -> np.ndarray:
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if im is None:
        raise ValueError("undecodable image")
    return im


def encode(bgr: np.ndarray, quality=92) -> bytes:
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("could not encode image")
    return buf.tobytes()
