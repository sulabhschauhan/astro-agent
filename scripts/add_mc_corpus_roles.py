"""Stamp content-ROLE tags onto data/domain_tags_mc.json (S182 Phase 2a).

DECISION THIS SERVES: `compatibility` role = the Guna Milan KOOTA-MATCHING
doctrine ONLY. The MC "Marriage Sanskaras" chapter is mostly marriage MUHURTA
(choosing bride/groom, auspicious months, the 15 muhurtas, 8th-house-at-marriage,
Visha Ghatis) and HORARY/prashna (widowhood/Mritavatsa "as per the Horary
Chart"). The koota-matching section is a specific contiguous block inside it:
from "THE EIGHT KOOTAS IN THE MELAPAKA" through the divisional-varga kootas
(Varga/Navamsha/Hora/Trimshamsha/Dwadshamsha), ending where marriage-ascendant
MUHURTA begins ("...ASCENDANT AT MARRIAGE"). Measured: 37 units (mc_p160_c1 ..
mc_p185_c0), not the whole 138-unit chapter.

The earlier rule ("any marriage-domain unit -> compatibility") swept the WHOLE
chapter into compatibility, so the koota interpreter was fed ~85% muhurta/horary
noise -- the diagnosed cause of vague, padded marriage readings.

Role split now:
  - compatibility = the koota-matching block (the 8 kootas + varga kootas).
  - muhurta       = every OTHER MC unit (marriage timing + general muhurta).
  (PRASHNA refinement -- the p150-159 "as per the Horary Chart" block is really
  prashna, gated OFF -- is deferred; lumping it under muhurta is harmless because
  a compatibility query never loads muhurta or prashna. TODO when prashna is wired.)

Robust + FAILS LOUD: the block is found by the book's own section HEADINGS, not
page ids, so a re-ingest that shifts page numbers still tags correctly; if the
headings are not found (OCR/ingest changed), it RAISES rather than silently
mis-tagging. Re-runnable/idempotent: rewrites `roles` from scratch each run.

BPHS is not stamped (single-role `reading` by book, supplied by
corpus_registry.BPHS.default_roles). Pretty-printed (indent=2, ensure_ascii=False)
per the S166 corpus-hygiene lock. Python 3.11, -I safe (no imports beyond stdlib).
"""
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MC_TAGS = os.path.join(REPO_ROOT, "data", "domain_tags_mc.json")
MC_INDEX = os.path.join(REPO_ROOT, "data", "chapter_index_mc.json")

# Section-heading markers bracketing the koota-matching block (see docstring).
START_MARKER = "EIGHT KOOTAS IN THE MELAPAKA"   # start of the 8-koota doctrine
END_MARKER = "ASCENDANT AT MARRIAGE"            # first marriage-MUHURTA unit after it


def _norm(text: str) -> str:
    # Upper-case and drop hyphens so an OCR line-break hyphen ("MAR-\nRIAGE")
    # doesn't hide a marker. Markers themselves contain no hyphen.
    return (text or "").upper().replace("-", "")


def _koota_unit_ids() -> set:
    with open(MC_INDEX, encoding="utf-8") as fh:
        units = json.load(fh)["units"]
    start = end = None
    for i, u in enumerate(units):
        n = _norm(u.get("text") or "")
        if start is None:
            if START_MARKER in n:
                start = i
        elif END_MARKER in n:
            end = i
            break
    if start is None or end is None:
        raise SystemExit(
            "FAIL: koota-section markers not found in chapter_index_mc.json "
            f"(start={START_MARKER!r} found={start is not None}, "
            f"end={END_MARKER!r} found={end is not None}). The OCR/ingest changed "
            "-- re-derive the markers before stamping; refusing to mis-tag.")
    span = units[start:end]
    return {u["unit_id"] for u in span}, span[0]["unit_id"], span[-1]["unit_id"]


def main() -> int:
    compat_ids, first, last = _koota_unit_ids()
    with open(MC_TAGS, encoding="utf-8") as fh:
        tags = json.load(fh)

    cu = mu = cs = ms = 0
    for u in tags.get("units", []):
        if u["unit_id"] in compat_ids:
            u["roles"] = ["compatibility"]; cu += 1
        else:
            u["roles"] = ["muhurta"]; mu += 1
    for s in tags.get("segments", []):
        if s.get("unit_id") in compat_ids:
            s["roles"] = ["compatibility"]; cs += 1
        else:
            s["roles"] = ["muhurta"]; ms += 1

    tags["role_vocabulary"] = ["compatibility", "muhurta"]
    tags["roles_stamped_by"] = ("scripts/add_mc_corpus_roles.py "
                                "(content-bracketed koota-matching section)")
    with open(MC_TAGS, "w", encoding="utf-8") as fh:
        json.dump(tags, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print(f"koota-matching section: {len(compat_ids)} units ({first} .. {last})")
    print(f"stamped {MC_TAGS}")
    print(f"  units:    compatibility={cu}  muhurta={mu}")
    print(f"  segments: compatibility={cs}  muhurta={ms}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
