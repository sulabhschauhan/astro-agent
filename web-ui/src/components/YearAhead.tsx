import { useEffect, useState } from "react";
import { yearAhead, type BirthDetails, type YearAheadResponse } from "../api";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

// The client's LOCAL civil date, so the solar year picked is the user's, not the
// server's (matches the Today tab).
const localDate = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
};

const niceDate = (iso?: string) => {
  if (!iso) return "";
  try {
    return new Date(iso + "T00:00:00").toLocaleDateString(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
};

/**
 * The Year Ahead tab: the Varshaphal (annual solar-return) overview, in plain
 * English. Deterministic view (governing theme, the life area in focus, a
 * forward-looking timeline) + an optional plain-English reading. No score, no
 * fixed fate. Reuses the birth the user already entered (or their saved profile).
 */
export default function YearAhead({
  birth,
  onNeedBirth,
}: {
  birth: BirthDetails | null;
  onNeedBirth: () => void;
}) {
  const [data, setData] = useState<YearAheadResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!birth) return;
    let live = true;
    setLoading(true);
    setError(null);
    yearAhead(birth, localDate())
      .then((d) => live && setData(d))
      .catch((e) => live && setError(msg(e)))
      .finally(() => live && setLoading(false));
    return () => {
      live = false;
    };
  }, [birth]);

  if (!birth) {
    return (
      <section className="card">
        <h2>Your year ahead</h2>
        <p className="sub">
          Add your birth details to see the themes your year emphasises — read from your
          own annual chart, not a generic forecast.
        </p>
        <button className="btn btn-primary" onClick={onNeedBirth}>
          Enter your details
        </button>
      </section>
    );
  }

  if (loading && !data)
    return (
      <section className="card">
        <p className="sub">Reading your year ahead…</p>
      </section>
    );
  if (error)
    return (
      <section className="card">
        <p className="error" role="alert">
          {error}
        </p>
      </section>
    );
  if (!data) return null;

  const { window: win, theme, focus_area: focus, periods, reading } = data;

  return (
    <section className="today">
      <div className="card ident">
        <p className="lbl">
          Your year ahead
          {win.start && win.end && (
            <>
              {" · "}
              {niceDate(win.start)} – {niceDate(win.end)}
            </>
          )}
        </p>
        {theme.gloss && <p className="verdict">This year leans into {theme.gloss}.</p>}
        {focus.gloss && (
          <p className="txt">
            <b>Most in focus:</b> {focus.gloss}.
          </p>
        )}
      </div>

      {reading?.sections?.length ? (
        <div className="card">
          {reading.sections.map((s, i) => (
            <div key={i} className="ya-section">
              <p className="lbl">{s.title}</p>
              <p className="txt">{s.body}</p>
            </div>
          ))}
        </div>
      ) : null}

      {periods.length > 0 && (
        <div className="card">
          <p className="lbl">The timeline through your year</p>
          <ul className="ya-timeline">
            {periods.map((p, i) => (
              <li key={i} className={`ya-period${p.phase === "current" ? " is-current" : ""}`}>
                <span className="ya-when">
                  {niceDate(p.start)} – {niceDate(p.end)}
                  {p.phase === "current" && <span className="ya-now"> · now</span>}
                </span>
                {p.gloss && <span className="ya-theme">{p.gloss}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}

      <p className="muted-line today-disc">{data.disclaimer}</p>
    </section>
  );
}
