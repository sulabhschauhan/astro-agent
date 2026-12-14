"""S188: general varga significators (whole-sign occupant/owner in any divisional)."""
from __future__ import annotations
from agent.calculations.kp.varga_significators import compute_varga_significators

_JD, _ASC = 2451545.0, 100.0  # fixed instant + ascendant; pure of geocoding


def _check(varga):
    sig = compute_varga_significators(_JD, _ASC, varga)
    assert sig and isinstance(sig, dict)
    for planet, hm in sig.items():
        for h, d in hm.items():
            assert 1 <= h <= 12
            assert d["tier"] in (2, 4)                 # occupant / owner only
            assert d["via"] in ("varga_occupant", "varga_owner")
        if planet in ("Rahu", "Ketu"):                 # nodes: occupant route only
            assert all(d["via"] == "varga_occupant" for d in hm.values())


def test_d9_navamsa_significators_wellformed():
    _check("D9")


def test_generic_varga_significators_wellformed():
    for v in ("D7", "D10", "D12"):
        _check(v)


def test_unknown_varga_raises():
    import pytest
    with pytest.raises(ValueError):
        compute_varga_significators(_JD, _ASC, "D999")
