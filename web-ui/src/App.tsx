import { useEffect, useRef, useState } from "react";
import {
  ask,
  createChart,
  getMe,
  logout,
  type BirthDetails,
  type HistoryTurn,
  type MeResponse,
} from "./api";
import BirthForm from "./components/BirthForm";
import ChartPanel from "./components/ChartPanel";
import Chat from "./components/Chat";
import Friendship, { FRIEND_PENDING_KEY } from "./components/Friendship";
import LoginGate from "./components/LoginGate";
import type { ChatMessage } from "./components/Message";

type Tab = "ask" | "friendship";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

const historyOf = (ms: ChatMessage[]): HistoryTurn[] =>
  ms.map((m) => ({ role: m.role, content: m.content }));

// Pending birth is stashed across a Google login redirect so the reading
// resumes automatically on return.
const PENDING_KEY = "astro_pending_birth";

export default function App() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [showLogin, setShowLogin] = useState(false);
  const pendingBirth = useRef<BirthDetails | null>(null);

  const [birth, setBirth] = useState<BirthDetails | null>(null);
  const [kundali, setKundali] = useState<string | null>(null);
  const [chartLoading, setChartLoading] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const nextId = useRef(1);
  const lastQ = useRef<string | null>(null);

  const [tab, setTab] = useState<Tab>("ask");

  // Compute the chart (the real "proceed" step). Separated so it can run either
  // directly (already logged in) or after the login modal resolves.
  const computeChart = async (b: BirthDetails) => {
    setChartLoading(true);
    setChartError(null);
    try {
      const r = await createChart(b);
      setBirth(b);
      setKundali(r.kundali);
      setMessages([]);
      setAskError(null);
    } catch (e) {
      setChartError(msg(e));
    } finally {
      setChartLoading(false);
    }
  };

  // On load: who are we? And if we just came back from a Google login with a
  // pending birth, resume it.
  useEffect(() => {
    // Came back from a login redirect mid-friendship? Land on that tab so the
    // restored forms (and their auto-resume) are visible.
    if (sessionStorage.getItem(FRIEND_PENDING_KEY)) setTab("friendship");
    void (async () => {
      let m: MeResponse | null = null;
      try {
        m = await getMe();
        setMe(m);
      } catch {
        /* server unreachable; stay anonymous */
      }
      if (m?.authenticated) {
        const saved = sessionStorage.getItem(PENDING_KEY);
        if (saved) {
          sessionStorage.removeItem(PENDING_KEY);
          try {
            void computeChart(JSON.parse(saved) as BirthDetails);
          } catch {
            /* ignore malformed */
          }
        }
      }
    })();
  }, []);

  // Birth-form submit: login-gated (S176). Anonymous -> stash + open modal.
  const submitBirth = async (b: BirthDetails) => {
    if (!me?.authenticated) {
      pendingBirth.current = b;
      sessionStorage.setItem(PENDING_KEY, JSON.stringify(b)); // survive Google redirect
      setShowLogin(true);
      return;
    }
    await computeChart(b);
  };

  const onLoggedIn = async () => {
    setShowLogin(false);
    try {
      const m = await getMe();
      setMe(m);
    } catch {
      /* ignore */
    }
    const b = pendingBirth.current;
    pendingBirth.current = null;
    sessionStorage.removeItem(PENDING_KEY);
    if (b) await computeChart(b);
  };

  const doLogout = async () => {
    try {
      await logout();
    } catch {
      /* ignore */
    }
    setMe((m) => (m ? { ...m, authenticated: false, user_id: null, balance: null } : m));
    setBirth(null);
    setKundali(null);
    setMessages([]);
  };

  const run = async (question: string, history: HistoryTurn[]) => {
    if (!birth) return;
    setAsking(true);
    setAskError(null);
    try {
      const r = await ask({ birth, question, history });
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
      lastQ.current = null;
    } catch (e) {
      setAskError(msg(e));
    } finally {
      setAsking(false);
    }
  };

  const send = (q: string) => {
    const history = historyOf(messages);
    lastQ.current = q;
    setMessages((m) => [...m, { id: nextId.current++, role: "user", content: q }]);
    void run(q, history);
  };

  const retry = () => {
    const q = lastQ.current;
    if (!q) return;
    void run(q, historyOf(messages.slice(0, -1)));
  };

  const credits = me?.balance?.remaining_credits;

  return (
    <main className="app">
      <header className="app-header">
        <div>
          <h1>Astrologer</h1>
          <p className="sub">Vedic astrology answers grounded in your computed chart.</p>
        </div>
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
          Ask about your chart
        </button>
        <button
          role="tab"
          aria-selected={tab === "friendship"}
          className={tab === "friendship" ? "tab active" : "tab"}
          onClick={() => setTab("friendship")}
        >
          Friendship compatibility
        </button>
      </nav>

      {tab === "ask" ? (
        <>
          <BirthForm
            onSubmit={submitBirth}
            loading={chartLoading}
            error={chartError}
            initial={birth ?? me?.profile ?? null}
          />
          {kundali && <ChartPanel kundali={kundali} />}
          {birth && kundali && (
            <Chat messages={messages} loading={asking} error={askError} onSend={send} onRetry={retry} />
          )}
        </>
      ) : (
        <Friendship
          authed={!!me?.authenticated}
          onNeedLogin={() => setShowLogin(true)}
          selfBirth={me?.profile ?? null}
        />
      )}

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
