"""
agent/astro/varga_significator_facts.py
Divisional-chart (varga) significator fact composer (S188).

Restates agent.calculations.kp.varga_significators into the {planet: {house: tier}}
shape the timing ranker's `extra_significations` param consumes, so the matter's
divisional significators (e.g. D9 for marriage) merge into the EXISTING significator
term -- a general capability, selected per domain by house_roles.DOMAIN_VARGA, adding
no new scoring weight.

Same fail-soft posture as the other composers (kp_facts / kp_significator_facts): any
failure costs the varga fact, never the answer.

Python 3.11.
"""
from __future__ import annotations

from agent.calculations.kp.varga_significators import compute_varga_significators


def build_varga_significator_facts(chart: dict | None, varga: str) -> dict:
    """{planet: {house_int: tier_int}} occupant/owner significators in `varga`.

    Reads meta['jd_ut'] + meta['asc_lon_sidereal'] from a calculate_chart() dict.
    Returns {} on any missing field / bad varga / error (fail-soft)."""
    if not chart or not varga:
        return {}
    try:
        meta = chart.get("meta") or {}
        jd_ut = meta.get("jd_ut")
        asc = meta.get("asc_lon_sidereal")
        if not isinstance(jd_ut, (int, float)) or not isinstance(asc, (int, float)):
            return {}
        sig = compute_varga_significators(float(jd_ut), float(asc) % 360.0, varga)
        return {p: {int(h): d["tier"] for h, d in hm.items()} for p, hm in sig.items()}
    except Exception:  # noqa: BLE001 -- a bad chart costs the varga fact, not the answer
        return {}


def merge_varga_significations(chart: dict | None, vargas) -> dict | None:
    """Merge the significators of several vargas (strongest tier per planet-house).
    Returns {planet: {house: tier}} or None if nothing was produced (so the caller
    passes None -> the ranker stays byte-identical)."""
    merged: dict[str, dict[int, int]] = {}
    for v in (vargas or ()):
        for p, hm in build_varga_significator_facts(chart, v).items():
            acc = merged.setdefault(p, {})
            for h, t in hm.items():
                if h not in acc or t < acc[h]:
                    acc[h] = t
    return merged or None
