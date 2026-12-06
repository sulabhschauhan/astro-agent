# Multi-Book Corpus: Content-Role Tagging + Per-Domain Budget — Design & Decision

Status: **PROPOSED — awaiting Sulabh's ratification before any core change.** (S182 design, Dec 2026.)
Grounded in the MC ingest pilot (`diagnostics/runs/20261206T153707Z_mc_ingest_pilot.md`, commit `3aa1e3d`).

## 1. Problem

The astrology answer corpus is **BPHS-only** (S166) on a **single closed-domain axis** (16 domains; S126 explicitly rejected a second axis). We want to add Muhurtha-Chinthamani (compatibility + muhurta doctrine), then Lal Kitab (remedy), then other books — one shared corpus serving both Ask and the feature tabs (no use-case-specific tagging).

The pilot measured the real constraint:
- MC's marriage slice is small and safe in isolation: **+16,658 approx (+3.3% of the 500k ceiling)**.
- But **BPHS marriage alone is already ~224,872 approx (~45% of ceiling)**. Marriage is the largest domain and the flagship path (Guna Milan). Naively concatenating many marriage-bearing books overflows **on the marriage domain first** — a generalisation of LIVE FINDING #2 (over-ceiling false decline).

So multi-book needs **two** mechanisms, not one.

## 2. Mechanism A — the content-role axis (coarse routing + gating)

A **second, small, closed axis** orthogonal to the 16 domains, assigned **at ingest** to every segment, and assigned **per query** by the planner.

**Candidate closed role vocabulary** (each with a definition + a surface + a gate):

| role | what it is | source books | serves | gate |
|---|---|---|---|---|
| `reading` | natal interpretation (houses/planets/yogas/dashas) — the 16 domains are its sub-layer | BPHS, Phaladeepika, Saravali, Jataka Parijata, Sarvartha-Chintamani, Deva-keralam | Ask Q&A | ON |
| `compatibility` | Guna Milan / Ashtakoot koota matching; sub-layer = the 8 kootas | MC (Marriage Sanskaras ch.) | Marriage tab + Ask explanatory | ON |
| `muhurta` | electional timing doctrine | MC (muhurta chapters) | muhurta capability | ON |
| `remedy` | gemstone / mantra / puja / yantra / upay | Lal Kitab + others | — | **OFF** (principled decline, S182) |
| `prashna` | horary (chart of the question moment) | Prasna Marga | — | **OFF** (no engine) |

(Palmistry stays on its own deterministic path — S177 — not in this corpus. `special`/nadi texts fold into `reading` until they earn their own role.)

**Selection rule:** a segment is a candidate iff `role ∈ query_roles` **and** `domain ∈ query_domains`.
**This is the primary load solution:** a marriage-*timing* question (`reading`) never loads MC's `compatibility` koota tables or any `muhurta`/`remedy` pages — so adding books doesn't inflate unrelated queries. The pilot confirms the need: ~37% of MC is muhurta/electional content that should never load for a natal reading.

**Role doubles as the gate:** `remedy` and `prashna` are OFF by construction — the same control that powers the S182 remedy decline, now unified. (A future opt-in remedy flow just flips `remedy` on behind the disclaimer.)

**FAIL-SAFE (load-bearing, S124):** a segment whose role can't be determined defaults to `reading` and is kept; a query whose role is ambiguous **includes `reading`**. The role layer never *drops* the primary reading corpus — it only *adds* the specialist book-slices when a query calls for them.

## 3. Mechanism B — per-domain token budget (backstop)

The role axis handles most load. The **backstop**, for a hot domain (marriage) fed by many books at once:
- The loader enforces a **max tokens per domain**; when exceeded, it includes by **source priority** (BPHS = primary natal authority first; specialist/supplementary books next) up to the budget, **with provenance**, instead of refusing.
- This is the **deferred breadth solution** (S140/S157 left it open); multi-book forces the decision.

## 4. Locked-decision tensions (explicit — these need ratification)

- **S126 (single closed-domain axis; second facet axis REJECTED)** → **superseded.** Justification: S126 rejected a facet axis for *selection precision within one book*; the role axis exists for *multi-book load + gating*, a context S126 never faced. The role axis is coarse scope-routing, not intra-book relevance narrowing.
- **S124 / S140 (never narrow; "fail-safe = keep"; relevance-narrowing measured & rejected)** → **respected by A, extended by B.** The role axis is *selection* ("which segments are in scope"), which S124 endorses. The per-domain budget (B) is a *controlled* narrowing by **source priority + provenance**, never by chart-relevance guessing — and it keeps the primary source's core. This is the one genuinely new posture and needs an explicit nod.
- **S125 (fact block fed complete)** → **unaffected** (this is corpus text, not the fact block).
- **S166 (BPHS-only, deterministic tagged selection)** → **extended, not broken** (still deterministic tagged selection; now multi-book).

## 5. Roster synthesis (full pass; conflicts + verdict)

- **Architect:** endorses, *if* built as a book-agnostic registry (not an MC special-case): namespaced IDs (pilot already does `mc_...`), per-segment `role` + `book` provenance, uniform `unit_id → (text, segments)` loading (pilot verified `build_payload` treats units opaquely). The role axis is the correct generalisation.
- **Critic:** the role router is powerful *and* dangerous — a mis-route = false silence (the project's deepest failure). Mitigated by the fail-safe default (`reading`) + measuring each role's footprint (S136). Endorses the **gate**: pilot first, measure, then scale — do not batch-ingest many books before B is proven.
- **Validation-Source:** per-segment book provenance is mandatory; conflicting books are attributed, never blended into false consensus (the S170 N-lens model). MC koota Notes are a clean cited source.
- **QA:** per-book tag-coverage audit + citation-resolvability + ID-collision tests + a ceiling test per domain. OCR quality varies per book (MC Notes clean; tables garbled but unused).
- **Business:** the depth/receipts moat; unlocks the flagship marriage reading. Watch cost-per-query as books scale (B controls it).
- **UI/UX / Ephemeris / Validation:** UI unaffected now (provenance could later surface as source chips); Ephemeris N/A.

**No blocking conflict.** The one real debate (Critic × Business: scale speed vs depth) resolves to *your* staged gate: MC first, measured, then others.

## 6. Rollout

- **Phase 2a:** add a `role` field to the tag schema (BPHS → `reading`; MC → `compatibility` + `muhurta`); build the **book-agnostic loader** (registry of {BPHS, MC}, role filter, per-domain budget). Core-path change → lead-reviewed + tests.
- **Phase 2b:** validate — a compatibility question grounds on MC; the marriage tab grounds per-koota on MC Notes; marriage-domain stays under ceiling; citations carry provenance.
- **Phase 3 gate:** only if 2a/2b pass cleanly → Lal Kitab (`remedy`, gated OFF), then the remaining books (mechanical, cheaper models).

## 7. Decisions for ratification

1. **Adopt the content-role axis** (supersede S126)? 
2. **The role vocabulary** in §2 — as-is, or changes?
3. **Adopt the per-domain token budget with priority-by-source** (the breadth posture, extending S124/S140)?
4. **The role↔gate map** — `remedy` + `prashna` OFF, rest ON?

Nothing in `agent/astro/*` loaders or the corpus schema changes until these are ratified.
