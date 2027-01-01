"""Tests for compute_transit_aspects (A3 build of the Session-20 stub).

Pure drishti math reused from core.aspects; conjunction (same sign) is NOT an
aspect. No ephemeris needed -- snapshots are hand-built.
"""
from __future__ import annotations

from agent.calculations.transits.gochara import TransitPlacement, TransitSnapshot
from agent.calculations.transits.transit_aspects import compute_transit_aspects


def _tp(name: str, sign: int) -> TransitPlacement:
    return TransitPlacement(planet_name=name, sign=sign, longitude_sidereal=0.0,
                            nakshatra=1, is_retrograde=False,
                            house_from_lagna=1, house_from_moon=1)


def _snap(*placements) -> TransitSnapshot:
    return TransitSnapshot(jd_ut=1.0, placements=tuple(placements))


def test_saturn_special_aspects_3_7_10_and_no_conjunction():
    # Saturn in Aries (1) aspects 3rd=Gemini, 7th=Libra, 10th=Capricorn.
    snap = _snap(_tp("Saturn", 1))
    targets = (("natal_planet", "Moon", "Libra"),     # 7th -> aspected
               ("natal_planet", "Mars", "Gemini"),    # 3rd -> aspected
               ("natal_planet", "Sun", "Aries"))      # SAME sign -> NOT an aspect
    asp = compute_transit_aspects(snap, targets)
    got = {(a.target_label, a.aspect_house_number) for a in asp}
    assert ("Moon", 7) in got and ("Mars", 3) in got
    assert all(a.target_label != "Sun" for a in asp)   # conjunction excluded
    assert all(a.aspecting_planet == "Saturn" for a in asp)


def test_sun_only_seventh():
    # A non-special planet aspects ONLY its 7th.
    snap = _snap(_tp("Sun", 1))  # Aries -> 7th = Libra
    targets = (("natal_planet", "X", "Libra"), ("natal_planet", "Y", "Cancer"))
    asp = compute_transit_aspects(snap, targets)
    assert {(a.target_label, a.aspect_house_number) for a in asp} == {("X", 7)}


def test_nodes_cast_5_7_9():
    # Rahu uses the locked 5/7/9 rule (from core.aspects).
    snap = _snap(_tp("Rahu", 1))  # Aries -> 5th=Leo, 7th=Libra, 9th=Sagittarius
    targets = (("natal_house", "5", "Leo"), ("natal_house", "7", "Libra"),
               ("natal_house", "9", "Sagittarius"), ("natal_house", "2", "Taurus"))
    asp = compute_transit_aspects(snap, targets)
    assert {a.aspect_house_number for a in asp} == {5, 7, 9}


def test_house_targets_carry_type():
    snap = _snap(_tp("Jupiter", 1))
    targets = (("natal_house", "7", "Libra"),)   # Jupiter 7th aspect
    asp = compute_transit_aspects(snap, targets)
    assert len(asp) == 1 and asp[0].target_type == "natal_house"
    assert asp[0].target_label == "7"
