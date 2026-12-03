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
- [ ] **Privacy / ToS — finish the TODOs** — the pages are SHIPPED (`82147e5`): served at `/privacy`
  and `/terms`, footer-linked, content verified against code. REMAINING (Sulabh): (1) fill 3 placeholders
  in the HTML — support email, contact, `[JURISDICTION — TODO]`; (2) in the Google consent screen set the
  privacy + ToS links to `https://astrouniverse.up.railway.app/privacy` and `/terms`; (3) optional: a
  lawyer/you skim the liability/age/no-warranty boilerplate. (The pages honestly disclose the fact_cache
  birth-PII file + Nominatim geocoding — change those practices instead if you'd rather not disclose them.)
- [ ] **Live testing batch (deferred — do it all in ONE session, spend LLM credits once):**
  (a) **Railway persistence** — the volume at `/app/appdata` + `ASTRO_ACCOUNTS_DB` /
  `ASTRO_TRACE_SQLITE_PATH` are SET UP; confirm credits + birth profile survive a redeploy.
  (b) **Full web flow** — login → chart → ask (credits tick ~0.1) → log out → log back in →
  birth details auto-populate → Friendship "You" pre-filled.
  (c) **Palm deterministic reading** — one live palm run to confirm reading quality on the new payload.
- [ ] **Container-visual walkthrough** of the live UI (needs the Claude-in-Chrome in-extension site
  grant, or headless Playwright + system Chrome as fallback).
- [ ] **Housekeeping:** merge `wip/interpretive-pilot` → `main` (Railway tracks the wip branch, so not
  urgent); the ~104MB in git history from `dda94f8` (optional `git filter-repo`); a fuller
  `requirements-web.txt` reconcile vs a Linux `pip freeze`.

## Deferred (until real traffic / later)
- [ ] **People / Maitri share card + invite loop (S178 Phase 3.3).** Turn the existing Friendship
  tab into a shareable IG-story / WhatsApp-status card (both nakshatra glyphs, number-free) + a
  two-sided invite loop ("invite 2 friends → unlock X"). The main viral/graph feature. **GATED:
  build only AFTER the closed-user-group (CUG) testing round** — Sulabh's call (S178): test what's
  built with his circle first, then build the viral layer.
- [ ] **Richer "nature" voice for the free reveal (S178 Phase 1.1 follow-up).** The reveal currently
  uses a DETERMINISTIC, modest, tendency-framed voice (composed from computed facts + the sourced
  gana table — free + abuse-safe). A warmer, "creepily accurate" second-person voice (The Pattern
  style) would read better but costs per anonymous visitor (LLM) and opens an abuse surface. Options
  when revisited: (a) an LLM pass gated behind login or a tight rate limit; (b) a larger curated,
  SOURCED trait layer (not fabricated); (c) keep deterministic but hand-polish the phrasings. Decide
  economics first. Sulabh asked to backlog this (S178).
- [ ] **Retention Phase B** (legacy JSONL → SQLite backfill, archive 30d then delete, parity-checked)
  **+ Phase D** (T1 question free-text scrub @90d, T2 @30d — manual sweep). Ratified as deferred until
  real traffic; do NOT bundle into the pilot.
- [ ] **Custom domain** (e.g. astrouniverse.com) if you want to brand past the `railway.app` subdomain
  — needs Railway Hobby ($5/mo) + DNS records.
- [ ] **Palm VISION migration → DeepSeek V4.1 Flash** — parked, Sulabh-owned; hard deadline **14 Jan
  2027** (gpt-4o shutdown). The committed `gpt-6-luna` stopgap is untested. SEPARATE from the ChromaDB
  retrieval migration above.
