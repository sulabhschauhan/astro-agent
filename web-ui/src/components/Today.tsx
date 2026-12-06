import { useEffect, useState } from "react";
import { today, type BirthDetails, type TodayResponse } from "../api";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

// The client's LOCAL civil date, so "today" is the user's day, not the server's.
const localDate = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
};

/**
 * The Today tab (S178 Phase 3.1): a deterministic daily "weather for your chart"
 * card + a days-ahead strip + high-signal events. No forecast of events, ever.
 * Needs a chart, so it reuses the birth the user already entered (or their saved
 * profile); otherwise it points them at the nature tab.
 */
export default function Today({
  birth,
  onNeedBirth,
}: {
  birth: BirthDetails | null;
  onNeedBirth: () => void;
}) {
  const [data, setData] = useState<TodayResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!birth) return;
    let live = true;
    setLoading(true);
    setError(null);
    today(birth, localDate())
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
        <h2>Today</h2>
        <p className="sub">
          Add your birth details to see today read against your own chart — the sky today,
          not a generic horoscope.
        </p>
        <button className="btn btn-primary" onClick={onNeedBirth}>
          Enter your details
        </button>
      </section>
    );
  }

  if (loading && !data) return <section className="card"><p className="sub">Reading today's sky…</p></section>;
  if (error) return <section className="card"><p className="error" role="alert">{error}</p></section>;
  if (!data) return null;

  const { card, days_ahead, events } = data;
  let niceDate = data.date;
  try {
    niceDate = new Date(data.date + "T00:00:00").toLocaleDateString(undefined, {
      weekday: "long",
      day: "numeric",
      month: "long",
    });
  } catch {
    /* keep the ISO date */
  }

  return (
    <section className="today">
      <div className="card ident">
        <p className="lbl">Today · {niceDate}</p>
        <p className="verdict">{card.headline}</p>
        <p className="txt">{card.body}</p>
        <div className="act">
          <span className="tick">✓</span> {card.do}
        </div>
        {card.ease && (
          <div className="act ease-act">
            <span className="tick">→</span> Ease off: {card.ease}
          </div>
        )}
        {card.dasha_line && <p className="today-dasha">{card.dasha_line}</p>}
        <details className="today-why">
          <summary>Why this reading?</summary>
          <p>{card.why}</p>
        </details>
      </div>

      {days_ahead.length > 0 && (
        <>
          <p className="lbl today-ahead-label">The days ahead</p>
          <div className="week">
            {days_ahead.slice(0, 5).map((d) => (
              <div className="day" key={d.date} title={d.note}>
                <div className="dn">{d.weekday.toUpperCase()}</div>
                <div className={`dd q-${d.quality}`} aria-hidden="true" />
                <div className="dl">{d.area}</div>
              </div>
            ))}
          </div>
        </>
      )}

      {events.length > 0 && (
        <div className="card">
          <p className="lbl">Worth knowing</p>
          <ul className="events">
            {events.map((e, i) => (
              <li key={i} className={`event event-${e.kind}`}>
                {e.text}
              </li>
            ))}
          </ul>
        </div>
      )}

      <p className="muted-line today-disc">{data.disclaimer}</p>
    </section>
  );
}
