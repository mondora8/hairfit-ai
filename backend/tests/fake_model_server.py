"""A free stand-in for the image model, for browser tests and UI work. It only repaints hair: it is not a real try-on.
Run:  python -m tests.fake_model_server   then start the backend with TRYON_BASE_URL=http://localhost:8099/v1"""
import base64
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

from app import vision

from .conftest import FIX


def write_webcam_feed():
    """Chromium's fake camera plays this file: the local test portrait, padded to a landscape frame."""
    im = cv2.imread(str(FIX / "portrait.jpg"))
    if im is None:
        raise SystemExit('Add backend/tests/fixtures/portrait.jpg first. See README, "Tests".')
    h, w = im.shape[:2]
    k = 720 / h
    im = cv2.resize(im, (min(960, int(w * k)), 720))
    pad = 960 - im.shape[1]
    im = cv2.copyMakeBorder(im, 0, 0, pad // 2, pad - pad // 2, cv2.BORDER_REPLICATE)
    out = FIX.parents[2] / "frontend" / "e2e" / ".camera.mjpeg"
    out.write_bytes(cv2.imencode(".jpg", im)[1].tobytes() * 4)


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["content-length"]))
        time.sleep(1.5)
        if b"High Fade" in body or b"a high fade" in body:  # lets tests see a failure
            self.send_response(503); self.end_headers(); return
        im = cv2.imdecode(np.frombuffer(body[body.index(b"\xff\xd8\xff"):], np.uint8), 1)
        hair = vision.segment(im)[:, :, 1:2]
        out = (im * (1 - hair) + np.array([40, 90, 190]) * hair).astype(np.uint8)
        data = b'{"data":[{"b64_json":"' + base64.b64encode(cv2.imencode(".png", out)[1]) + b'"}]}'
        self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(data)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    write_webcam_feed()
    ThreadingHTTPServer(("127.0.0.1", 8099), H).serve_forever()
