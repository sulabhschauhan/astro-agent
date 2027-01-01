// Route pages (Phase 1, responsive-shell restructure). Each page is a thin
// wrapper that pulls the shared app state from the layout's Outlet context and
// renders an existing feature component. No feature logic lives here — the
// pipeline and the components are untouched; this only splits the former
// single-scroll "ask" tab into real destinations (/, /ask, /today, /friends,
// /match) so each view is its own page instead of a long column.
import { useEffect, useState, type ReactNode } from "react";
import { Link, useOutletContext } from "react-router-dom";
import type { AppCtx } from "./App";
import BirthForm from "./components/BirthForm";
import Chat from "./components/Chat";
import Friendship from "./components/Friendship";
import Marriage from "./components/Marriage";
import RevealPanel from "./components/RevealPanel";
import Today from "./components/Today";
import YearAhead from "./components/YearAhead";

const useApp = () => useOutletContext<AppCtx>();

// "/" — the free nature reveal + birth form (the value-first hook, S178).
export function NaturePage() {
  const c = useApp();
  const form = (
    <BirthForm
      onSubmit={c.submitBirth}
      loading={c.chartLoading}
      error={c.chartError}
      initial={c.birth ?? c.me?.profile ?? null}
    />
  );

  if (!c.teaser) {
    return (
      <>
        <section className="hero">
          <p className="kicker">Vedic · sidereal · sourced</p>
          <h2 className="hero-hook">The chart you were born under — read honestly.</h2>
          <p className="hero-sub">
            Real astronomy, classical texts, no fear-selling. Not a horoscope generator.
          </p>
          <div className="proof">
            <span><b>BPHS</b> grounded</span>
            <span><b>JHora</b> accurate</span>
            <span><b>No</b> fixed fate</span>
          </div>
        </section>
        {form}
      </>
    );
  }

  // Revealed: the filled form lives in a sticky side column (editable in place);
  // the reading fills the main area. Mobile: the form collapses to a summary.
  const b = c.birth ?? c.me?.profile ?? null;
  const summary = [b?.name, b?.dob, b?.place?.split(",")[0]].filter(Boolean).join(" · ");
  return (
    <RevealPanel
      teaser={c.teaser}
      onAsk={c.goAsk}
      side={<DetailsSide summary={summary} forceOpen={!!c.chartError}>{<BirthForm compact onSubmit={c.submitBirth} loading={c.chartLoading} error={c.chartError} initial={b} />}</DetailsSide>}
    />
  );
}

// Side-column wrapper: always open on desktop; a tap-to-edit summary on mobile so
// the form never pushes the reading down.
function DetailsSide({ summary, forceOpen, children }: { summary: string; forceOpen: boolean; children: ReactNode }) {
  const mq = "(min-width: 880px)";
  const [wide, setWide] = useState(() => window.matchMedia(mq).matches);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const m = window.matchMedia(mq);
    const f = () => setWide(m.matches);
    m.addEventListener("change", f);
    return () => m.removeEventListener("change", f);
  }, []);
  if (wide) return <>{children}</>;
  return (
    <div className="card side-details">
      <button type="button" className="side-toggle" aria-expanded={open || forceOpen} onClick={() => setOpen(!open)}>
        <span><b>Your details</b>{summary && <span className="side-sum"> · {summary}</span>}</span>
        <span aria-hidden="true">{open || forceOpen ? "▴" : "Edit ▾"}</span>
      </button>
      {(open || forceOpen) && <div className="side-body">{children}</div>}
    </div>
  );
}

// Curiosity starters. Chosen at the intersection of what people actually ask
// astrologers (career + marriage dominate, then money + "what's this period
// bringing") and where our engine is STRONGEST: dasha-grounded TIMING, which
// gives specific dated answers instead of vague ones. Each is scoped tight
// enough to pull a grounded, "wow" reply, not a broad horoscope. Clicking one
// sends it straight away.
const ASK_STARTERS: { k: string; q: string }[] = [
  { k: "Marriage", q: "When am I likely to get married, and what does my chart say about my married life?" },
  { k: "Career", q: "Is a job change or career breakthrough coming for me — and roughly when?" },
  { k: "This period", q: "Am I in a strong phase right now or a challenging one — and when does it turn?" },
  { k: "Money", q: "When are my strongest periods for financial growth?" },
];

// "/ask" — the metered Q&A (login-gated at SEND, not at view). A visitor can
// land here directly and enter their details inline — no forced detour through
// the reveal — while the reveal stays the default free hook on the landing page.
export function AskPage() {
  const c = useApp();
  if (!c.birth || !c.teaser) {
    return (
      <div className="ask-page">
        <section className="ask-hero">
          <h1 className="ask-title">Ask your chart anything</h1>
          <p className="ask-sub">
            Enter your birth details to begin — your chart loads free and instantly.
            You sign in only when you send your first question.
          </p>
        </section>
        <BirthForm
          onSubmit={c.submitBirth}
          loading={c.chartLoading}
          error={c.chartError}
          initial={c.birth ?? c.me?.profile ?? null}
          submitLabel="Load my chart →"
          note={null}
        />
        <p className="form-note">
          Prefer a free personality overview first? <Link to="/">Reveal your nature →</Link>
        </p>
      </div>
    );
  }
  const fresh = c.messages.length === 0;
  return (
    <div className="ask-page">
      {fresh && (
        <section className="ask-hero">
          <h1 className="ask-title">Ask your chart anything</h1>
          <p className="ask-sub">
            Your chart is loaded. Ask in plain words — relationships, work, timing, or a
            decision you're weighing. Grounded in the classical texts, never fear-sold.
          </p>
          <div className="starter-grid">
            {ASK_STARTERS.map((s) => (
              <button key={s.q} className="starter" type="button" onClick={() => c.send(s.q)}>
                <span className="starter-k">{s.k}</span>
                <span className="starter-q">{s.q}</span>
              </button>
            ))}
          </div>
        </section>
      )}
      <Chat
        messages={c.messages}
        loading={c.asking}
        error={c.askError}
        onSend={c.send}
        onRetry={c.retry}
        hideIntro
      />
    </div>
  );
}

// Today / Friendship / Marriage need a login (S182, reverses S178 GATE #4).
// Deterministic + not credit-charged -- the login only identifies the user.
// Once `me` flips to authenticated (App.onLoggedIn) the real page renders.
function LoginRequired({ c, what }: { c: AppCtx; what: string }) {
  return (
    <section className="card">
      <h2>Log in to use this</h2>
      <p className="sub">Please log in or sign up (free) to see {what}.</p>
      <button type="button" className="btn btn-primary" onClick={c.openLogin}>
        Log in / Sign up
      </button>
    </section>
  );
}

// "/today" — the daily "weather for your chart". Needs a chart (with gender,
// which the API requires); otherwise it points back to the reveal.
export function TodayPage() {
  const c = useApp();
  if (!c.me?.authenticated) return <LoginRequired c={c} what="your daily chart weather" />;
  const b = c.birth ?? c.me?.profile ?? null;
  const birth = b && b.gender ? b : null;
  return <Today birth={birth} onNeedBirth={c.goReveal} />;
}

// "/year" — the Varshaphal "Year Ahead" (login-gated, S182; no credit charge).
export function YearAheadPage() {
  const c = useApp();
  if (!c.me?.authenticated) return <LoginRequired c={c} what="your year ahead" />;
  const b = c.birth ?? c.me?.profile ?? null;
  const birth = b && b.gender ? b : null;
  return <YearAhead birth={birth} onNeedBirth={c.goReveal} />;
}

// "/friends" — platonic compatibility (login-gated, S182; auto-fills "You" from the chart).
export function FriendsPage() {
  const c = useApp();
  if (!c.me?.authenticated) return <LoginRequired c={c} what="Friendship compatibility" />;
  return <Friendship selfBirth={c.birth ?? c.me?.profile ?? null} />;
}

// "/match" — marriage compatibility / Guna Milan (login-gated, S182).
export function MatchPage() {
  const c = useApp();
  if (!c.me?.authenticated) return <LoginRequired c={c} what="Marriage compatibility" />;
  return <Marriage selfBirth={c.birth ?? c.me?.profile ?? null} />;
}
