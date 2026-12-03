# Pilot Deploy Backlog (live working list — S177+)

Working checklist for the live web pilot at **https://astrouniverse.up.railway.app**.
Items are **REMOVED** when done (the completion is recorded in SESSION_LOG + git, not kept here).
The deep/long-term roadmap lives in **CLAUDE.md → Carry-Forward / Open Items** — this file is ONLY the
active deploy push and the loose ends we hit along the way.

## In progress
- [ ] **Railway Volume at `/app/data`** — persist `accounts.sqlite` (credit balances + saved birth
  profiles) and `telemetry.sqlite` across redeploys/restarts. **LOAD-BEARING: must exist before the URL
  is shared with anyone real** (without it, every redeploy wipes all user data).
- [ ] **Palm: ChromaDB → deterministic tagged selection** — OFFLINE-COMPLETE + committed (`7d16410`).
  Default retrieval now reads `data/cheiro_feature_tags.json` (page-scoped, no embeddings, byte-for-byte
  reproducible); ChromaDB kept as `ASTRO_PALM_DETERMINISTIC=0` revert; `palm_reading` now imports WITHOUT
  chromadb. New test 20/20; index rebuilds identical. REMAINING: ONE live run to confirm reading quality
  on the deterministic payload (offline can't exercise the LLM). THEN fully retire ChromaDB — delete the
  revert path, delete the 3 legacy chromadb-dependent palm tests, and drop `chromadb` from deps entirely
  (also ends the broken-local-chromadb pain). We do NOT chase a chromadb env to run the revert tests —
  that path is on its way out.

## Open
- [ ] **Privacy Policy + Terms of Service pages** — real pages served from the app. Google's OAuth
  branding currently points privacy/ToS links at the app root as a placeholder; basic `openid email`
  scopes aren't verified so publishing worked, but real pages are needed before sharing the URL widely.
- [ ] **Full live end-to-end re-verify** on the latest deploy: login → chart → ask (credits tick ~0.1)
  → log out → log back in → **birth details auto-populate** → Friendship "You" side pre-filled.
- [ ] **Container-visual walkthrough** of the live UI (needs the Claude-in-Chrome in-extension site
  grant, or headless Playwright + system Chrome as fallback).
- [ ] **Housekeeping:** merge `wip/interpretive-pilot` → `main` (Railway tracks the wip branch, so not
  urgent); the ~104MB in git history from `dda94f8` (optional `git filter-repo`); a fuller
  `requirements-web.txt` reconcile vs a Linux `pip freeze`.

## Deferred (until real traffic / later)
- [ ] **Retention Phase B** (legacy JSONL → SQLite backfill, archive 30d then delete, parity-checked)
  **+ Phase D** (T1 question free-text scrub @90d, T2 @30d — manual sweep). Ratified as deferred until
  real traffic; do NOT bundle into the pilot.
- [ ] **Custom domain** (e.g. astrouniverse.com) if you want to brand past the `railway.app` subdomain
  — needs Railway Hobby ($5/mo) + DNS records.
- [ ] **Palm VISION migration → DeepSeek V4.1 Flash** — parked, Sulabh-owned; hard deadline **14 Jan
  2027** (gpt-4o shutdown). The committed `gpt-6-luna` stopgap is untested. SEPARATE from the ChromaDB
  retrieval migration above.
