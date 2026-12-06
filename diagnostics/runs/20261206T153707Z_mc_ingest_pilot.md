# Muhurtha-Chinthamani (MC) ingest pilot -- Phase 1 (DATA + MEASUREMENT ONLY)

Generated: 2026-12-06 (UTC)
Script: `scripts/build_mc_corpus.py`
Source: `data/progress/Muhurtha-Chinthamani.json` (612 chunks, book "Muhurtha-Chinthamani")
New files: `data/chapter_index_mc.json`, `data/domain_tags_mc.json`
NOT wired into the pipeline (planner / payload_builder / answer_view stay BPHS-only). BPHS files unmodified.

DECISION THIS SERVES: if MC is clean + small enough -> proceed to Phase 2 (multi-book loader); else repair/scope first.

---

## Method summary

- **Grain:** MC is ingested at **chunk grain** (one addressable unit per source
  page-chunk), NOT chapter grain like BPHS. Reason (schema-fit forced it): MC's
  OCR has sparse verse markers, so the shared `split_unit_segments` carves a
  whole MC chapter into only ~9 giant blocks and cannot isolate individual koota
  doctrine. At chunk grain each koota's verse/rule/Notes is its own addressable
  segment -- exactly what domain selection needs. Every other schema field is
  identical to BPHS, and segment ordinals are still produced by the shared
  helper, re-indexed 1..N per unit.
- **IDs are book-namespaced:** every unit id is `mc_p<page>_c<n>` and every
  segment id `mc_p<page>_c<n>_s<NNN>`. `_short_tag_map` strips only a `bphs\d+_`
  prefix, so MC ids pass through unchanged and can never collide with BPHS ids
  (`ch24_s001`, ...) when the two files are later merged.
- **Shared helpers reused** (not re-implemented): `strip_devanagari`,
  `split_unit_segments`, `approx_tokens`, `_short_tag_map` imported from
  `agent.astro.payload_builder`.
- **Closed 16-domain vocabulary only.** No koota-specific or marriage-widget
  tags -- the koota material is simply `marriage`. CHAPTER 6 ("Marriage
  Sanskaras", page_ref 150-228) tagged THOROUGHLY; the other 12 chapters tagged
  LIGHTLY at chapter grain to the one existing domain that plainly fits, else
  left empty (fail-safe KEEP per S124). `unfittable` left False everywhere (see
  caveat in d).

---

## a. COVERAGE

| metric | value |
|---|---:|
| source chunks | 612 |
| skipped (diagram page_type) | 8 |
| skipped (empty text) | 0 |
| units ingested (`chapter_index_mc.json`) | **604** |
| segments tagged (`domain_tags_mc.json`) | **657** |
| segments carrying >=1 domain | 412 |
| empty-domain (fail-safe KEEP) | 245 |
| `unfittable` | 0 |

Per-domain (segments / approx word-count tokens):

| domain | segments | approx-tokens |
|---|---:|---:|
| marriage | 141 | 16,658 |
| travel | 106 | 11,441 |
| property | 89 | 9,317 |
| children | 68 | 7,926 |
| education | 21 | 2,747 |
| career | 6 | 532 |
| spirituality | 2 | 196 |

(marriage = ch6 all + ch7 + ch8; travel = ch11; property = ch12+ch13;
children/education = ch5 samskaras; career = ch10 coronation; spirituality =
ch9 yajnas. CHAPTERS 1-4 -- auspicious muhurtas, nakshatras, sankrantis,
gochara -- map to no life-domain and are empty-kept.)

### The 8 Ashtakoot koota Notes -- ALL captured and tagged `marriage` (high confidence)

MC's own list (page_ref 160): *"1. Varna, 2. Vashya, 3. Tara, 4. Yoni,
5. Grahamaitri, 6. Ganamaitri, 7. Bhakoota, 8. Nadi."*

| # | koota | segment_id | domains | conf | note |
|---|---|---|---|---|---|
| 1 | Varna | `mc_p161_c2_s001` | marriage | high | OCR-labelled "Notes:" |
| 2 | Vashya | `mc_p165_c0_s001` | marriage | high | interpretive prose; no literal "Notes:" label in OCR |
| 3 | Tara | `mc_p166_c0_s001` | marriage | high | OCR-labelled "Notes:" |
| 4 | Yoni | `mc_p167_c1_s001` | marriage | high | OCR-labelled "Notes:" |
| 5 | Graha-Maitri | `mc_p172_c0_s001` | marriage | high | rule+scoring; interpretive continuation in `mc_p177_c1_s001` (also marriage/high); no literal "Notes:" label |
| 6 | Gana | `mc_p172_c1_s001` | marriage | high | OCR-labelled "Notes:" |
| 7 | Bhakoota | `mc_p173_c1_s001` | marriage | high | OCR-labelled "Notes:" |
| 8 | Nadi | `mc_p178_c0_s001` | marriage | high | OCR-labelled "Notes:" |

**6 of 8** kootas carry an explicitly OCR-labelled `Notes:` paragraph (Varna,
Tara, Yoni, Gana, Bhakoota, Nadi). For **Vashya** and **Graha-Maitri** the OCR
has no chunk literally beginning with "Notes:", but the interpretive prose for
both IS present and captured above. In any case the ENTIRE Marriage Sanskaras
chapter is tagged `marriage`, so every koota's verse + rule + Notes reaches the
interpreter regardless of the label.

---

## b. CEILING / COST (the key risk -- quantified)

Cost model (from `planner.py`): `payload_tokens` is an **approx word-count**
sum; `HARD_CONTEXT_CEILING = 500_000` (approx) is the absolute refuse bound;
`APPROX_TO_REAL_RATIO = 1.70` converts approx -> real `prompt_tokens`.

| marriage-domain payload | approx-tokens | % of 500k ceiling | est. real (x1.70) |
|---|---:|---:|---:|
| BPHS marriage (current, live) | 224,872 | 44.97% | ~382,282 |
| **+ MC marriage (this pilot)** | **+16,658** | **+3.33%** | **+28,319** |
| combined marriage-domain | **241,530** | **48.31%** | ~410,601 |

**Finding:** MC's marriage increment is **modest and safe in isolation**
(+3.3% of the approx ceiling, +7.4% relative to BPHS marriage). Adding MC alone
does NOT threaten the ceiling. **The real risk is cumulative, and it is a BPHS
pre-existing condition, not an MC one:** the `marriage` domain is already the
single largest in the corpus and already sits at ~45% of the hard ceiling from
ONE book. Marriage/compatibility questions are the flagship user path (S181
Guna Milan), so marriage is exactly the domain that will accrue the most new
text as more books are added. At ~16.7k approx-tokens/book of marriage content,
~15 more marriage-bearing books would reach the 500k refuse bound on a single
marriage selection. The multi-book loader (Phase 2) must therefore ship with a
per-domain budget / selection policy; "just concatenate every book's
domain-tagged segments" will overflow on marriage before it overflows anywhere
else.

---

## c. OCR QUALITY (spot-check of koota Notes)

The doctrinal **prose and Notes are clean and citable**, with only minor
single-character OCR typos. The **speculum/guna TABLES are garbled** (layout
destroyed) -- expected, and not what we tag/cite.

- **Varna** (`mc_p161_c2_s001`): *"Notes: If the Varna of the bridegroom is
  higher than that of the bride or if it is different, then there is the
  obtainment of onc 'guna', otherwise there is zero obtainment of guna; that is
  the Koota of Varna has been given 1 (one) Guna."* -- clean (one typo: "onc").
- **Tara** (`mc_p166_c0_s001`): *"Notes: 3 Maximum points have been allotted to
  Tara Koota. If the Tara Koota of both the bride and the bridegroom is
  excellent, there will be 3 points..."* -- clean.
- **Nadi** (`mc_p178_c0_s001`): *"Notes: Nadi Koota is of the utmost importance.
  These Nadis are related to the health, longevity and the happiness of issues
  (sons and daughters) of the couple who are joined in wedlock..."* -- very
  clean.
- **Bhakoota** (`mc_p173_c1_s001`): *"Notes: According to 'Jyoti Prakasha' if
  the Janama Rashi of the bride is in the Sth House from that of the
  Bridegroom, it will be inauspicious, but it will be auspicious if it is in the
  9th House..."* -- clean ("Sth" = 5th OCR artifact).

Garbled example (NOT cited -- a table): `mc_p169_c0_s001` "THE SPECULUM OF YONI
GUNAS (POINTS) ... (asooBuryy) {AD YUOJA]) A (4(1) Ba uyy ...". Diagram pages
(8) are skipped entirely.

**Verdict:** citable as-is for interpretation. No repair needed for the Notes
prose; the numeric guna tables are not recoverable from OCR and should be
treated as "doctrine present, table unreadable" (the engine already computes
guna points deterministically via the S181 Ashtakoot engine, so the garbled
tables are not a functional loss).

---

## d. SCHEMA FIT

Verified programmatically against the BPHS files:

- `chapter_index_mc.json` top-level = `{"units": [...]}` (same as BPHS).
- **Unit fields:** identical set to BPHS (`unit_id, book, kind, chapter_number,
  title_raw, title_clean, start_page_ref, end_page_ref, page_count, char_count,
  token_estimate, text, needs_split`) **plus one additive key `source_chunk_id`**
  (provenance back to the raw chunk; an unknown-key-tolerant loader ignores it).
- `domain_tags_mc.json` top-level keys **identical** to BPHS
  (`generated_at, source_file, generated_by, domain_vocabulary, segment_count,
  segments, units`).
- **Segment record fields identical:** `segment_id, unit_id, ordinal, domains,
  confidence, unfittable, tokens`.
- **Unit-meta fields identical:** `unit_id, domains, segment_count, tokens,
  per_domain`; `per_domain` is **sparse** (only present domains) -- matches the
  live BPHS file's convention.
- **LOADER ROUND-TRIP PASSED:** re-segmenting every unit's `text` from
  `chapter_index_mc.json` with the shared `split_unit_segments` reproduces
  exactly the ordinals recorded in `domain_tags_mc.json` -- **0 mismatches over
  604 units**, every unit has >=1 segment. A future multi-book loader can read
  BPHS and MC through the same code path.

**Documented shape differences (all deliberate):**
1. Grain = page-chunk, not chapter (forced by MC OCR; see Method).
2. `page_count` is always 1; `start_page_ref == end_page_ref`.
3. Additive `source_chunk_id` key on units.
4. `confidence` is `high` only on the 46 ch6-core marriage segments; everything
   else is `low` (the lightly-tagged chapters were not read per-segment).
5. `unfittable` is False everywhere (see caveat below).

**`unfittable` caveat (honest):** BPHS uses the escape hatch to measure vocab
drift. This pilot sets it False throughout because asserting it per-segment
needs per-segment reading the lightly-tagged chapters did not get. The genuine
out-of-vocabulary signal is narrative: **CHAPTERS 1-4 of MC (auspicious
muhurtas / nakshatras / sankrantis / gochara) are electional-muhurta and
calendrical content that the 16-domain LIFE vocabulary has no slot for.** A full
(non-pilot) MC ingest should read those chapters and set `unfittable` honestly;
expect a materially higher unfittable rate than BPHS, because MC is
fundamentally a muhurta (electional) book, not a natal-doctrine book.

---

## Honest read: is MC clean + small enough for Phase 2?

**Yes, for the marriage slice -- with eyes open on two things.**

- **Clean enough?** The marriage/koota doctrine prose is clean and citable; the
  only unreadable parts are numeric guna tables we don't rely on (the Ashtakoot
  engine computes those). Good to proceed.
- **Small enough?** MC itself is small (74k approx-tokens whole book; 16.7k in
  marriage). Proceeding is safe.
- **Scaling risks to flag for Phase 2:**
  1. **Marriage is the ceiling pressure point.** It is already ~45% of the hard
     ceiling from BPHS alone; the loader MUST enforce a per-domain token budget
     before stacking many books, or marriage selections will overflow first.
  2. **Grain is per-book, not global.** MC needed chunk grain where BPHS uses
     chapter grain. The loader must treat a "unit" as an opaque
     `unit_id -> (text, segments)` object and NOT assume one-unit-per-chapter or
     branch on `kind`/`page_count`. (It already doesn't -- verified against
     `build_payload`, which iterates all units and re-segments.)
  3. **Vocabulary coverage.** ~37% of MC segments are empty-kept and most of
     chapters 1-4 fall outside the 16-domain life vocabulary (electional
     muhurta). That is fine for a natal Q&A corpus (fail-safe keep), but it means
     MC contributes almost nothing OUTSIDE marriage/travel/property/children --
     a book-selection question for which books are worth ingesting at full
     fidelity.
  4. **A full MC ingest needs the per-segment reading pass** to set confidence
     and `unfittable` honestly beyond the marriage chapter; this pilot
     deliberately did not spend that budget on chapters 1-5, 7-13.
