import json

import numpy as np
import pytest

from app.analysis import BASE, PROTOTYPES, shape_probabilities
from app.catalogue_build import SHAPES, STYLES, TEXTURES
from app.config import ROOT
from app.recommend import recommend

ROWS = [dict(slug=s["slug"], name=s["name"], metadata=s) for s in STYLES]


def person(shape, texture, length="medium", hairline="even", **rel):
    ratios = {k: m + PROTOTYPES[shape][i] * s for i, (k, (m, s)) in enumerate(BASE.items())}
    return dict(face_shape=shape, shape_probabilities=shape_probabilities(ratios),
                measurements=dict(relative={k: PROTOTYPES[shape][i] for i, k in enumerate(BASE)} | rel),
                hair=dict(texture=texture, texture_confidence=.6, top_mm=None, hairline=dict(shape=hairline))), dict(texture=texture, length=length)


def top(shape, texture, prefs=(), **k):
    a, c = person(shape, texture, **k)
    return recommend(ROWS, a, c, set(prefs))["top"]


@pytest.mark.parametrize("shape", SHAPES)
def test_each_prototype_maps_to_its_shape(shape):
    ratios = {k: m + PROTOTYPES[shape][i] * s for i, (k, (m, s)) in enumerate(BASE.items())}
    p = shape_probabilities(ratios)
    assert max(p, key=p.get) == shape and abs(sum(p.values()) - 1) < .01


@pytest.mark.parametrize("shape", SHAPES)
@pytest.mark.parametrize("texture", TEXTURES)
def test_five_feasible_ranked_results(shape, texture):
    r = top(shape, texture)
    assert len(r) == 5 and [x["rank"] for x in r] == [1, 2, 3, 4, 5]
    assert all(a["score"] >= b["score"] for a, b in zip(r, r[1:]))
    by = {s["slug"]: s for s in STYLES}
    for x in r:
        assert by[x["slug"]]["textures"][texture] >= .5, x["slug"]
        assert x["explanation"] and 0 < x["score"] <= 100


@pytest.mark.parametrize("shape", SHAPES)
def test_explanations_are_specific(shape):
    r = top(shape, "wavy")
    assert len({x["explanation"] for x in r}) >= 4
    assert any("measures" in x["explanation"] for x in r) or shape == "oval"


def test_results_depend_on_the_person():
    assert {x["slug"] for x in top("round", "straight")} != {x["slug"] for x in top("oblong", "straight")}
    assert not {x["slug"] for x in top("oval", "straight")} & {"short-afro", "360-waves", "cornrows", "sponge-twists"}
    assert {x["slug"] for x in top("oval", "coily")} & {"short-afro", "afro-taper", "360-waves", "sponge-twists", "twists"}


def test_tall_styles_go_to_wide_faces_not_long_ones():
    s = lambda shape: recommend(ROWS, *person(shape, "straight", length="long"), set())["all"]["pompadour"]
    assert s("round") > s("oblong") + 15


def test_length_is_a_real_limit():
    assert "pompadour" not in {x["slug"] for x in top("round", "straight", length="very_short")}
    a, c = person("round", "straight", length="short")
    b = c | {"length": "long"}
    assert recommend(ROWS, a, b, set())["all"]["pompadour"] > recommend(ROWS, a, c, set())["all"]["pompadour"]


def test_receding_hairline_prefers_forgiving_cuts():
    a, c = person("oval", "straight", length="long")
    full, rec = (recommend(ROWS, a, c | {"hairline": h}, set())["all"] for h in ("full", "receding"))
    assert full["pompadour"] - rec["pompadour"] > full["caesar-cut"] - rec["caesar-cut"] + 2


def test_preferences_move_the_ranking():
    n = lambda p: sum("low-maintenance" in ROWS[[r["slug"] for r in ROWS].index(x["slug"])]["metadata"]["tags"] for x in top("oval", "wavy", p))
    assert n(["low-maintenance"]) > n([]) or n(["low-maintenance"]) == 5


def test_catalogue_is_complete_and_built():
    assert len(STYLES) == 34 and len({s["slug"] for s in STYLES}) == 34
    assert json.loads((ROOT / "data/hairstyles.json").read_text()) == STYLES
    for s in STYLES:
        assert s["barber_instructions"] and s["prompt"] and s["hairline_note"] and s["top_mm"][0] <= s["top_mm"][1]
