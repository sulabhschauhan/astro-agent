"""Tests for Sree Lagna + Indu Lagna (A4a). Validated against published oracles.

No ephemeris -- both are pure functions of lagna_lon + moon_lon.
"""
from __future__ import annotations

from agent.calculations.jaimini.wealth_lagnas import (
    compute_indu_lagna, compute_sree_lagna,
)


def test_indu_lagna_jhora_worked_example():
    # Dhanu (Sagittarius) Lagna, Moon 6 deg 51' Aquarius -> Cancer 6 deg 51'
    # (Jagannatha Hora's published result; the degree is the Moon's).
    indu = compute_indu_lagna(lagna_lon=255.0, moon_lon=10 * 30 + 6 + 51 / 60.0)
    assert indu["sign"] == "Cancer"
    assert abs(indu["degree_in_sign"] - (6 + 51 / 60.0)) < 0.01


def test_sree_lagna_worked_example():
    # Moon 13 deg 06' Libra (Swati) + Lagna 25 deg 05' Virgo -> 18 deg 47' Pisces.
    sree = compute_sree_lagna(lagna_lon=5 * 30 + 25 + 5 / 60.0,
                              moon_lon=6 * 30 + 13 + 6 / 60.0)
    assert sree["sign"] == "Pisces"
    assert abs(sree["degree_in_sign"] - (18 + 47 / 60.0)) < 0.02


def test_indu_degree_carries_the_moon_degree():
    moon_lon = 3 * 30 + 17.4
    indu = compute_indu_lagna(lagna_lon=120.0, moon_lon=moon_lon)
    assert abs(indu["degree_in_sign"] - (moon_lon % 30)) < 1e-6


def test_points_are_in_range():
    for args in ((0.0, 0.0), (359.9, 120.5), (200.0, 333.3)):
        for fn in (compute_sree_lagna, compute_indu_lagna):
            p = fn(*args)
            assert 0.0 <= p["longitude"] < 360.0 and 0.0 <= p["degree_in_sign"] < 30.0
