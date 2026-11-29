"""Lal Kitab house-dignity tests. Anchors sourced to the book + AstroSage/astrobix
tables (Mars exalt H10 corrected). No oracle -> validate vs these fixed anchors."""
from __future__ import annotations
from agent.calculations.lal_kitab.dignity import (
    house_dignity, chart_dignities, _EXALT, _DEBIL)

SULABH = {"Saturn": 1, "Mars": 2, "Rahu": 3, "Sun": 4, "Mercury": 4,
          "Jupiter": 5, "Venus": 6, "Ketu": 9, "Moon": 12}


def test_exalt_debil_anchors():
    cases = [("Mars", 10, "exalted"), ("Mars", 4, "debilitated"),
             ("Sun", 1, "exalted"), ("Sun", 7, "debilitated"),
             ("Saturn", 7, "exalted"), ("Saturn", 1, "debilitated"),
             ("Venus", 12, "exalted"), ("Venus", 6, "debilitated"),
             ("Jupiter", 4, "exalted"), ("Jupiter", 10, "debilitated"),
             ("Moon", 2, "exalted"), ("Moon", 8, "debilitated"),
             ("Mercury", 6, "exalted"), ("Mercury", 12, "debilitated"),
             ("Rahu", 3, "exalted"), ("Rahu", 6, "exalted"),
             ("Rahu", 9, "debilitated"), ("Rahu", 12, "debilitated"),
             ("Ketu", 9, "exalted"), ("Ketu", 6, "debilitated")]
    for p, h, want in cases:
        assert house_dignity(p, h) == want, f"{p} H{h}: {house_dignity(p,h)} != {want}"


def test_debilitation_is_seventh_from_exaltation():
    for p in _EXALT:
        for e in _EXALT[p]:
            assert ((e + 5) % 12 + 1) in _DEBIL[p]


def test_neutral_houses_return_neutral():
    assert house_dignity("Sun", 5) == "neutral"
    assert house_dignity("Mars", 2) == "neutral"


def test_sulabh_chart_dignities():
    d = chart_dignities(SULABH)["dignities"]
    assert d["Saturn"] == "debilitated" and d["Venus"] == "debilitated"
    assert d["Rahu"] == "exalted" and d["Ketu"] == "exalted"
    assert d["Sun"] == "neutral" and d["Moon"] == "neutral"


def test_fail_soft_on_missing():
    out = chart_dignities({"Sun": 1})
    assert out["dignities"]["Sun"] == "exalted"
    assert out["errors"]  # the other 8 recorded, not raised
