# Analysis and scoring

## From photo to face shape (`backend/app/analysis.py`)

MediaPipe Face Landmarker gives 478 points and head pose. Points are rotated back to face-on, then reduced to five ratios:
length, forehead, jaw and chin width, each divided by cheekbone width, plus jaw angle. Each ratio becomes "how many spreads
from average" and is compared with a prototype for each shape. The result is a probability for all seven shapes.

`BASE` holds the averages. They come from 13 faces in 10 openly distributed sample images, mostly women, so treat them as a
starting point. For better accuracy, collect measurements from consenting men (ratios only, no photos) and update `BASE`.

Confidence is the top probability, reduced for turned heads, blur, darkness, smiles and covered faces, and never reaches 100%.
Under 40%, or when two shapes are close, the app says it is unsure and offers to let the person choose.

## Hair

A 6-class segmentation model separates hair, face skin, body skin, clothes and accessories. From the hair area we read
visible length, side volume, coverage and hairline. A hat or fringe means "can't see", not a guess. Curl comes from how
consistently strands run in one direction. It is capped at 60% confidence.

Raw landmarks are never stored. The outline shown on the photo is sent once to the browser.

## Scoring (`backend/app/recommend.py`)

| Part | Weight | Meaning |
|---|---|---|
| Face shape | 30 | Style's fit for each shape, weighted by the shape probabilities |
| Hair texture | 25 | Style's fit for the person's texture |
| Proportions | 20 | Style's height, width and fringe against a target computed from the person's ratios |
| Current length | 10 | Falls with the months of growth still needed |
| Hairline | 7 | Matters more when recession is visible or reported |
| Preferences | 8 + 4 each | Only when some are chosen |

The weighted average is then multiplied down when texture or length makes the cut impractical. Near-identical cuts don't fill
several of the five places. Explanations are written from the same values.

## Catalogue

Edit `backend/app/catalogue_build.py`, then:

```bash
cd backend && .venv/bin/python -m app.catalogue_build
```

`audience` is `men` for every style. A later phase can add styles with another audience without changing the schema. The API
currently returns only `men`.

### Catalogue pictures

The illustrations are drawn from each style's data by `tools/illustrate.mjs` and converted by `tools/pack_images.py`. To use a
photograph instead, put `<slug>.jpg` in both `frontend/public/styles/` and `backend/assets/styles/`, and list it in
`backend/data/reference_photos.json`:

```json
{ "buzz-cut": { "file": "/styles/buzz-cut.jpg", "credit": { "author": "Name", "license": "CC BY 4.0", "url": "https://…" } } }
```

The site then labels it as a photo and shows the credit.
