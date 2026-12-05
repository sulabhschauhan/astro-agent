import { useEffect, useRef, useState } from "react";
import {
  ask,
  getMe,
  logout,
  natureTeaser,
  type BirthDetails,
  type HistoryTurn,
  type MeResponse,
  type TeaserResponse,
} from "./api";
import BirthForm from "./components/BirthForm";
import ChartPanel from "./components/ChartPanel";
import Chat from "./components/Chat";
import Friendship from "./components/Friendship";
import Marriage from "./components/Marriage";
import LoginGate from "./components/LoginGate";
import RevealPanel from "./components/RevealPanel";
import Today from "./components/Today";
import type { ChatMessage } from "./components/Message";

type Tab = "ask" | "today" | "friendship" | "marriage";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

const historyOf = (ms: ChatMessage[]): HistoryTurn[] =>
  ms.map((m) => ({ role: m.role, content: m.content }));

// A pending ASK (birth + question) is stashed across the Google login redirect
// so the question resumes automatically on return. The free reveal itself is
// never gated (S178), so only the question needs to survive a login.
const PENDING_KEY = "astro_pending_ask";
type PendingAsk = { birth: BirthDetails; question: string };

export default function App() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [showLogin, setShowLogin] = useState(false);

  const [birth, setBirth] = useState<BirthDetails | null>(null);
  const [kundali, setKundali] = useState<string | null>(null);
  const [teaser, setTeaser] = useState<TeaserResponse | null>(null);
  const [chartLoading, setChartLoading] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const nextId = useRef(1);
  const lastQ = useRef<string | null>(null);

  const [tab, setTab] = useState<Tab>("ask");

  // Compute the FREE reveal (chart + deterministic nature read). No login gate.
  const doReveal = async (b: BirthDetails): Promise<boolean> => {
    setChartLoading(true);
    setChartError(null);
    try {
      const r = await natureTeaser(b);
      setBirth(b);
      setKundali(r.kundali);
      setTeaser(r);
      setMessages([]);
      setAskError(null);
      return true;
    } catch (e) {
      setChartError(msg(e));
      return false;
    } finally {
      setChartLoading(false);
    }
  };

  const runAsk = async (b: BirthDetails, question: string, history: HistoryTurn[]) => {
    setAsking(true);
    setAskError(null);
    try {
      const r = await ask({ birth: b, question, history });
      setMessages((m) => [
        ...m,
        {
          id: nextId.current++,
          role: "assistant",
          content: r.answer,
          runId: r.run_id,
          refused: r.refused,
          declined: r.declined,
        },
      ]);
      if (r.balance) setMe((m) => (m ? { ...m, balance: r.balance! } : m));
    } catch (e) {
      setAskError(msg(e));
    } finally {
      setAsking(false);
    }
  };

  // Resume a pending ask after a login redirect: re-reveal (free) then send.
  const resumePending = async () => {
    const raw = sessionStorage.getItem(PENDING_KEY);
    if (!raw) return;
    sessionStorage.removeItem(PENDING_KEY);
    let p: PendingAsk;
    try {
      p = JSON.parse(raw) as PendingAsk;
    } catch {
      return;
    }
    const ok = await doReveal(p.birth);
    if (ok && p.question) {
      lastQ.current = p.question;
      setMessages((m) => [...m, { id: nextId.current++, role: "user", content: p.question }]);
      await runAsk(p.birth, p.question, []);
    }
  };

  // On load: who are we? Then resume any pending ask (post-Google-redirect).
  useEffect(() => {
    void (async () => {
      let m: MeResponse | null = null;
      try {
        m = await getMe();
        setMe(m);
      } catch {
        /* server unreachable; stay anonymous */
      }
      if (m?.authenticated) await resumePending();
    })();
  }, []);

  // Birth-form submit -> the FREE reveal, for everyone (S178, no gate here).
  const submitBirth = (b: BirthDetails) => {
    void doReveal(b);
  };

  const onLoggedIn = async () => {
    setShowLogin(false);
    try {
      const m = await getMe();
      setMe(m);
    } catch {
      /* ignore */
    }
    await resumePending();
  };

  const doLogout = async () => {
    try {
      await logout();
    } catch {
      /* ignore */
    }
    setMe((m) => (m ? { ...m, authenticated: false, user_id: null, balance: null } : m));
    // Clear the logged-in session's Q&A, but keep the free reveal on screen.
    setMessages([]);
    setAskError(null);
  };

  // Ask box send: login-gated (S176). Anonymous -> stash the question + open
  // the modal; the reveal they already see stays on screen.
  const send = (q: string) => {
    if (!birth) return;
    if (!me?.authenticated) {
      const pending: PendingAsk = { birth, question: q };
      sessionStorage.setItem(PENDING_KEY, JSON.stringify(pending));
      setShowLogin(true);
      return;
    }
    lastQ.current = q;
    const history = historyOf(messages);
    setMessages((m) => [...m, { id: nextId.current++, role: "user", content: q }]);
    void runAsk(birth, q, history);
  };

  const retry = () => {
    const q = lastQ.current;
    if (!q || !birth) return;
    void runAsk(birth, q, historyOf(messages.slice(0, -1)));
  };

  const credits = me?.balance?.remaining_credits;
  // Per-tab accent (the [data-tab] map in styles.css): Nature+Ask = teal,
  // Today = coral, Friendship = rose. Drives the whole frame's accent.
  const tabSlug = tab === "today" ? "today" : tab === "friendship" ? "friend" : tab === "marriage" ? "marriage" : "nature";

  return (
    <main className="app" data-tab={tabSlug}>
      <header className="app-header">
        <h1 className="wordmark">Astro<b>Universe</b></h1>
        <div className="auth-box">
          {me?.authenticated ? (
            <>
              {credits !== undefined && (
                <span className="credits" title="Free credits remaining">
                  {credits.toFixed(1)} credits
                </span>
              )}
              <button className="btn btn-ghost" onClick={doLogout}>
                Log out
              </button>
            </>
          ) : (
            <button className="btn btn-primary" onClick={() => setShowLogin(true)}>
              Log in / Sign up
            </button>
          )}
        </div>
      </header>

      <nav className="tabs" role="tablist">
        <button
          role="tab"
          aria-selected={tab === "ask"}
          className={tab === "ask" ? "tab active" : "tab"}
          onClick={() => setTab("ask")}
        >
          Your nature & chart
        </button>
        <button
          role="tab"
          aria-selected={tab === "today"}
          className={tab === "today" ? "tab active" : "tab"}
          onClick={() => setTab("today")}
        >
          Today
        </button>
        <button
          role="tab"
          aria-selected={tab === "friendship"}
          className={tab === "friendship" ? "tab active" : "tab"}
          onClick={() => setTab("friendship")}
        >
          Friendship compatibility
        </button>
        <button
          role="tab"
          aria-selected={tab === "marriage"}
          className={tab === "marriage" ? "tab active" : "tab"}
          onClick={() => setTab("marriage")}
        >
          Marriage compatibility
        </button>
      </nav>

      {tab === "ask" && (
        <>
          {!teaser && (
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
          )}
          <BirthForm
            onSubmit={submitBirth}
            loading={chartLoading}
            error={chartError}
            initial={birth ?? me?.profile ?? null}
          />
          {teaser && <RevealPanel teaser={teaser} />}
          {kundali && <ChartPanel kundali={kundali} />}
          {birth && teaser && (
            <Chat messages={messages} loading={asking} error={askError} onSend={send} onRetry={retry} />
          )}
        </>
      )}
      {tab === "today" && (
        <Today
            birth={(() => {
              const b = birth ?? me?.profile ?? null;
              return b && b.gender ? b : null; // gender is required by the API
            })()} onNeedBirth={() => setTab("ask")} />
      )}
      {tab === "friendship" && <Friendship selfBirth={birth ?? me?.profile ?? null} />}
      {tab === "marriage" && <Marriage selfBirth={birth ?? me?.profile ?? null} />}

      {showLogin && (
        <LoginGate me={me} onClose={() => setShowLogin(false)} onLoggedIn={onLoggedIn} />
      )}
      <footer className="legal-footer">
        <a href="/privacy" target="_blank" rel="noopener noreferrer">Privacy Policy</a>
        <span aria-hidden="true"> &middot; </span>
        <a href="/terms" target="_blank" rel="noopener noreferrer">Terms of Service</a>
      </footer>
    </main>
  );
}
