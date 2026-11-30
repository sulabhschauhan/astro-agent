import { useState } from "react";
import { sendFeedback } from "../api";

export default function FeedbackButtons({ runId }: { runId: string }) {
  const [sent, setSent] = useState<"up" | "down" | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const send = async (rating: "up" | "down") => {
    setBusy(true);
    setErr(null);
    try {
      await sendFeedback({ run_id: runId, rating });
      setSent(rating);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not send feedback.");
    } finally {
      setBusy(false);
    }
  };

  if (sent) return <p className="feedback-done">Thanks for the feedback.</p>;

  return (
    <div className="feedback">
      <span>Was this helpful?</span>
      <button type="button" disabled={busy} onClick={() => send("up")} aria-label="Helpful">
        👍
      </button>
      <button type="button" disabled={busy} onClick={() => send("down")} aria-label="Not helpful">
        👎
      </button>
      {err && <span className="error">{err}</span>}
    </div>
  );
}
