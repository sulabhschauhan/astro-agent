"""Tests for agent.astro.marriage_facts (Guna Milan restate). Offline."""
from __future__ import annotations

import json

import pytest

from agent.astro.friend_compatibility import _koota_natal_info_from_chart
from agent.astro.marriage_facts import (
    build_marriage_compatibility,
    render_marriage_compatibility,
)
from agent.calculations.compatibility.ashtakoot import (
    compute_ashtakoot_compatibility,
)
from agent.chart_calculator import calculate_chart

_VERDICT_WORDS = ("incompatible", "don't marry", "do not marry", "doomed",
                  "unfit", "bad match", "inauspicious")


@pytest.fixture(scope="module")
def charts():
    a = calculate_chart("A", "1990-01-01", "10:00", "Delhi, India")
    b = calculate_chart("B", "1992-05-05", "14:30", "Calcutta, India")
    return a, b


def test_restates_ashtakoot_exactly(charts):
    a, b = charts
    f = build_marriage_compatibility(a, b)
    ref = compute_ashtakoot_compatibility(
        _koota_natal_info_from_chart(a), _koota_natal_info_from_chart(b))
    assert f["total_score"] == ref.total_score and f["max_score"] == 36
    assert f["doshas"] == ref.doshas
    assert {k["koota"]: k["score"] for k in f["kootas"]} == {
        n: r.score for n, r in ref.kootas.items()}
    assert len(f["kootas"]) == 8 and "mangal" in f


def test_role_swaps_boy_girl_slot(charts):
    a, b = charts
    bride = build_marriage_compatibility(a, b, a_role="bride")
    ref = compute_ashtakoot_compatibility(
        _koota_natal_info_from_chart(b), _koota_natal_info_from_chart(a))
    assert bride["total_score"] == ref.total_score
    with pytest.raises(ValueError):
        build_marriage_compatibility(a, b, a_role="x")


def test_deterministic(charts):
    a, b = charts
    v1 = render_marriage_compatibility(build_marriage_compatibility(a, b))
    v2 = render_marriage_compatibility(build_marriage_compatibility(a, b))
    assert v1 == v2


def test_non_fatalistic_framing(charts):
    v = render_marriage_compatibility(build_marriage_compatibility(*charts))
    assert "/ 36" in v["headline"]
    assert "not a verdict" in v["caveats"][0]
    text = json.dumps(v).lower()
    assert not any(w in text for w in _VERDICT_WORDS)
    assert any("mindful" in m["line"] for m in v["mindful_areas"])
    assert all("(" in k["label"] for k in v["kootas"])  # every koota glossed


def test_uncertain_time_caveat(charts):
    f = build_marriage_compatibility(*charts, b_time_confident=False)
    v = render_marriage_compatibility(f)
    assert any("birth time is uncertain" in c for c in v["caveats"])


def _mangal_facts(a_status, b_status, mutual):
    """Minimal facts dict for render-only tests of the Mangal framing."""
    def mv(st):
        return {"status": st, "line": "L", "has_dosha": st != "clear",
                "is_cancelled": st == "softened"}
    return {
        "total_score": 18, "max_score": 36, "band": "Marginal match",
        "kootas": [], "doshas": [],
        "mangal": {"a": mv(a_status), "b": mv(b_status), "mutual": mutual},
        "people": {"a": {"name": "A", "time_confident": True},
                   "b": {"name": "B", "time_confident": True}},
    }


def test_mangal_explainer_present_when_relevant_absent_otherwise():
    # explainer (the plain-language "what Manglik means") shows iff >=1 partner has it
    v_has = render_marriage_compatibility(_mangal_facts("present", "clear", False))
    assert v_has["mangal_explainer"] and "Manglik" in v_has["mangal_explainer"]
    assert "never a barrier" in v_has["mangal_explainer"].lower()
    v_none = render_marriage_compatibility(_mangal_facts("clear", "clear", False))
    assert v_none["mangal_explainer"] is None


def test_mutual_manglik_reframed_no_contradiction():
    # both Manglik, neither individually cancelled -> mutual offset. The per-person
    # lines must NOT still say "mindful"/"barrier" while the note says it's resolved.
    v = render_marriage_compatibility(_mangal_facts("present", "present", True))
    assert v["mangal_note"] and "offsetting" in v["mangal_note"]
    assert all(m["status"] == "offset" for m in v["mangal"])
    assert all("so does your partner" in m["line"] for m in v["mangal"])
    text = " ".join(m["line"] for m in v["mangal"]).lower()
    assert "mindful" not in text and "barrier" not in text


def test_each_koota_surfaces_its_specific_pairing(charts):
    """The per-pairing categories the engine computes (e.g. Vashya Keeta x
    Manava) must reach the fact block -- the data the interpreter needs to
    describe WHAT the match is, not just the score. Previously discarded."""
    a, b = charts
    f = build_marriage_compatibility(a, b)
    by = {k["koota"]: k for k in f["kootas"]}
    # every koota carries a pairing with both partners' category resolved
    for key in ("Varna", "Vashya", "Tara", "Yoni", "GrahaMaitri", "Gana",
                "Bhakoot", "Nadi"):
        p = by[key].get("pairing")
        assert p and p.get("boy") is not None and p.get("girl") is not None, key
    # the pairing is role-directional: swapping the role swaps groom/bride
    bride = build_marriage_compatibility(a, b, a_role="bride")
    by_bride = {k["koota"]: k for k in bride["kootas"]}
    assert by["Vashya"]["pairing"]["boy"] == by_bride["Vashya"]["pairing"]["girl"]
