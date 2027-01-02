"""Tests for Lal Kitab debt detection (Stage 0).

Validation is against the book's own table (Goswami Ch.6, pp.132-135) -- Lal
Kitab has no numerical oracle. Hardest cases: the 4 reference charts (real
placements), one synthetic positive per non-father debt, the father-indicator
deferral, and fail-soft on a malformed chart.
"""
from __future__ import annotations

from agent.calculations.lal_kitab.debts import detect_debts

# Whole-sign house placements from the oracle fixtures.
SULABH = {"Saturn": 1, "Mars": 2, "Rahu": 3, "Sun": 4, "Mercury": 4,
          "Jupiter": 5, "Venus": 6, "Ketu": 9, "Moon": 12}


def _base():
    # a placement that fires NO rule, to drop one trigger into per-test.
    return {"Sun": 1, "Moon": 2, "Mars": 3, "Mercury": 7, "Jupiter": 9,
            "Venus": 10, "Saturn": 12, "Rahu": 11, "Ketu": 8}


def test_sulabh_has_no_main_table_debt():
    out = detect_debts(SULABH)
    assert out["debts"] == []
    assert out["father_debt_indicator"] is False
    assert out["errors"] == []


def test_each_non_father_debt_fires_on_its_own_trigger():
    cases = [
        ({"Sun": 5, "Venus": 5}, "Personal Debt"),
        ({"Moon": 4, "Ketu": 4}, "Debt to Mother"),
        ({"Venus": 7, "Sun": 7}, "Debt to Wife"),
        ({"Mars": 8, "Ketu": 8}, "Debt to Relations"),
        ({"Mercury": 6, "Moon": 6}, "Debt to Daughter/Sister"),
        ({"Saturn": 10, "Mars": 10}, "Atrocious Debt"),
        ({"Rahu": 12, "Venus": 12}, "Debt to the Unborn"),
        ({"Ketu": 6, "Moon": 6}, "Debt to Gods/Nature"),
    ]
    for overlay, expected in cases:
        chart = _base()
        chart.update(overlay)
        names = [d["debt"] for d in detect_debts(chart)["debts"]]
        assert expected in names, f"{expected} not fired by {overlay}; got {names}"


def test_enemy_must_be_conjunct_not_merely_in_trigger_house_elsewhere():
    # Moon in 4 but Ketu NOT in 4 -> no Debt to Mother.
    chart = _base(); chart.update({"Moon": 4, "Ketu": 8})
    assert detect_debts(chart)["debts"] == []


def test_father_debt_is_deferred_to_an_indicator_never_a_verdict():
    chart = _base(); chart.update({"Jupiter": 5, "Mercury": 5})
    out = detect_debts(chart)
    assert out["father_debt_indicator"] is True
    assert all("Father" not in d["debt"] for d in out["debts"])


def test_sun_personal_debt_fires_with_verified_enemy_set():
    # Book-check RESOLVED S201: the Sun/Personal-Debt enemy set {Venus, Rahu,
    # Ketu} in H5 was verified against the book (corroborated by the p.136
    # Second-Degree Father table), so the `_ocr_check` flag is cleared (False).
    chart = _base(); chart.update({"Sun": 5, "Venus": 5})
    personal = [d for d in detect_debts(chart)["debts"]
                if d["debt"] == "Personal Debt"]
    assert personal and "Venus" in personal[0]["enemy_planets"]
    assert personal[0]["ocr_check"] is False


def test_fail_soft_on_missing_planets():
    out = detect_debts({"Moon": 4, "Ketu": 4})
    assert any(d["debt"] == "Debt to Mother" for d in out["debts"])
    assert out["errors"]  # the absent planets are recorded, not raised
