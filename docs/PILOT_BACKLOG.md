# Pilot Deploy Backlog (live working list — S177+)

Working checklist for the live web pilot at **https://astrouniverse.up.railway.app**.
Items are **REMOVED** when done (the completion is recorded in SESSION_LOG + git, not kept here).
The deep/long-term roadmap lives in **CLAUDE.md → Carry-Forward / Open Items** — this file is ONLY the
active deploy push and the loose ends we hit along the way.

## In progress
- [ ] **Palm: ChromaDB → deterministic tagged selection** — OFFLINE WORK COMPLETE + committed
  (`7d16410`). Default retrieval reads `data/cheiro_feature_tags.json` (page-scoped, no embeddings,
  byte-for-byte reproducible); ChromaDB kept as `ASTRO_PALM_DETERMINISTIC=0` revert; `palm_reading`
  imports WITHOUT chromadb. Validated non-LLM: index rebuilds identical, shape parity, and **every
  non-null feature keeps ≥1 support-gate-passing chunk** (15/16; markings = honest 0) → readings won't
  come up empty. Tests 21/21. REMAINING is ONLY LLM-gated: ONE live run to confirm reading quality on
  the deterministic payload (in the deferred live batch). THEN fully retire ChromaDB — delete the revert
  path, the 3 legacy chromadb-dependent palm tests, and drop `chromadb` from deps (also ends the
  broken-local-chromadb pain). We do NOT chase a chromadb env to run the revert tests — it's on its way out.

## Open
- [ ] **Corpus audit: does existing BPHS tagging over-select like MC's marriage chapter did? (sub-tag investigation)** — MC's "Marriage Sanskaras" chapter bundled THREE topics (koota-matching / marriage-muhurta / horary) under one `marriage` domain tag, so a koota query pulled ~85% irrelevant text until we split it at the book's own section headings (S182). BPHS tags at CHAPTER granularity and addresses by computed ordinal (S124: printed page numbers are OCR artifacts), so a large multi-topic BPHS chapter could over-select the same way. INVESTIGATE: find BPHS chapters that mix distinct topics under one domain, and whether section-heading sub-tagging (the MC fix) tightens selection WITHOUT cropping doctrine (the S124 fail-safe boundary test is the guard). Not started; raised by Sulabh S182.
- [ ] **Privacy / ToS — finish the TODOs** — the pages are SHIPPED (`82147e5`): served at `/privacy`
  and `/terms`, footer-linked, content verified against code. S181: 3 placeholders FILLED (contact =
  Sulabh Chauhan / support email; governing law + jurisdiction = India). REMAINING (Sulabh): (1) in the
  Google consent screen set the
  privacy + ToS links to `https://astrouniverse.up.railway.app/privacy` and `/terms`; (2) optional: a
  lawyer/you skim the liability/age/no-warranty boilerplate. (The pages honestly disclose the fact_cache
  birth-PII file + Nominatim geocoding — change those practices instead if you'd rather not disclose them.)
- [ ] **Housekeeping — git history trim (PARKED, Sulabh's call).** The ~104MB blob from `dda94f8`
  can only be removed by `git filter-repo`, which rewrites history + force-pushes `main` (collides
  with the never-rewrite-pushed-history rule and breaks Railway tracking + every clone). Leave it
  unless repo size actually bites; if removed it must be a deliberate, driven one-off. (Done S180:
  `wip → main` merge; `requirements-web.txt` reconcile — found already fully pinned, no change.)

## Deferred (until real traffic / later)
- [ ] **People / Maitri share card + invite loop (S178 Phase 3.3).** Turn the existing Friendship
  tab into a shareable IG-story / WhatsApp-status card (both nakshatra glyphs, number-free) + a
  two-sided invite loop ("invite 2 friends → unlock X"). The main viral/graph feature. **GATED:
  build only AFTER the closed-user-group (CUG) testing round** — Sulabh's call (S178): test what's
  built with his circle first, then build the viral layer.
- [ ] **Retention Phase B** (legacy JSONL → SQLite backfill, archive 30d then delete, parity-checked)
  **+ Phase D** (T1 question free-text scrub @90d, T2 @30d — manual sweep). Ratified as deferred until
  real traffic; do NOT bundle into the pilot.
- [ ] **Custom domain** (e.g. astrouniverse.com) if you want to brand past the `railway.app` subdomain
  — needs Railway Hobby ($5/mo) + DNS records.
- [ ] **Palm VISION migration → DeepSeek V4.1 Flash** — parked, Sulabh-owned; hard deadline **14 Jan
  2027** (gpt-4o shutdown). The committed `gpt-6-luna` stopgap is untested. SEPARATE from the ChromaDB
  retrieval migration above.
