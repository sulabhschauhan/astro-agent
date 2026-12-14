"""
diagnostics/adb/gen_fixture.py
Generate a SYNTHETIC, schema-conforming ADB-export JSON fixture for tests.

The real ADB export/sample is license-restricted (local-only), so tests run against
this synthetic fixture instead. Each entry's ADB `positions` (Sun/Moon/Asc) and
`jd_ut` are filled FROM our own pipeline for the chosen local date/time/coords, so the
cross-check PASSES by construction -- that proves the parse->build->cross-check
PLUMBING. (The genuine oracle test -- ADB's INDEPENDENT positions vs ours -- only
happens on real data; there, a mismatch is a real finding.)

    python diagnostics/adb/gen_fixture.py   # (re)writes fixture_synthetic.json
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adb_chart import build_chart, _ADB_SIGN  # type: ignore

# Synthetic people: (adb_id, name, rodden, gender, iso_date, dmy, tob, lat_s, lon_s,
#                     place, country, lat_dec, lon_dec, [(sevcode, y,m,d, notes)])
_PEOPLE = [
    ("900001", "Testperson, Alpha", "AA", "M", (1950, 3, 15), "15 March 1950",
     "14:30", "40n43", "74w00", "New York", "USA", 40.7167, -74.0,
     [("Relationship : Marriage", 1974, 6, 10, ""),
      ("Work : New Job", 1972, 9, 1, "first post"),
      ("Death, Cause unspecified", 2015, 2, 20, "age 64")]),
    ("900002", "Testperson, Beta", "AA", "F", (1960, 7, 20), "20 July 1960",
     "09:00", "51n30", "0w07", "London", "UK", 51.5, -0.1167,
     [("Family : Child Born", 1985, 4, 3, "first child"),
      ("School : Graduation", 1982, 6, 15, "degree")]),
    ("900003", "Testperson, Gamma", "A", "M", (1975, 11, 5), "5 November 1975",
     "06:15", "19n04", "72e53", "Mumbai", "India", 19.0667, 72.8833,
     [("Residence : Major Move", 2001, 3, 9, ""),
      ("Something : Unclassified Thing", 1999, 1, 1, "escape-hatch test")]),
]


def _sbdate(y, m, d):
    return {"ccalendar": "g", "iyear": str(y), "imonth": str(m), "iday": str(d),
            "$t": f"{y:04d}/{m:02d}/{d:02d}"}


def main() -> int:
    entries = []
    for (aid, name, rr, sex, (y, mo, d), dmy, tob, lats, lons, place, ctry,
         latd, lond, events) in _PEOPLE:
        # Build via our pipeline to discover the positions/jd_ut ADB would carry.
        from adb_chart import _geocode_fixed  # local import to avoid cycle at top
        with _geocode_fixed(latd, lond):
            from agent.chart_calculator import calculate_chart
            ch = calculate_chart(name, f"{y:04d}-{mo:02d}-{d:02d}", tob, place)
        pp = ch["planetary_positions"]
        from agent.chart_calculator import SIGNS
        ayan = ch["meta"]["ayanamsha_lahiri"]

        def _tropical(sid_long):
            """Our sidereal longitude -> ADB-style TROPICAL (sign_abbr, 'DD°MM')."""
            trop = (sid_long + ayan) % 360.0
            idx = int(trop // 30)
            within = trop - idx * 30
            return SIGNS[idx][:3].lower(), f"{int(within):02d}°{int(round((within%1)*60)):02d}"

        s_sign, s_dm = _tropical(pp["Sun"]["longitude"])
        m_sign, m_dm = _tropical(pp["Moon"]["longitude"])
        a_sign, a_dm = _tropical(ch["meta"]["asc_lon_sidereal"])
        pos = {  # TROPICAL, as real ADB reports
            "sun_sign": s_sign, "sun_degmin": s_dm,
            "moon_sign": m_sign, "moon_degmin": m_dm,
            "asc_sign": a_sign, "asc_degmin": a_dm,
        }
        jd_ut = ch["meta"]["jd_ut"]
        entries.append({
            "adb_id": aid,
            "public_data": {
                "name": {"$t": name},
                "sflname": {"$t": name},
                "gender": {"csex": sex.lower(), "$t": sex},
                "roddenrating": {"rrc": "1", "$t": rr},
                "datatype": {"sdatatype": "Public Figure", "sdatasource": "BC/BR in hand"},
                "bdata": {
                    "sbdate": _sbdate(y, mo, d),
                    "sbdate_dmy": dmy,
                    "sbtime": {"sbtime_ampm": tob, "stimetype": "zone standard time",
                               "jd_ut": f"{jd_ut}", "$t": tob},
                    "place": {"slati": lats, "slong": lons, "$t": place},
                    "country": {"sctr": ctry, "$t": ctry},
                    "positions": pos,
                },
            },
            "research_data": {
                "events": {
                    "count": str(len(events)),
                    "event": [
                        {"sevcode": sev, "evn_id": str(1000 + i), "evnotes": notes,
                         "event_data": {"sbdate": _sbdate(ey, em, ed),
                                        "sbdate_dmy": f"{ed} / {em} / {ey}"}}
                        for i, (sev, ey, em, ed, notes) in enumerate(events)
                    ],
                },
            },
        })

    doc = {"astrodatabank_export": {
        "export_format": "260911",
        "filename": "fixture_synthetic.xml",
        "important_notice": "SYNTHETIC fixture -- not real ADB data.",
        "adb_entry": entries,
        "adb_entry_count": {"count": str(len(entries)), "del_count": "0"},
    }}
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_synthetic.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(f"[wrote {out}  ({len(entries)} entries)]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
