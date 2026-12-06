#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build_mc_corpus.py -- PILOT ingest of Muhurtha-Chinthamani (MC) into the
domain-tagged corpus (Phase 1: DATA + MEASUREMENT ONLY).

Produces TWO new files in the SAME schema as the BPHS corpus, but with
BOOK-NAMESPACED ids ("mc_..."), so a future multi-book loader can read BPHS
and MC uniformly and the ids can never collide when the two are merged:

    data/chapter_index_mc.json   -- addressable units (mirrors chapter_index_bphs.json)
    data/domain_tags_mc.json     -- segment -> domains (mirrors domain_tags_bphs.json)

This script DOES NOT touch the live pipeline, the BPHS files, or any loader.
It reuses the SHARED segmentation helpers from agent.astro.payload_builder
(strip_devanagari / split_unit_segments / approx_tokens / _short_tag_map) so
that segment ordinals and segment_ids are produced by EXACTLY the same code
the interpreter path uses -- the hard schema-fit invariant.

GRAIN DECISION (the one documented shape difference vs BPHS):
  BPHS units are whole CHAPTERS; their dense "N. " verse markers let
  split_unit_segments carve each chapter into verse-level segments. MC's OCR
  has sparse verse markers (a whole MC chapter segments into ~9 giant blocks),
  so chapter-grain units CANNOT isolate the individual koota doctrine / Notes
  paragraphs the way domain selection needs. MC is therefore ingested at
  CHUNK grain: one unit per source text chunk (page-chunk). Every other schema
  field is identical to BPHS. Segment ordinals are still whatever
  split_unit_segments(unit.text) yields, re-indexed 1..N (a chunk with no
  marker -> 1 whole segment), so the future loader reconstructs segment text
  from unit.text exactly as it does for BPHS.

TAGGING (closed 16-domain vocabulary ONLY -- no koota-specific / marriage-
widget tags; the koota material is simply "marriage"):
  * CHAPTER 6 "Marriage Sanskaras" (the marriage-matching chapter) is tagged
    THOROUGHLY: every segment -> ["marriage"]. HIGH confidence over the
    Ashtakoot melapaka core (printed pp.151-177 == page_ref 155-181), LOW over
    the chapter framing and the electional-computation tail.
  * Every other chapter is tagged LIGHTLY at chapter grain to whatever single
    existing domain plainly fits (travel chapter -> travel, etc.); the
    muhurta/electional/calendrical chapters that map to NO life-domain stay
    EMPTY (fail-safe KEEP, per S124 -- never dropped).
  * unfittable is left False everywhere in this pilot: asserting the escape
    hatch per-segment would require the per-segment reading the lightly-tagged
    chapters did not get. The out-of-vocabulary observation (MC is largely an
    electional-muhurta book) is reported narratively instead.

Deterministic + reproducible. JSON pretty-printed (indent=2), ensure_ascii=False.
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from agent.astro.payload_builder import (  # noqa: E402
    strip_devanagari,
    split_unit_segments,
    approx_tokens,
    _short_tag_map,
)

SOURCE_PATH = REPO_ROOT / "data" / "progress" / "Muhurtha-Chinthamani.json"
CHAPTER_INDEX_OUT = REPO_ROOT / "data" / "chapter_index_mc.json"
DOMAIN_TAGS_OUT = REPO_ROOT / "data" / "domain_tags_mc.json"
RUNS_DIR = REPO_ROOT / "diagnostics" / "runs"

BOOK_NAME = "Muhurtha-Chinthamani"
BOOK_END_PAGE = 322
NEEDS_SPLIT_TOKEN_THRESHOLD = 6000  # matches build_chapter_index.py posture

# The 16-domain closed vocabulary -- copied verbatim from
# scripts/build_domain_tags.py / agent.astro.planner. NO new tags.
DOMAINS_16 = [
    "career", "marriage", "wealth", "children", "health", "education",
    "longevity", "travel", "property", "parents", "siblings",
    "spirituality", "enemies_conflict", "timing_dasha",
    "technique_method", "planetary_nature",
]
DOMAINS_16_SET = set(DOMAINS_16)

# Chapter boundaries, read off the book's own "CHAPTER N <TITLE>" markers
# (verified in the raw chunks): page_ref of each chapter's first page.
CHAPTER_STARTS = {
    5: 1, 51: 2, 94: 3, 105: 4, 117: 5, 150: 6, 229: 7,
    231: 8, 234: 9, 236: 10, 239: 11, 292: 12, 317: 13,
}
CHAPTER_TITLES = {
    1: "Auspicious and Inauspicious Muhurtas",
    2: "The Nakshatras",
    3: "The Description of Sankrantis",
    4: "Gochara Prakarnam (The Planets in Transit)",
    5: "The Samskaras",
    6: "Marriage Sanskaras",
    7: "The Coming in of the Bride After Marriage",
    8: "The Bride's Second Coming in to Her Husband's House",
    9: "The Doing of Yajnas",
    10: "The Coronation of a King",
    11: "Journeys and Travels",
    12: "Living in a City or Village",
    13: "Considerations with Regard to Entering a New House",
}

# Light, chapter-grain domain map for the NON-marriage chapters. Each value is
# the single existing domain that plainly fits the chapter's subject; []
# means "no life-domain fits -> fail-safe empty KEEP". Confidence for every
# lightly-tagged chapter is LOW (not read per segment).
LIGHT_CHAPTER_DOMAINS = {
    1: [],               # auspicious/inauspicious muhurtas -- electional, no life-domain
    2: [],               # the nakshatras -- reference material, cross-domain
    3: [],               # sankrantis / solar calendar -- calendrical
    4: [],               # gochara (transits) -- cuts across all domains, keep
    5: ["children"],     # samskaras -- child life-cycle rites (naming, first feeding, tonsure...)
    6: ["marriage"],     # handled specially below (confidence varies)
    7: ["marriage"],     # bride's arrival after marriage
    8: ["marriage"],     # bride's second coming
    9: ["spirituality"], # yajnas / sacrifices
    10: ["career"],      # coronation of a king -- authority / high office
    11: ["travel"],      # journeys and travels
    12: ["property"],    # settling in a city / village
    13: ["property"],    # entering a new house (griha pravesh)
}

# CHAPTER 6 marriage core (the Ashtakoot melapaka): printed pp.151-177, which
# at the ~4-page OCR offset is page_ref 155-181. Segments here are HIGH
# confidence marriage; the rest of ch6 is LOW confidence marriage.
MARRIAGE_CORE_LO, MARRIAGE_CORE_HI = 155, 181

# CHAPTER 5 education sub-signal: a samskara segment also touching learning /
# the sacred-thread / first-letter rites additionally gets "education".
EDU_RE = re.compile(
    r"(upanayan|vidyarambh|vidya\b|learning|the sacred thread|first letter|"
    r"knowledge|vedarambh|study)",
    re.IGNORECASE,
)


def chapter_for_page(page_ref):
    """Return (chapter_number_or_None, kind). page_ref < first chapter start
    is front_matter."""
    starts = sorted(CHAPTER_STARTS)
    if page_ref < starts[0]:
        return None, "front_matter"
    chosen = starts[0]
    for s in starts:
        if s <= page_ref:
            chosen = s
        else:
            break
    return CHAPTER_STARTS[chosen], "chapter"


def unit_id_for_chunk(chunk_id):
    """'Muhurtha-Chinthamani_p161_c2' -> 'mc_p161_c2' (book-namespaced)."""
    tail = chunk_id
    prefix = BOOK_NAME + "_"
    if tail.startswith(prefix):
        tail = tail[len(prefix):]
    return "mc_" + tail


def build_units(chunks):
    """One unit per non-empty text chunk, in source order."""
    units = []
    skipped_empty = 0
    skipped_diagram = 0
    for c in chunks:
        if c.get("page_type") == "diagram":
            skipped_diagram += 1
            continue
        text = c.get("text") or ""
        if not text.strip():
            skipped_empty += 1
            continue
        page_ref = c["page_ref"]
        ch_num, kind = chapter_for_page(page_ref)
        title_raw = CHAPTER_TITLES.get(ch_num) if ch_num else None
        char_count = len(text)
        units.append({
            "unit_id": unit_id_for_chunk(c["chunk_id"]),
            "book": BOOK_NAME,
            "kind": kind,
            "chapter_number": ch_num,
            "title_raw": title_raw,
            "title_clean": None,
            "start_page_ref": page_ref,
            "end_page_ref": page_ref,
            "page_count": 1,
            "char_count": char_count,
            "token_estimate": char_count // 4,
            "text": text,
            "needs_split": (char_count // 4) > NEEDS_SPLIT_TOKEN_THRESHOLD,
            # provenance extras (additive; BPHS units lack these, a future
            # loader ignores unknown keys -- noted in the report)
            "source_chunk_id": c["chunk_id"],
        })
    return units, skipped_empty, skipped_diagram


def segment_unit(unit):
    """Mirror of build_domain_tags.segment_unit: clean -> split -> 1..N
    (whole unit = [(1, clean)] when no verse marker)."""
    clean = strip_devanagari(unit["text"])
    segs = split_unit_segments(clean)
    if not segs:
        return [(1, clean)]
    return [(i, text) for i, (_num, text, _start) in enumerate(segs, start=1)]


def tag_segment(unit, ordinal, seg_text):
    """Return (domains_list, confidence, unfittable) for one segment."""
    ch = unit["chapter_number"]
    page = unit["start_page_ref"]

    if ch == 6:
        conf = "high" if MARRIAGE_CORE_LO <= page <= MARRIAGE_CORE_HI else "low"
        return (["marriage"], conf, False)

    base = list(LIGHT_CHAPTER_DOMAINS.get(ch, []))
    if ch == 5 and EDU_RE.search(seg_text) and "education" not in base:
        base.append("education")
    # everything outside ch6 is a light chapter-grain tag -> low confidence
    return (base, "low", False)


def main():
    with open(SOURCE_PATH, "r", encoding="utf-8") as f:
        chunks = json.load(f)

    units, skipped_empty, skipped_diagram = build_units(chunks)

    # ---- chapter_index_mc.json ----
    chapter_index = {"units": units}
    with open(CHAPTER_INDEX_OUT, "w", encoding="utf-8") as f:
        json.dump(chapter_index, f, ensure_ascii=False, indent=2)

    # ---- domain_tags_mc.json ----
    short_tag = _short_tag_map(units)  # mc_* ids are never bphs-prefixed -> returned as-is

    segment_records = []
    per_unit = {}  # unit_id -> dict(domains set, seg_count, tokens, per_domain)
    per_domain_segs = {d: 0 for d in DOMAINS_16}
    per_domain_tokens = {d: 0 for d in DOMAINS_16}
    empty_segs = 0
    low_conf = 0
    high_conf = 0

    for u in units:
        uid = u["unit_id"]
        segs = segment_unit(u)
        doms_seen = set()
        u_tokens = 0
        u_per_domain = {}
        for ordinal, seg_text in segs:
            domains, conf, unfit = tag_segment(u, ordinal, seg_text)
            bad = [d for d in domains if d not in DOMAINS_16_SET]
            if bad:
                raise SystemExit("domain(s) outside the 16 at %s#%d: %s" % (uid, ordinal, bad))
            tok = approx_tokens(seg_text)
            u_tokens += tok
            sid = "%s_s%03d" % (short_tag[uid], ordinal)
            segment_records.append({
                "segment_id": sid,
                "unit_id": uid,
                "ordinal": ordinal,
                "domains": list(domains),
                "confidence": conf,
                "unfittable": unfit,
                "tokens": tok,
            })
            doms_seen.update(domains)
            if not domains:
                empty_segs += 1
            if conf == "high":
                high_conf += 1
            else:
                low_conf += 1
            for d in domains:
                per_domain_segs[d] += 1
                per_domain_tokens[d] += tok
                pd = u_per_domain.setdefault(d, {"segment_count": 0, "tokens": 0})
                pd["segment_count"] += 1
                pd["tokens"] += tok
        per_unit[uid] = {
            "unit_id": uid,
            "domains": sorted(doms_seen),
            "segment_count": len(segs),
            "tokens": u_tokens,
            "per_domain": {d: u_per_domain[d] for d in DOMAINS_16 if d in u_per_domain},
        }

    artifact = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": "data/progress/Muhurtha-Chinthamani.json",
        "generated_by": "scripts/build_mc_corpus.py",
        "domain_vocabulary": DOMAINS_16,
        "segment_count": len(segment_records),
        "segments": segment_records,
        "units": [per_unit[u["unit_id"]] for u in units],
    }
    with open(DOMAIN_TAGS_OUT, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, indent=2)

    # ---- console summary (full report is the markdown written by the caller) ----
    print("units:", len(units), "| skipped empty:", skipped_empty,
          "| skipped diagram:", skipped_diagram)
    print("segments:", len(segment_records),
          "| high:", high_conf, "| low:", low_conf, "| empty-domain:", empty_segs)
    print("per-domain (segs / approx-tokens):")
    for d in sorted(DOMAINS_16, key=lambda d: -per_domain_tokens[d]):
        if per_domain_segs[d]:
            print("  %-16s %4d / %6d" % (d, per_domain_segs[d], per_domain_tokens[d]))
    print("marriage approx-tokens:", per_domain_tokens["marriage"])
    print("chapter_index_mc.json bytes:", CHAPTER_INDEX_OUT.stat().st_size)
    print("domain_tags_mc.json   bytes:", DOMAIN_TAGS_OUT.stat().st_size)


if __name__ == "__main__":
    main()
