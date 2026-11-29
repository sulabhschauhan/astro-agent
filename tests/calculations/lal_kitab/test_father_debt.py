"""Lal Kitab Debt-to-Father tests (first/second degree + dignity confirm).
Book Ch.6 pp.136-137. No oracle -> validate vs the book's rule structure."""
from __future__ import annotations
from agent.calculations.lal_kitab.dignity import chart_dignities
from agent.calculations.lal_kitab.father_debt import detect_father_debt

SULABH = {"Saturn": 1, "Mars": 2, "Rahu": 3, "Sun": 4, "Mercury": 4,
          "Jupiter": 5, "Venus": 6, "Ketu": 9, "Moon": 12}


def _r(chart):
    return detect_father_debt(chart, chart_dignities(chart)["dignities"])


def test_sulabh_indicated_but_not_confirmed():
    r = _r(SULABH)
    assert r["verdict"] == "indicated_not_confirmed"
    assert any("Moon outside" in i for i in r["indicators"])  # 2nd-degree Moon row
    assert r["confirm_debilitated_in_2_5_9_12"] == []


def test_confirmed_needs_indicator_and_debilitated_in_2_5_9_12():
    # Moon-row 2nd-degree fires AND Rahu (debilitated in H9) confirms.
    chart = {"Moon": 12, "Saturn": 4, "Rahu": 9, "Sun": 1, "Mars": 2,
             "Mercury": 3, "Jupiter": 11, "Venus": 7, "Ketu": 5}
    r = _r(chart)
    assert r["verdict"] == "confirmed"
    assert "Rahu" in r["confirm_debilitated_in_2_5_9_12"]


def test_first_degree_fires_on_planet_in_h9_with_mercury_at_position():
    chart = {"Sun": 9, "Mercury": 5, "Moon": 1, "Mars": 2, "Jupiter": 11,
             "Venus": 7, "Saturn": 8, "Rahu": 3, "Ketu": 12}
    assert any("1st-degree: Sun in H9 + Mercury in H5" in i for i in _r(chart)["indicators"])


def test_exempt_house_blocks_second_degree_jupiter():
    chart = {"Jupiter": 5, "Saturn": 2, "Sun": 1, "Moon": 8, "Mars": 3,
             "Mercury": 7, "Venus": 11, "Rahu": 10, "Ketu": 12}
    assert not any("Jupiter outside" in i for i in _r(chart)["indicators"])


def test_no_indicator_yields_none():
    chart = {"Sun": 1, "Moon": 2, "Mars": 12, "Mercury": 11, "Jupiter": 5,
             "Venus": 8, "Saturn": 3, "Rahu": 6, "Ketu": 2}
    assert _r(chart)["verdict"] == "none"
