# HAIRFIT AI

Take a selfie, see which men's haircuts suit your face and hair, and preview them on your own photo.

| Part | What it is |
|---|---|
| `frontend/` | Next.js, React, TypeScript, Tailwind CSS |
| `backend/` | FastAPI: photo handling, MediaPipe analysis, recommendation engine, try-on jobs, barber cards |
| `supabase/migrations/` | Postgres schema. The backend applies it at start-up |
| `tools/` | Generators for the catalogue illustrations |
| `docs/` | [Deployment](docs/DEPLOY.md), [analysis and scoring](docs/ANALYSIS.md), [API](docs/API.md) |

## Run it locally

You need Node 20.9+, Python 3.12 and Postgres 15+. On Linux, MediaPipe also needs `libegl1 libgles2 libgl1`.

```bash
createdb -h localhost -U postgres hairfit
cd backend
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/uvicorn app.main:app --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. Accounts and image storage are local in this mode, so no outside service is needed.
Analysis, rankings, catalogue, favourites and barber cards all work. **Try-on previews need an image model key** (below);
without one the app says previews are off. It never shows a fake one.

## Turn on previews

Set these in `backend/.env` and restart. Any one of:

| Service | Settings |
|---|---|
| Vercel AI Gateway (default) | `TRYON_PROVIDER=openai_compatible`, `TRYON_API_KEY=<gateway key>` |
| OpenAI | as above, plus `TRYON_BASE_URL=https://api.openai.com/v1`, `TRYON_MODEL=gpt-image-2` |
| Gemini API | `TRYON_PROVIDER=gemini`, `TRYON_API_KEY=<key>`, `TRYON_MODEL=gemini-3.1-flash-image` |

Always set `TRYON_PROVIDER_LABEL` to match. People see that name when they agree to send their photo.

**Cost.** On 26 December 2026 the gateway listed `google/gemini-3.1-flash-image` at $0.067 per 1K image. A preview uses one
image, or two when the first fails the quality checks. With the default ceiling of 300 previews a day the most you can
spend is 300 × 2 × $0.067 = about $40 a day. Change it with `GLOBAL_TRYONS_PER_DAY`.

## How a preview is made

1. A square crop around the head goes to the model with instructions built from the haircut's own lengths and fade.
2. The result is lined up with the original using facial landmarks.
3. It is thrown away if the face moved or changed shape, or the hair barely changed. One retry follows.
4. Only the hair region is blended into the photo. Eyes, nose, mouth, clothes and distant background stay the user's own pixels.

## Tests

No photo of a person ships with this repository. Save a front-facing portrait you may use (yourself, or an AI-generated face) as
`backend/tests/fixtures/portrait.jpg`. Git ignores it. Use a baseline JPEG at least 800 pixels wide, with short or medium hair and a
visible hairline. Without it the backend's photo tests are skipped, including in CI, and the browser tests won't start.

```bash
createdb -h localhost -U postgres hairfit_test
cd backend && .venv/bin/python -m pytest
```

The browser tests run the whole journey on a phone and a desktop size, using a free stand-in for the image model.
Start these in separate terminals, then run the tests:

```bash
cd backend && .venv/bin/python -m tests.fake_model_server
```

```bash
cd backend && TRYON_PROVIDER=openai_compatible TRYON_API_KEY=x TRYON_BASE_URL=http://127.0.0.1:8099/v1 TRYON_PROVIDER_LABEL="Test model" GUEST_TRYONS_PER_DAY=20 .venv/bin/uvicorn app.main:app --port 8000
```

```bash
cd frontend && npm run build && npm start
```

```bash
cd frontend && npx playwright install chromium && npm run e2e
```

## Known limits

- Face shape comes from one front photo. The shape model was tuned on a small set of portraits, not a labelled dataset.
- Curl estimation from a photo is weak, so the app asks people to confirm texture and length.
- Style fit numbers in `backend/app/catalogue_build.py` are editorial. Have a barber review them.
- Catalogue pictures are illustrations. To use photographs you have rights to, see [docs/ANALYSIS.md](docs/ANALYSIS.md#catalogue-pictures).
- The privacy notice and terms are drafts. Have a lawyer review them, particularly for biometric-data laws such as GDPR and Illinois BIPA.
