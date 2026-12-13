"""Tier 2 Phase A: transit_facts exposes every graha per antardasha (plumbing only)."""
from __future__ import annotations

from agent.astro.transit_facts import build_transit_facts
from tests.astro.test_transit_facts import _min_chart, _min_facts

GRAHAS = {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"}
OLD_KEYS = {"saturn_sign", "saturn_house_from_lagna", "saturn_house_from_moon",
            "saturn_retrograde", "sade_sati_phase", "jupiter_sign",
            "jupiter_house_from_lagna", "jupiter_retrograde"}


def test_all_bodies_present_and_valid():
    out = build_transit_facts(_min_chart(), _min_facts())
    assert out["periods"]
    for entry in out["periods"].values():
        assert OLD_KEYS <= set(entry)
        bodies = entry["all_bodies"]
        assert set(bodies) == GRAHAS
        for b in bodies.values():
            assert isinstance(b["house_from_lagna"], int) and 1 <= b["house_from_lagna"] <= 12
            assert isinstance(b["house_from_moon"], int) and 1 <= b["house_from_moon"] <= 12
            assert isinstance(b["nakshatra"], int) and 1 <= b["nakshatra"] <= 27
        assert bodies["Saturn"]["house_from_lagna"] == entry["saturn_house_from_lagna"]
