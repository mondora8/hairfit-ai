"""Thin wrapper around the two MediaPipe models: 478-point face landmarks and 6-class person segmentation."""
import threading

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from .config import ROOT

HAIR, BODY_SKIN, FACE_SKIN, CLOTHES, OTHER = 1, 2, 3, 4, 5
_lock = threading.Lock()  # detectors are not thread-safe
_models = None


def _load():
    global _models
    if _models is None:
        m = ROOT / "models"
        _models = (
            vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(m / "face_landmarker.task")), num_faces=3,
                output_facial_transformation_matrixes=True, output_face_blendshapes=True)),
            vision.ImageSegmenter.create_from_options(vision.ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_path=str(m / "selfie_multiclass_256x256.tflite")),
                output_category_mask=False, output_confidence_masks=True)),
        )
    return _models


def _img(bgr):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))


def faces(bgr) -> list[dict]:
    """Faces largest first. `pts` is Nx3 in pixels (y down, z away from the camera)."""
    h, w = bgr.shape[:2]
    with _lock:
        r = _load()[0].detect(_img(bgr))
    out = []
    for i, lm in enumerate(r.face_landmarks):
        pts = np.array([[p.x * w, p.y * h, p.z * w] for p in lm])
        rot = np.array(r.facial_transformation_matrixes[i])[:3, :3]
        rot = rot / np.linalg.norm(rot[:, 0])
        out.append(dict(pts=pts, rot=rot, blend={b.category_name: b.score for b in r.face_blendshapes[i]},
                        size=float(np.ptp(pts[:, 0]) * np.ptp(pts[:, 1]))))
    return sorted(out, key=lambda f: -f["size"])


def segment(bgr) -> np.ndarray:
    """HxWx6 class confidences."""
    with _lock:
        r = _load()[1].segment(_img(bgr))
        return np.dstack([np.squeeze(m.numpy_view()).copy() for m in r.confidence_masks])
