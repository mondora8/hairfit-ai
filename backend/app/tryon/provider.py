"""Image-editing model clients. Keys stay on the server; errors are mapped to a small set of safe codes."""
import base64

import httpx

from ..config import settings


class ProviderError(Exception):
    def __init__(self, code: str, message: str, retry=False):
        super().__init__(message)
        self.code, self.message, self.retry = code, message, retry


def _raise_for(r: httpx.Response):
    if r.status_code < 400:
        return
    body = r.text[:2000].lower()
    if r.status_code in (401, 403):
        raise ProviderError("provider_config", "Try-on isn't set up correctly on our side. Please try later.")
    if r.status_code == 402 or "insufficient" in body or "billing" in body:
        raise ProviderError("provider_credit", "Try-on is unavailable right now. Please try later.")
    if r.status_code == 429:
        raise ProviderError("busy", "The image service is busy. Try again in a minute.", retry=True)
    if any(w in body for w in ("safety", "moderation", "content_policy", "blocked")):
        raise ProviderError("refused", "The image service declined this photo. Try a different, plain portrait.")
    if r.status_code >= 500:
        raise ProviderError("provider_down", "The image service had a problem. Try again shortly.", retry=True)
    raise ProviderError("provider_rejected", "The image service couldn't process this request.")


class OpenAICompatible:
    """POST /images/edits. Works with Vercel AI Gateway, OpenAI and compatible hosts."""

    def __init__(self, transport=None):
        s = settings()
        self.http = httpx.Client(timeout=s.tryon_timeout_s, transport=transport)

    def edit(self, jpeg: bytes, prompt: str) -> bytes:
        s = settings()
        r = self.http.post(s.tryon_base_url.rstrip("/") + "/images/edits", headers={"Authorization": f"Bearer {s.tryon_api_key}"},
                           data={"model": s.tryon_model, "prompt": prompt}, files={"image": ("photo.jpg", jpeg, "image/jpeg")})
        _raise_for(r)
        try:
            return base64.b64decode(r.json()["data"][0]["b64_json"])
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderError("no_image", "The image service returned no picture. Try again.", retry=True)


class Gemini:
    """Direct Gemini API generateContent."""

    def __init__(self, transport=None):
        self.http = httpx.Client(timeout=settings().tryon_timeout_s, transport=transport)

    def edit(self, jpeg: bytes, prompt: str) -> bytes:
        s = settings()
        model = s.tryon_model.removeprefix("google/")
        r = self.http.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                           headers={"x-goog-api-key": s.tryon_api_key}, json={
                "contents": [{"role": "user", "parts": [
                    {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}}, {"text": prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}})
        _raise_for(r)
        body = r.json()
        for c in body.get("candidates", []):
            for p in (c.get("content") or {}).get("parts", []):
                d = p.get("inlineData") or p.get("inline_data")
                if d:
                    return base64.b64decode(d["data"])
        if body.get("promptFeedback", {}).get("blockReason") or any("SAFETY" in str(c.get("finishReason")) for c in body.get("candidates", [])):
            raise ProviderError("refused", "The image service declined this photo. Try a different, plain portrait.")
        raise ProviderError("no_image", "The image service returned no picture. Try again.", retry=True)


_client = None


def client():
    global _client
    if _client is None:
        s = settings()
        if not s.tryon_ready:
            raise ProviderError("not_configured", "Try-on isn't switched on for this site yet.")
        kinds = {"gemini": Gemini, "openai_compatible": OpenAICompatible}
        if s.tryon_provider not in kinds:
            raise ProviderError("provider_config", "Try-on isn't set up correctly on our side. Please try later.")
        _client = kinds[s.tryon_provider]()
    return _client
