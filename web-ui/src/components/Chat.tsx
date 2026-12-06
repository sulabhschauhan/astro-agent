import { useEffect, useRef, useState, type FormEvent } from "react";
import Message, { type ChatMessage } from "./Message";

interface Props {
  messages: ChatMessage[];
  loading: boolean;
  error: string | null;
  onSend: (q: string) => void;
  onRetry: () => void;
  hideIntro?: boolean; // the Ask page provides its own hero + starters
}

export default function Chat({ messages, loading, error, onSend, onRetry, hideIntro }: Props) {
  const [q, setQ] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [messages, loading, error]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const t = q.trim();
    if (!t || loading) return;
    setQ("");
    onSend(t);
  };

  return (
    <section className="card chat" aria-label="Conversation">
      {!hideIntro && <h2>Ask a question</h2>}
      <div className="messages" aria-live="polite">
        {messages.length === 0 && !hideIntro && <p className="hint">Ask anything about your chart.</p>}
        {messages.map((m) => (
          <Message key={m.id} m={m} />
        ))}
        {loading && <p className="hint">Thinking… answers can take several seconds.</p>}
        {error && (
          <div className="error" role="alert">
            {error} <button type="button" onClick={onRetry}>Retry</button>
          </div>
        )}
        <div ref={endRef} />
      </div>
      <form className="ask" onSubmit={submit}>
        <label className="sr-only" htmlFor="q">Your question</label>
        <input
          id="q"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="e.g. What does my current dasha period mean?"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !q.trim()}>Ask</button>
      </form>
    </section>
  );
}
