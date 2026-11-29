"""Lal Kitab chart-state tests (pious, blind). Book Ch.2 defs 27, 29."""
from __future__ import annotations
from agent.calculations.lal_kitab.dignity import chart_dignities
from agent.calculations.lal_kitab.states import is_pious, is_blind

SULABH = {"Saturn": 1, "Mars": 2, "Rahu": 3, "Sun": 4, "Mercury": 4,
          "Jupiter": 5, "Venus": 6, "Ketu": 9, "Moon": 12}


def test_sulabh_is_neither_pious_nor_blind():
    assert is_pious(SULABH)["pious"] is False
    dg = chart_dignities(SULABH)["dignities"]
    assert is_blind(SULABH, dg)["blind"] is False


def test_pious_requires_node_with_moon_and_saturn_with_jupiter():
    chart = {"Moon": 4, "Rahu": 4, "Jupiter": 11, "Saturn": 11,
             "Sun": 1, "Mars": 2, "Mercury": 3, "Venus": 6, "Ketu": 9}
    assert is_pious(chart)["pious"] is True
    # break the Saturn-Jupiter leg -> not pious
    chart2 = dict(chart, Saturn=2)
    assert is_pious(chart2)["pious"] is False


def test_blind_fires_on_a_debilitated_planet_in_h10():
    chart = {"Jupiter": 10, "Sun": 1, "Moon": 2, "Mars": 3, "Mercury": 5,
             "Venus": 6, "Saturn": 7, "Rahu": 8, "Ketu": 12}  # Jupiter debil H10
    dg = chart_dignities(chart)["dignities"]
    res = is_blind(chart, dg)
    assert res["blind"] is True and "Jupiter" in res["planets_in_h10"]


def test_blind_enmity_branch_is_flagged_deferred():
    dg = chart_dignities(SULABH)["dignities"]
    assert is_blind(SULABH, dg)["enmity_branch_checked"] is False
