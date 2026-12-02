import { useRef, useState } from "react";
import { ask, createChart, type BirthDetails, type HistoryTurn } from "./api";
import BirthForm from "./components/BirthForm";
import ChartPanel from "./components/ChartPanel";
import Chat from "./components/Chat";
import Friendship from "./components/Friendship";
import type { ChatMessage } from "./components/Message";

type Tab = "ask" | "friendship";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

const historyOf = (ms: ChatMessage[]): HistoryTurn[] =>
  ms.map((m) => ({ role: m.role, content: m.content }));

export default function App() {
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

  const submitBirth = async (b: BirthDetails) => {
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
    // The failed user turn is last in messages; history excludes it.
    void run(q, historyOf(messages.slice(0, -1)));
  };

  return (
    <main className="app">
      <header>
        <h1>Astrologer</h1>
        <p className="sub">Vedic astrology answers grounded in your computed chart.</p>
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
          <BirthForm onSubmit={submitBirth} loading={chartLoading} error={chartError} initial={birth} />
          {kundali && <ChartPanel kundali={kundali} />}
          {birth && kundali && (
            <Chat messages={messages} loading={asking} error={askError} onSend={send} onRetry={retry} />
          )}
        </>
      ) : (
        <Friendship />
      )}
    </main>
  );
}
