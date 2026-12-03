import { useEffect, useState } from "react";
import { today, type BirthDetails, type DayQuality, type TodayResponse } from "../api";

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

// The client's LOCAL civil date, so "today" is the user's day, not the server's.
const localDate = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate(),
  ).padStart(2, "0")}`;
};

const QUALITY_LABEL: Record<DayQuality, string> = {
  good: "Good",
  steady: "Steady",
  tender: "Gentle",
  low: "Low",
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

  return (
    <section className="today">
      <article className="card today-card">
        <p className="verdict today-headline">{card.headline}</p>
        <p className="today-body">{card.body}</p>
        <ul className="today-actions">
          <li className="do">
            <span aria-hidden="true">✓</span> {card.do}
          </li>
          {card.ease && (
            <li className="ease">
              <span aria-hidden="true">→</span> Ease off: {card.ease}
            </li>
          )}
        </ul>
        {card.dasha_line && <p className="today-dasha">{card.dasha_line}</p>}
        <details className="today-why">
          <summary>Why this reading?</summary>
          <p>{card.why}</p>
        </details>
        <p className="reveal-fine">{data.disclaimer}</p>
      </article>

      {days_ahead.length > 0 && (
        <article className="card today-ahead">
          <h3>The days ahead</h3>
          <div className="day-strip">
            {days_ahead.map((d) => (
              <div className={`day-chip q-${d.quality}`} key={d.date} title={d.note}>
                <span className="day-dow">{d.weekday}</span>
                <span className="day-dot" aria-hidden="true" />
                <span className="day-q">{QUALITY_LABEL[d.quality]}</span>
                <span className="day-note">{d.note}</span>
              </div>
            ))}
          </div>
          <p className="hint">
            A planning view, not a promise — the same chart and dates always read the same.
          </p>
        </article>
      )}

      {events.length > 0 && (
        <article className="card today-events">
          <h3>Worth knowing</h3>
          <ul className="events">
            {events.map((e, i) => (
              <li key={i} className={`event event-${e.kind}`}>
                {e.text}
              </li>
            ))}
          </ul>
        </article>
      )}
    </section>
  );
}
