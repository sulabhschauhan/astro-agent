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


def test_blind_enmity_branch_is_now_checked():
    dg = chart_dignities(SULABH)["dignities"]
    assert is_blind(SULABH, dg)["enmity_branch_checked"] is True


def test_blind_fires_on_mutual_enemy_combination_in_h10():
    # Canonical case: Sun + Saturn conjoined in H10 -> blind (p.208 footnote (a),
    # corroborated by the Saturn-in-H10 reading p.574).
    chart = {"Sun": 10, "Saturn": 10, "Moon": 1, "Mars": 2, "Mercury": 3,
             "Jupiter": 4, "Venus": 5, "Rahu": 6, "Ketu": 12}
    res = is_blind(chart, chart_dignities(chart)["dignities"])
    assert res["blind"] is True
    assert "Saturn+Sun" in res["enemy_pairs_in_h10"]


def test_saturn_rahu_in_h10_do_not_fire_blind():
    # Ratified S201: Saturn's blind co-planets are {Sun, Moon, Mars}, NOT Rahu --
    # the book's own friendship table makes Saturn-Rahu friends. So Saturn+Rahu
    # alone in H10 must NOT raise a blind combination (guards the Rahu->Mars fix).
    chart = {"Saturn": 10, "Rahu": 10, "Sun": 1, "Moon": 2, "Mars": 3,
             "Mercury": 4, "Jupiter": 5, "Venus": 6, "Ketu": 12}
    res = is_blind(chart, chart_dignities(chart)["dignities"])
    assert res["enemy_pairs_in_h10"] == []
    assert res["blind"] is False
