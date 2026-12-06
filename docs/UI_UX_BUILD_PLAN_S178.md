# UI/UX + Feature Build Plan (S178)

**Status:** working plan, restructured from two inputs + fresh research + full agent-roster pass.
**Inputs:** (1) *Astrology competitive analysis* PDF (deep teardown: Astrotalk, Nebula, Co–Star,
The Pattern, QI KIND, Chinese field) with an 11-item roadmap; (2) *Astrology competitive analysis*
docx (distilled UI/UX direction + an 8-prompt build queue, Prompt 1 fully written).
**Scope note:** supersedes neither the pipeline-unchanged lock nor any Locked Decision; where it
touches one (S141 citations, S176 gate) that is called out as a **DECISION GATE** and must be
ratified by Sulabh before the gated work starts.

---

## 0. The one-paragraph thesis (why this is not "just a reskin")

No consumer astrology leader has won on **fidelity** — they win on a **daily ritual**, a **social
graph**, a **distinctive voice**, and **shareable "scary-accurate" moments**. Our citation-grounded
Vedic engine is a real moat *only if we make it visible, fast and personal*. So "design the website"
means two things shipping together: the **trust/brand skin** (what was asked) and the **retention
surfaces it wraps** (free reveal, Today card, receipts, share cards). A beautiful Chart tab users
never return to fails our own KPI (re-login, session length). Recommended balance: **~60% experience
(voice/ritual/social/design) + 40% depth on the surface, 100% depth underneath** — depth is a reveal
the user chooses to open, never a wall of text.

---

## 1. Positioning (from the research, condensed)

- **Lead market:** Indian + diaspora millennials/Gen Z (Vedic-literate, already paying, distrust the
  incumbents). West = **second wave**, entered through a hook ("your real nakshatra — the 27-sign
  system behind your Moon") + friendship + voice, *not* dashas.
- **Our white space (nobody owns it):** *transparent, fear-free, method-visible Vedic AI.* Trust is
  the category's weakest point (Astrotalk "fake astrologers"/fear-selling; Co–Star "mean" tone;
  Nebula dark-patterns) → it is our opening.
- **Visual lane (unclaimed):** manuscript / temple-astronomy heritage + modern editorial restraint.
  Co–Star owns B&W brutalism, Nebula owns cosmic purple, The Pattern owns warm wellness neutrals —
  don't fight any on their turf.
- **Tone guardrails (QI-KIND posture, load-bearing for trust):** no fear language, no "dosha panic",
  no remedy upsell, explicit "AI, not a human". Sharp is fine; cruel is not (Co–Star's #1 complaint).

### Table stakes vs differentiators (what to actually build)
| Area | Table stakes | Differentiator we can own |
|---|---|---|
| Chart | accurate from date/time/place + unknown-time fallback | **visible "show the math" + source citations** (almost nobody does this) |
| Daily | personalised transit horoscope | **daily push with a distinctive voice + behaviour-adaptive feed** |
| Relationships | basic compatibility | **contact-graph friend compat + friends' daily lines** (our Maitri) |
| AI | some Q&A | **generous conversational AI with memory + chart-grounded follow-ups** (no leader owns this) |
| Trust | "NASA data"/"verified astrologers" | **transparent method, no fear-selling, clear AI disclosure** (white space) |

---

## 2. Visual direction (DECISION GATE #3 — confirm before the component restyle)

Handed over in the docx; strong and reasoned. Proceeding as the default; cheap to redirect *before*
Phase 0.2 restyles components on top of it.

- **Base:** deep ink/night-indigo `#0E1024` + paper-cream reading surface `#F4EDE1`. Dark-first.
- **Accent (sparingly):** saffron-vermilion `#E2552B` / turmeric `#E8A33D` — tradition-drawn, *not*
  Astrotalk's saturated-yellow marketplace density.
- **Data color:** graha palette (Sun copper, Moon pearl, Mars red, Mercury green, Jupiter gold, Venus
  rose-white, Saturn blue-black, Rahu smoke, Ketu ash) — **only** on charts/chips, as semantic data.
- **Type:** Fraunces (editorial serif "verdict" lines people screenshot) · Inter (grotesk UI) ·
  IBM Plex Mono (degrees/padas/dasha dates — "the math is real") · Noto Serif Devanagari (shlokas).
- **Motion:** chart *assembles* while computing (doubles as loader); citation chips unfold; respect
  `prefers-reduced-motion`; never fake-type long AI answers — stream fast.

---

## 3. Information architecture: 2 tabs → 5

Put **Ask in the centre** (the depth engine, as Co–Star centres the Void).

| Tab | State | What it is |
|---|---|---|
| **Today** | NEW | daily card: tithi, nakshatra, Moon-through-your-houses, current dasha line, one gentle do/don't, one receipt chip. *The retention surface.* |
| **Ask** | exists → upgrade | chat agent + every answer ends with 3 tappable chart-grounded follow-ups + receipts + "show the math" drawer; generous free quota. |
| **People** | rename Friendship | Maitri synastry as a share card (IG-story, both nakshatra glyphs) + friends' daily line. (best-day-to-meet DROPPED S181 — fabricated naming / no calc.) |
| **Chart** | exists as raw `<pre>` → rebuild | kundli as a beautiful object (N/S Indian square) + dashas timeline, each line with a "why" receipt. |
| **You** | NEW | profile, saved readings, palm as a light shareable novelty (honestly framed), settings. |

---

## 4. Architectural ground rules (Architect + the locks)

1. **The Q&A pipeline (`agent/astro/pipeline`) stays UNCHANGED.** Every new surface below is an
   *additive web-layer endpoint* that **restates** data the fact block / chart object already holds
   (the Friendship/`/api/friendship` precedent). `web/` is a thin skin.
2. **One exception, and it is the hard one:** *receipts* (Phase 2) require the interpreter to emit
   **structured citations** alongside prose → that DOES touch the pipeline and conflicts with S141
   (citations kept internal). → **DECISION GATE #1.**
3. **New deterministic endpoints** (`/api/teaser`, `/api/today`) compute from the locked calculators
   (panchanga, sunrise S132/S148, fact block). No LLM on these → free, abuse-safe, reproducible.
   Chart-structured data for the Chart rebuild = add structured fields to `ChartResponse` (restate
   the existing `chart` object), **do not parse the formatted string**.
4. **Deploy safety:** Railway auto-deploys `wip/interpretive-pilot` on push. Do **not** push a
   half-restyled intermediate (token layer without the component restyle looks broken live). Land
   Phase 0.1 + 0.2 as a **coherent pair** before pushing, or stage locally.

---

## 5. The restructured plan — PHASED, with dependencies, gates, and agent-flagged risks

Ordering principle (resolves the docx polish-first queue vs the PDF retention-first roadmap): the
**design-system foundation is a shared prerequisite** for every retention surface, is cheap, and
conflicts with no lock → **always first**. *After* the foundation, the **retention levers**
(free reveal, Today, Ask memory) are the measured KPI movers → they precede pure breadth.

### PHASE 0 — Foundation (UNBLOCKED, no decision needed) ← start here
| # | Task | How | Touches | Risk flags |
|---|---|---|---|---|
| 0.1 | **Design token layer + fonts** (docx Prompt 1) | replace `:root`, remap existing vars, load 4 fonts, dark-first, reduced-motion | `web-ui/index.html`, `styles.css` only; no `.tsx` | — (pure CSS; reversible) |
| 0.2 | **Restyle shell/header/tabs/cards/buttons/chat/friendship** to tokens (docx Prompt 2) | map hardcoded light colors (place-suggest, modal, badges, btn-google, bubbles) onto tokens | `.tsx` class usage + `styles.css` | UI/UX: many light `#fff`/`rgba` hardcodes will look off until this lands → pair with 0.1 before push |
| 0.3 | **Chart rebuild:** raw `<pre>` → rendered kundli (own lightweight SVG, N/S toggle) + "show the math" drawer (mono) | add structured `chart` fields to `ChartResponse` (restate `chart` obj); new `Kundli.tsx` SVG | `web/models.py`, `web/service.py`, `ChartPanel.tsx` | Architect: structured fields, never string-parse. Validation-Source: chart facts only (degrees/dasha dates already shown) — no interpretive claim here, so **no S141 conflict** |

### PHASE 1 — The free reveal + gate move (GREENLIT by S177; needs free-teaser content design)
| # | Task | How | Risk flags |
|---|---|---|---|
| 1.1 | **Onboarding hook + free PRE-LOGIN reveal** (docx Prompt 4, PDF #3). Revises S176 "gate at Calculate": Calculate + a deterministic nature summary become **free**; only metered LLM Q&A stays gated. | new **un-authed** `/api/teaser`: chart + Moon-nakshatra+Lagna + current Mahadasha/Antardasha line + ONE deterministic "nature" paragraph from fact-block templates + one citation chip (if GATE #1 passes). Move login gate to **after** the reveal. | **Business:** single biggest activation lever (research-confirmed). **Critic:** a templated paragraph risks Barnum/generic → mitigate with *specificity* (exact nakshatra+pada, dasha dates, lagna-lord placement), not adjectives. **QA:** un-authed endpoint needs a rate-limit/abuse guard (deterministic = cheap, still gate). **UI/UX:** QI-KIND tone, "AI not a human" line. |

### PHASE 2 — Depth made visible: RECEIPTS (**DECISION GATE #1 — blocks here**)
| # | Task | How | Risk flags |
|---|---|---|---|
| 2.1 | **Citation receipts chip + source card** (docx Prompt 5, PDF trust §D). *The* India moat: every insight line carries a chip (e.g. `BPHS 24.47`, `KP 7th sub-lord`) → tap → shloka (Devanagari + transliteration) + one-line gist + "why this applies to **you**" (the exact placement that fired it). Tagline: "Same chart, same answer. Every line traceable." | requires the interpreter to emit **structured doctrine citations** alongside prose. **Extends** S141, does not blindly reverse it. | **Debate (Business/UI-UX vs Validation-Source/Disclosure-concern):** expose **doctrine** citations (shloka/rule + gist + the user's own triggering placement) — that is *citing a source*, the opposite of hiding method. **NEVER** expose the selection mechanism, internal file paths, thresholds, or fact-block structure. **Validation-Source:** a surfaced citation must be the authored, gate-verified source (the palm `gate_rule_citations` discipline), never a fabricated/approximate cite. → **Sulabh's call** (reverses a locked decision + touches the pipeline). |

### PHASE 3 — Retention engine (KPI movers; after Phase 0)
| # | Task | How | Risk flags |
|---|---|---|---|
| 3.1 | **Today tab + daily card** (docx Prompt 6, PDF #1 — *biggest single lever on re-login*) | new deterministic `/api/today`: tithi, nakshatra, Moon-through-your-houses, current dasha line, one gentle do/don't, one receipt chip | **Ephemeris-Auditor:** tithi/nakshatra/sunrise are date+place sensitive — reuse the locked panchanga + S132 Vedic-day-boundary + S148 local-date; never recompute naively. **UI/UX:** no fear language in do/don't. |
| 3.2 | **Ask upgrades:** persistent memory + 3 chart-grounded tappable follow-ups + generous free quota (PDF #2 — *biggest lever on session length*) | conversation context is already fed (S147); add follow-up surfacing + open-loop reminders ("ask me again on [date]") | Business: don't ration like Co–Star's lifetime 3. Architect: follow-ups derive from the chart, not a second LLM call where avoidable. |
| 3.3 | **People tab** (rename Friendship) + **Maitri share card** (IG-story) + invite loop (docx Prompt 7, PDF #4 — *main viral/graph feature*) | share-card render (both nakshatra glyphs) + "invite 2 friends → unlock X" two-sided value | Friendship calc already shipped (S175); this is additive UI + a share-image route. |

### PHASE 4 — Distribution / native (later quarters)
| # | Task | Notes |
|---|---|---|
| 4.1 | **PWA manifest + install prompt + web push** (docx Prompt 8, PDF #6) | manifest is cheap/safe; **push needs a channel decision**: India = Android web push + WhatsApp opt-in; West = email "morning card" + web push. iOS web push needs home-screen install (confirmed 2026). |
| 4.2 | **Thin native wrapper (Capacitor/Expo) + home-screen widget** | Q2–3; the only way to match Co–Star's daily loop on iPhone in the West (49% native vs ~6% web-push opt-in). |
| 4.3 | **Shareable identity artefacts** (nakshatra card, "Your Dasha Chapter", annual "Dasha Wrapped") | PDF #5; acquisition via Stories/Reels/WhatsApp status. |

### PHASE 5 — Premium depth + monetization (Q2–3; mostly SURFACING already-built calcs)
| # | Task | Notes |
|---|---|---|
| 5.1 | **Premium depth modules** — Varshaphal (solar return), Jaimini chara-dasha "life chapters", KP horary yes/no (natural pay-per-question), D9/D10 explained | PDF #7. **These 90 calc engines already exist** — this is surfacing + packaging, not building. |
| 5.2 | **Romantic/marriage tier** — Ashtakoota/Porutham with transparent kuta breakdowns, no Manglik fear-mongering, "share with family" PDF | PDF #8. Marriage calc exists (S175 reused its kootas). Priced as a premium one-off (strong India fit). |
| 5.3 | **Palm as a light shareable novelty** (major lines only, honestly framed) | PDF #9. Deterministic retrieval migrated offline (S177); keep palm OUT of the web app until a live quality run. Never a depth claim. |
| 5.4 | **Language/voice layers** — Hindi/Hinglish, then Tamil/Telugu/Bengali; Devanagari shloka toggle | PDF #10. |
| 5.5 | **Group/community** — friend-group charts, "cosmic weather" for your circle | PDF #11 — last; only after the 1:1 graph has density. |

---

## 6. Decision gates — RATIFIED by Sulabh (S178)

- **GATE #1 — Receipts / S141 → KEEP CITATIONS INTERNAL.** Phase 2 (receipts) is **OFF**. S141 is
  untouched; no interpreter/pipeline change. May revisit later, but not in this arc.
- **GATE #2 — Build priority → the three retention levers:** (1) **Free pre-login reveal + move the
  gate**, (2) **Today tab + daily card**, (3) **People / Maitri share card + invite loop**. Chart
  rebuild (0.3) was NOT prioritised → drops to a later slot (raw `<pre>` stays, now styled on dark).
- **GATE #3 — Visual direction → PROCEED, manuscript indigo + saffron, dark-first.** Foundation
  0.1 + 0.2 built on this.
- **GATE #4 — Free/gated boundary → Free: reveal + Friendship; gate ONLY Q&A.** When the gate moves
  (Phase 1.1), **un-gate `/api/friendship`** (remove `require_user`); keep `require_user` on
  `/api/ask` only. Friendship is the viral graph-builder and is deterministic (abuse-safe).

### Resulting build order (this arc)
`0.1 tokens ✅ → 0.2 restyle ✅ → 1.1 free reveal + gate move + un-gate Friendship ✅ → 3.1 Today card →
3.3 People share + invite loop`. Then (later): 0.3 chart SVG rebuild, Phase 4 PWA, Phase 5 depth.
Receipts (2.1) parked by GATE #1.

### Monetization posture (S178, ratified): BUILD EVERYTHING FREE FOR THE PILOT
Objective right now = **pilot user testing in Sulabh's circle**, so free/paid is a **label we flip
later**, not plumbing to build now. All features ship accessible; no paywall, no subscription yet.
When we do tier: **free = the plain daily nudge** (an honest, chart-specific, daily-changing habit
hook); **paid = decision-timing + event alerts** (the consequential, slower signals). **Signal-reality
honesty (informs the eventual paid tier):** the heavy signals the tradition actually bets on are
**dasha + Sade Sati / Saturn-Jupiter transits** (consequential, slow) and a proper **day-picker**; the
**daily Moon** read is real but **low-amplitude weather**. We never predict events — we state exact
astronomy + attributed classical association. Richer LLM "nature" voice → PILOT_BACKLOG (deferred).

### Phase 3.1 — SHIPPED (S178): the Today tab
`agent/astro/today_facts.py` — deterministic daily engine, NO LLM, NO forecast. One `compute_gochara`
snapshot per day carries the Moon's house-from-lagna (plain life-area), house-from-moon (Chandrashtama /
Chandrabala), nakshatra (Tara vs janma, via the sourced TARA table), + Saturn/Jupiter (Sade Sati phase).
Composes three layers: (a) **daily card** — plain-English takeaway + gentle do/ease + dasha line, jargon
only in an optional "why"; (b) **days-ahead strip** — good/steady/gentle/low per day (the decision-timing
view); (c) **events** — dasha change, active Sade Sati, upcoming low days. Un-authed `POST /api/today`
(rate-limited; client sends LOCAL date). Today tab in the UI (`Today.tsx`). Tone QI-KIND; low-day note is
caring, never fear or upsell. 41 web/unit tests pass; real end-to-end 200 anonymous. `tsc`+`vite` clean.
Build order: `3.1 ✅`. **3.3 People/Maitri share + invite loop → DEFERRED to PILOT_BACKLOG,
gated on the closed-user-group (CUG) testing round** (Sulabh, S178: test what's built first).
**This arc is now feature-complete for CUG testing** — dark manuscript theme + free sectioned
reveal + Today tab + free Friendship. Next action = push live (CUG needs the deployed URL).

### Phase 1.1 — SHIPPED (S178)
Free pre-login reveal built end-to-end. `agent/astro/nature_teaser.py` (deterministic, no LLM;
composed from computed nakshatra+lord+pada, Moon sign, Lagna-lord placement + the sourced
`GANA_BY_NAKSHATRA` table — never fabricated personality paragraphs; tendency-framed, QI-KIND).
New un-authed `POST /api/teaser` (light per-IP rate limit; saves profile if the caller is logged in).
Gate moved to `/api/ask` only; `/api/friendship` **un-gated** (GATE #4). Frontend: `RevealPanel.tsx`,
reveal-on-submit flow, question stashed across the Google redirect, Friendship auth props removed.
Tests: 33 web/unit pass + real end-to-end `/api/teaser` 200 anonymous. `tsc`+`vite` clean.

---

## 7. Mapping to the docx's 8-prompt queue (so nothing is lost)

| docx Prompt | Lands in | Changed? |
|---|---|---|
| 1 — token layer | Phase 0.1 | as-is (built S178) |
| 2 — restyle to tokens | Phase 0.2 | as-is; **pair with 0.1 before any push** |
| 3 — chart structured + show-the-math | Phase 0.3 | + add structured `ChartResponse` fields (don't string-parse) |
| 4 — onboarding + move gate | Phase 1.1 | + deterministic teaser content design; S177-greenlit |
| 5 — receipts chip | Phase 2.1 | **held at GATE #1** |
| 6 — Today + endpoint | Phase 3.1 | as-is |
| 7 — People / Maitri share | Phase 3.3 | as-is |
| 8 — PWA + push | Phase 4.1 | + channel decision (WhatsApp/web-push/email) |

## 8. Metrics to track (so we know it worked)
D1/D7/D30 return rate **by channel** (push vs WhatsApp vs email vs organic); median session length +
questions/session; **% of answers where a citation chip is opened** (the "fidelity engagement" KPI);
invites sent/user + friend-join rate; free→paid conversion with a preview vs without.
