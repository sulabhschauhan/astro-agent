import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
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
import LoginGate from "./components/LoginGate";
import type { ChatMessage } from "./components/Message";

// The shared app state every page reads, handed down through the router Outlet
// (Phase 1 state-lift). It lives here in the layout so navigating between
// destinations never recomputes the chart or drops the Q&A in progress.
export interface AppCtx {
  me: MeResponse | null;
  birth: BirthDetails | null;
  teaser: TeaserResponse | null;
  kundali: string | null;
  chartLoading: boolean;
  chartError: string | null;
  submitBirth: (b: BirthDetails) => void;
  messages: ChatMessage[];
  asking: boolean;
  askError: string | null;
  send: (q: string) => void;
  retry: () => void;
  goAsk: () => void;
  goReveal: () => void;
  openLogin: () => void;
}

// Nav destinations, rendered twice: full labels in the desktop top bar, short
// labels in the mobile bottom bar (CSS decides which is visible). `end` keeps
// "/" active only on the exact path, not on every route.
const NAV = [
  { to: "/", label: "Your nature", short: "Nature", end: true },
  { to: "/ask", label: "Ask", short: "Ask", end: false },
  { to: "/today", label: "Today", short: "Today", end: false },
  { to: "/year", label: "Year ahead", short: "Year", end: false },
  { to: "/friends", label: "Friendship", short: "Friends", end: false },
  { to: "/match", label: "Marriage", short: "Match", end: false },
] as const;

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

const historyOf = (ms: ChatMessage[]): HistoryTurn[] =>
  ms.map((m) => ({ role: m.role, content: m.content }));

// A pending ASK (birth + question) is stashed across the Google login redirect
// so the question resumes automatically on return. The free reveal itself is
// never gated (S178), so only the question needs to survive a login.
const PENDING_KEY = "astro_pending_ask";
type PendingAsk = { birth: BirthDetails; question: string };

export default function App() {
  const navigate = useNavigate();
  const { pathname } = useLocation();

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

  // Resume a pending ask after a login redirect: re-reveal (free), land on the
  // Ask page, then send.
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
      navigate("/ask");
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

  // Wordmark = HOME: drop the reveal/session view so the entry form shows
  // again (birth kept so the form stays pre-filled), then go to "/".
  const goHome = () => {
    setTeaser(null);
    setKundali(null);
    setMessages([]);
    setAskError(null);
    setChartError(null);
    navigate("/");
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

  // Per-route accent (the [data-tab] map in styles.css): Nature + Ask = teal,
  // Today = coral, Friendship = rose, Marriage = crimson.
  const tabSlug = pathname.startsWith("/today")
    ? "today"
    : pathname.startsWith("/year")
      ? "year"
      : pathname.startsWith("/friends")
        ? "friend"
        : pathname.startsWith("/match")
          ? "marriage"
          : "nature";

  const ctx: AppCtx = {
    me,
    birth,
    teaser,
    kundali,
    chartLoading,
    chartError,
    submitBirth,
    messages,
    asking,
    askError,
    send,
    retry,
    goAsk: () => navigate("/ask"),
    goReveal: () => navigate("/"),
    openLogin: () => setShowLogin(true),
  };

  return (
    <div className="shell" data-tab={tabSlug}>
      <header className="topbar">
        <div className="topbar-inner">
          <button type="button" className="wordmark-link" onClick={goHome} aria-label="AstroUniverse home">
            <span className="wordmark">
              Astro<b>Universe</b>
            </span>
          </button>
          <nav className="topnav" aria-label="Primary">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end}>
                {n.label}
              </NavLink>
            ))}
          </nav>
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
        </div>
      </header>

      <main className="shell-main">
        <div className="view">
          <Outlet context={ctx} />
        </div>
      </main>

      <nav className="bottombar" aria-label="Primary (mobile)">
        {NAV.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end}>
            {n.short}
          </NavLink>
        ))}
      </nav>

      {showLogin && (
        <LoginGate me={me} onClose={() => setShowLogin(false)} onLoggedIn={onLoggedIn} />
      )}

      <footer className="legal-footer">
        <a href="/privacy" target="_blank" rel="noopener noreferrer">
          Privacy Policy
        </a>
        <span aria-hidden="true"> &middot; </span>
        <a href="/terms" target="_blank" rel="noopener noreferrer">
          Terms of Service
        </a>
      </footer>
    </div>
  );
}
