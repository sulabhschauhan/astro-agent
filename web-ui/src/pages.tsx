// Route pages (Phase 1, responsive-shell restructure). Each page is a thin
// wrapper that pulls the shared app state from the layout's Outlet context and
// renders an existing feature component. No feature logic lives here — the
// pipeline and the components are untouched; this only splits the former
// single-scroll "ask" tab into real destinations (/, /ask, /today, /friends,
// /match) so each view is its own page instead of a long column.
import { Link, useOutletContext } from "react-router-dom";
import type { AppCtx } from "./App";
import BirthForm from "./components/BirthForm";
import Chat from "./components/Chat";
import Friendship from "./components/Friendship";
import Marriage from "./components/Marriage";
import RevealPanel from "./components/RevealPanel";
import Today from "./components/Today";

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

  // Revealed: the reading leads; the form tucks into a collapsible for re-runs.
  return (
    <>
      <RevealPanel teaser={c.teaser} onAsk={c.goAsk} />
      <details className="card edit-details">
        <summary>Change your birth details</summary>
        <div className="edit-details-body">{form}</div>
      </details>
    </>
  );
}

// "/ask" — the metered Q&A (login-gated at send). Needs a revealed chart first.
export function AskPage() {
  const c = useApp();
  if (!c.birth || !c.teaser) {
    return (
      <div className="card empty-state">
        <h2>Ask your chart anything</h2>
        <p className="sub">Reveal your chart first — then ask it whatever you like.</p>
        <Link className="btn btn-primary" to="/">
          Reveal my nature →
        </Link>
      </div>
    );
  }
  return (
    <Chat
      messages={c.messages}
      loading={c.asking}
      error={c.askError}
      onSend={c.send}
      onRetry={c.retry}
    />
  );
}

// "/today" — the daily "weather for your chart". Needs a chart (with gender,
// which the API requires); otherwise it points back to the reveal.
export function TodayPage() {
  const c = useApp();
  const b = c.birth ?? c.me?.profile ?? null;
  const birth = b && b.gender ? b : null;
  return <Today birth={birth} onNeedBirth={c.goReveal} />;
}

// "/friends" — platonic compatibility (un-gated; auto-fills "You" from the chart).
export function FriendsPage() {
  const c = useApp();
  return <Friendship selfBirth={c.birth ?? c.me?.profile ?? null} />;
}

// "/match" — marriage compatibility / Guna Milan (un-gated).
export function MatchPage() {
  const c = useApp();
  return <Marriage selfBirth={c.birth ?? c.me?.profile ?? null} />;
}
