import type { ReactNode } from "react";
import FeedbackButtons from "./FeedbackButtons";

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  runId?: string;
  refused?: boolean;
  declined?: string;
}

// Tiny inline markdown: **bold**, *italic*, `code`.
function inline(text: string): ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) return <strong key={i}>{p.slice(2, -2)}</strong>;
    if (p.startsWith("`") && p.endsWith("`") && p.length > 2) return <code key={i}>{p.slice(1, -1)}</code>;
    if (p.startsWith("*") && p.endsWith("*") && p.length > 2) return <em key={i}>{p.slice(1, -1)}</em>;
    return p;
  });
}

function render(text: string): ReactNode[] {
  return text
    .split(/\n{2,}/)
    .filter((b) => b.trim())
    .map((block, i) => {
      const lines = block.split("\n");
      if (lines.every((l) => /^\s*[-*]\s+/.test(l))) {
        return (
          <ul key={i}>
            {lines.map((l, j) => (
              <li key={j}>{inline(l.replace(/^\s*[-*]\s+/, ""))}</li>
            ))}
          </ul>
        );
      }
      const h = /^(#{1,4})\s+(.*)$/.exec(block);
      if (h && lines.length === 1) return <h4 key={i}>{inline(h[2])}</h4>;
      return (
        <p key={i}>
          {lines.map((l, j) => (
            <span key={j}>
              {j > 0 && <br />}
              {inline(l)}
            </span>
          ))}
        </p>
      );
    });
}

export default function Message({ m }: { m: ChatMessage }) {
  if (m.role === "user") {
    return (
      <div className="msg user">
        <div className="bubble">{m.content}</div>
      </div>
    );
  }
  // Only a GENUINE refusal (no real answer) shows the "I can't answer that" head.
  // A declined SUB-capability (e.g. an exact child count) must NOT trigger it when
  // the interpreter still delivered a full answer -- that produced the contradictory
  // "I can't answer that" banner sitting on top of a complete reading.
  const hasAnswer = !!(m.content && m.content.trim());
  const cannot = (m.refused || !!m.declined) && !hasAnswer;
  return (
    <div className="msg assistant">
      <div className={`bubble${cannot ? " cannot" : ""}`}>
        {cannot && (
          <p className="cannot-title">
            I can't answer that{m.declined ? " — I don't compute that yet" : ""}.
          </p>
        )}
        {m.content && render(m.content)}
        {/* S179 TODO (mockup Ask screen): per-answer SOURCE CHIPS (BPHS/KP · "show
            the math") and tappable FOLLOW-UP suggestions are intentionally NOT built.
            They need interpreter data the expert-mode pipeline keeps INTERNAL (S141
            "citations internal") + a follow-ups field the API doesn't return. Add
            only once the API exposes them — never a pipeline/LLM call from here. */}
        {m.declined && !hasAnswer && m.declined !== m.content && <p className="declined-note">{m.declined}</p>}
        {m.runId && <FeedbackButtons runId={m.runId} />}
      </div>
    </div>
  );
}
