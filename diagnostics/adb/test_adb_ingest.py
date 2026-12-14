"""
diagnostics/adb/test_adb_ingest.py
End-to-end checks for the ADB ingest pipeline, against the synthetic fixture.
Run explicitly (not in the default `tests/` suite):
    python -m pytest diagnostics/adb/test_adb_ingest.py -q
"""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import adb_ingest as I  # type: ignore
import adb_chart as C  # type: ignore

_FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_synthetic.json")


def test_parse_coord():
    assert abs(I.parse_coord("48n46") - 48.7667) < 1e-3
    assert abs(I.parse_coord("9e11") - 9.1833) < 1e-3
    assert abs(I.parse_coord("118w15") - (-118.25)) < 1e-6
    assert abs(I.parse_coord("34s03") - (-34.05)) < 1e-6


def test_sevcode_map():
    assert I.map_sevcode("Death, Cause unspecified") == "death"
    assert I.map_sevcode("Relationship : Marriage") == "marriage"
    assert I.map_sevcode("Work : New Job") == "career"
    assert I.map_sevcode("Family : Child Born") == "children"
    assert I.map_sevcode("School : Graduation") == "education"
    assert I.map_sevcode("Residence : Major Move") == "relocation"
    assert I.map_sevcode("Something : Unclassified Thing") is None  # escape hatch


def test_load_and_fields():
    entries = I.load_entries(_FIX)
    assert len(entries) == 3
    a = next(e for e in entries if e.adb_id == "900001")
    assert a.rodden == "AA"
    assert a.dob_iso == "1950-03-15"
    assert a.tob == "14:30"
    assert abs(a.lat - 40.7167) < 1e-3 and abs(a.lon - (-74.0)) < 1e-3
    # three events, all mapped + fully dated
    kinds = sorted(ev.kind for ev in a.events)
    assert kinds == ["career", "death", "marriage"]
    assert any(ev.date_iso == "1974-06-10" and ev.kind == "marriage" for ev in a.events)


def test_aa_filter_and_dated_events():
    entries = I.load_entries(_FIX)
    aa = [e for e in entries if e.rodden == "AA"]
    assert {e.adb_id for e in aa} == {"900001", "900002"}  # Gamma is "A"
    g = next(e for e in entries if e.adb_id == "900003")
    # Gamma's unmapped event is excluded from dated_events (kind not in DOMAIN_HOUSES)
    assert all(ev.kind in I.DOMAIN_HOUSES for ev in g.dated_events())


def test_build_and_cross_check():
    entries = I.load_entries(_FIX)
    for e in entries:
        chart = C.build_chart(e)
        cc = C.cross_check(e, chart)
        # Fixture positions were generated FROM our pipeline -> must agree exactly.
        assert cc["ok"], f"{e.name}: cross-check failed: {cc}"
        assert not cc["sign_mismatches"]
        assert cc["jd_ut_gap_min"] is None or cc["jd_ut_gap_min"] < 0.01


def test_distinct_sevcodes_report():
    entries = I.load_entries(_FIX)
    rep = I.distinct_sevcodes(entries)
    # the escape-hatch code is present and flagged kind=None
    assert rep["Something : Unclassified Thing"]["kind"] is None


def test_load_native_and_sign_oracle(tmp_path):
    """Hand-compiled native format: loads, maps event kinds directly, and the
    sign-level cross-check passes with a correct position and quarantines a wrong one."""
    import json
    from agent.chart_calculator import SIGNS
    rec = {"name": "Native, Test", "rodden": "AA", "gender": "M",
           "dob": "1961-08-04", "tob": "19:24", "time_source": "test",
           "place": "Honolulu, USA", "lat": 21.3069, "lon": -157.8583,
           "events": [{"kind": "marriage", "date": "1992-10-03", "desc": "m", "source": "x"},
                      {"kind": "career", "date": "2008-11-04", "desc": "c", "source": "x"},
                      {"kind": "wealth", "date": "2000-01-01", "desc": "excluded", "source": "x"}]}
    p = tmp_path / "native.json"
    p.write_text(json.dumps([rec]), encoding="utf-8")
    entries = I.load_native(str(p))
    assert len(entries) == 1
    e = entries[0]
    assert e.rodden == "AA" and e.dob_iso == "1961-08-04"
    # marriage+career map; the unknown "wealth" kind is dropped from dated_events
    assert sorted(ev.kind for ev in e.dated_events()) == ["career", "marriage"]

    chart = C.build_chart(e)
    ayan = chart["meta"]["ayanamsha_lahiri"]
    # correct tropical signs -> cross-check OK
    sun_trop = SIGNS[int(((chart["planetary_positions"]["Sun"]["longitude"] + ayan) % 360) // 30)]
    asc_trop = SIGNS[int(((chart["meta"]["asc_lon_sidereal"] + ayan) % 360) // 30)]
    e.pos_adb["sun_sign"] = sun_trop[:3].lower()
    e.pos_adb["asc_sign"] = asc_trop[:3].lower()
    assert C.cross_check(e, chart)["ok"], "correct signs should pass"
    # a deliberately wrong ascendant sign -> quarantined
    e.pos_adb["asc_sign"] = SIGNS[(SIGNS.index(asc_trop) + 3) % 12][:3].lower()
    assert not C.cross_check(e, chart)["ok"], "wrong Asc sign should fail"
