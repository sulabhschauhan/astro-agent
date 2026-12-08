# Multi-Book Corpus: Content-Role Tagging + Per-Domain Budget — Design & Decision

Status: **RATIFIED + Phase 2a BUILT.** (S182 design, Dec 2026.) Sulabh ratified all
four decisions with ONE caveat: **the Mechanism-B per-domain token budget (§3) is
DEFERRED — no hardcoded per-domain token limit for now.** Phase 2a therefore shipped
the ROLE AXIS (Mechanism A, §2) ONLY; the existing `HARD_CONTEXT_CEILING` in
`planner.py` remains the sole backstop. Measurement confirms the caveat is safe at
current scale: the heaviest MC-on query (marriage + compatibility) is 272,975
approx-tokens — 54.6% of the 500k ceiling — so nothing overflows without a budget
(see `diagnostics/runs/*_mc_role_axis_ceiling.md`).
Grounded in the MC ingest pilot (`diagnostics/runs/20261206T153707Z_mc_ingest_pilot.md`, commit `3aa1e3d`).

**Phase 2a implementation (this session):**
- `agent/astro/corpus_registry.py` — the book registry + merged, role-stamped loaders. MC is now a **permanent active book** (S185); a reading query still selects BPHS only (MC carries no `reading` role), so natal answers are unchanged. Adding a future book is a registry entry (`active=True`), never a new env flag. The single global kill-switch `ASTRO_CORPUS_MINIMAL=1` drops to the BPHS-only baseline for an emergency revert.
- `scripts/add_mc_corpus_roles.py` — stamps `roles` into `data/domain_tags_mc.json` (compatibility = MC units bearing a `marriage`-domain segment, i.e. the Guna Milan koota material incl. all 8 koota Notes; muhurta = the rest). BPHS is single-role (`reading`) by book, supplied by the registry default (its 5251-segment file is not stamped).
- `agent/astro/planner.py` — `Plan.roles`; `derive_query_roles`/`_roles_for_selection`; role gate in `select_units` (unit-level, the real control for MC's chunk-grain whole-chapter units) and `filter_segments_by_domain` (segment-level). Roles resolved deterministically in `build_from_plan` — **no planner-LLM prompt change**, so no paid run was needed.
- `agent/astro/payload_builder.py` — `_load_chapter_index()` merges all registered books.
- `tests/astro/test_corpus_roles.py` — 18 tests pin the byte-identical-when-off guarantee, the role gate, id-collision-freedom, and end-to-end koota-Note reachability.

**Known Phase-2a limitation (not a defect):** `select_units` requires a domain hit, so MC's domain-agnostic electional chapters (1–4: auspicious muhurtas, nakshatras, sankrantis, gochara) won't load for a pure muhurta query until muhurta-selection learns to select by role alone. Out of scope for 2a — compatibility/Guna Milan is the validation target. Also deferred to 2b: book-aware citation labels in `answer_view` (BPHS-only today), and MC in the trace `corpus_version` hash — both correct while MC is off.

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

## 7. Decisions — RATIFIED (with one caveat)

1. **Adopt the content-role axis** (supersede S126)? — **YES.** Built in Phase 2a.
2. **The role vocabulary** in §2 — as-is. **YES, as-is.**
3. **Adopt the per-domain token budget with priority-by-source**? — **DEFERRED (Sulabh's caveat): no hardcoded per-domain token limit for now.** Mechanism A alone handles current scale under the existing ceiling; revisit only if/when a measured query actually approaches the ceiling on one domain. S124/S140's "never narrow" posture is therefore UNCHANGED for now (no priority-by-source narrowing shipped).
4. **The role↔gate map** — `remedy` + `prashna` OFF, rest ON? — **YES.** Enforced by `corpus_registry.strip_gated_roles` (a query's roles can never include an OFF role).

Phase 2a was built and merged; Phase 2b made MC a **permanent active book** (S185, Sulabh ratified) — the per-book `ASTRO_CORPUS_MC` flag was retired in favour of a registry `active` property plus one global kill-switch (`ASTRO_CORPUS_MINIMAL`). A general reading query still selects BPHS only, so natal answers are unchanged; MC surfaces on the marriage/compatibility route and on muhurta queries.
