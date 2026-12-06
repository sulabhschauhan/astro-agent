import { useState, type ReactNode } from "react";
import type { TeaserResponse } from "../api";

/**
 * Free pre-login "nature & behaviour" reveal (Phase 2 layout).
 *
 * LAYMAN-FIRST: the default view is plain language only. The ident card leads
 * with a one-line summary + glossed anchors (each chart term translated); the
 * reading is single-column, bigger tiles. The TECHNICAL chart (computed rows +
 * ASCII kundali) is NOT shown by default — it lives behind a discreet
 * "See the chart behind this" link that opens a modal, for the curious and the
 * skeptical. On desktop a sticky side rail keeps the share card and a persistent
 * "Ask your chart" CTA one click away; on mobile those flow inline and the CTA
 * sits high in the column (plus the bottom tab bar).
 *
 * No visual kundali SVG yet — the teaser payload carries a formatted `kundali`
 * string but not structured planet/house positions (deferred backend item).
 */
const GRAHA_BY_TITLE: Record<string, string> = {
  Character: "--g-moon",
  "How you come across": "--g-sun",
  "Your mind": "--g-mercury",
  "Your mind & work": "--g-mercury",
  "Drive & energy": "--g-mars",
  "Love & connection": "--g-venus",
  "Love & relationships": "--g-venus",
  "Purpose & direction": "--g-jupiter",
};

export default function RevealPanel({
  teaser,
  onAsk,
  side,
}: {
  teaser: TeaserResponse;
  onAsk: () => void;
  /** The (editable) birth-details block, rendered at the top of the side column. */
  side?: ReactNode;
}) {
  const sig = teaser.signature || {};
  const anchors = teaser.anchors || [];
  const [showChart, setShowChart] = useState(false);

  const scSub = [sig.moon_sign && `Moon in ${sig.moon_sign}`, sig.nakshatra_lord && `ruled by ${sig.nakshatra_lord}`]
    .filter(Boolean)
    .join(" · ");

  const chapter = teaser.sections.find((s) => s.title === "Right now");
  const traits = teaser.sections.filter((s) => s.title !== "Right now");

  const chartRows: Array<[string, string]> = [];
  if (sig.nakshatra)
    chartRows.push(["Moon nakshatra", `${sig.nakshatra}${sig.pada ? ` · pada ${sig.pada}` : ""}`]);
  if (sig.nakshatra_lord) chartRows.push(["Nakshatra lord", sig.nakshatra_lord]);
  if (sig.moon_sign) chartRows.push(["Moon sign", sig.moon_sign]);
  if (sig.ascendant)
    chartRows.push(["Ascendant", `${sig.ascendant}${sig.ascendant_lord ? ` (lord ${sig.ascendant_lord})` : ""}`]);
  if (sig.gana) chartRows.push(["Gana (classical temperament group)", sig.gana]);
  if (teaser.dasha?.mahadasha?.lord) {
    const md = teaser.dasha.mahadasha.lord;
    const ad = teaser.dasha.antardasha?.lord;
    chartRows.push(["Current period", ad ? `${md}–${ad}` : md]);
  }

  const shareCard = async () => {
    const text = `My nakshatra: ${sig.nakshatra}${teaser.nakshatra_gloss ? ` — ${teaser.nakshatra_gloss}` : ""} Read your own chart, free, at AstroUniverse.`;
    try {
      if (navigator.share) await navigator.share({ text });
      else await navigator.clipboard?.writeText(text);
    } catch {
      /* user cancelled or unsupported */
    }
  };

  return (
    <div className="reveal-layout">
      <aside className="reveal-rail">
        {side}
        {sig.nakshatra && (
          <div className="sharecard">
            <span className="glyph" aria-hidden="true">✶</span>
            <div className="sc-label">My nakshatra</div>
            <div className="sc-nk">{sig.nakshatra}</div>
            {scSub && <div className="sc-sub">{scSub}</div>}
            {teaser.nakshatra_gloss && <div className="sc-gloss">{teaser.nakshatra_gloss}</div>}
            <button type="button" className="sc-btn" onClick={shareCard}>↗ Share card</button>
          </div>
        )}
        <button className="btn btn-primary rail-ask" onClick={onAsk}>
          Ask your chart →
        </button>
        {chartRows.length > 0 && (
          <button type="button" className="chart-link" onClick={() => setShowChart(true)}>
            See the chart behind this →
          </button>
        )}
      </aside>

      <div className="reveal-main">
        <div className="card ident">
          <p className="lbl">Your nature</p>
          <h2 className="h-big">What the stars say about you</h2>
          {teaser.summary && <p className="idline">{teaser.summary}</p>}
          {anchors.length > 0 && (
            <ul className="anchors">
              {anchors.map((a) => (
                <li key={a.term}>
                  <span className="anchor-term">{a.term}</span>
                  <span className="anchor-mean">{a.meaning}</span>
                </li>
              ))}
            </ul>
          )}
          <p className="muted-line">{teaser.disclaimer}</p>
        </div>

        {/* Mobile-only CTA, high in the column (desktop uses the sticky rail). */}
        <button className="btn btn-primary reveal-ask-mobile" onClick={onAsk}>
          Ask your chart anything →
        </button>

        {chapter && (
          <div className="card chapter">
            <p className="lbl">Right now · your chapter</p>
            <p className="txt">{chapter.body}</p>
          </div>
        )}

        {traits.length > 0 && (
          <div className="traits-col">
            {traits.map((s) => (
              <div className="trait" key={s.title}>
                <div className="tl">
                  <span className="gdot" style={{ background: `var(${GRAHA_BY_TITLE[s.title] ?? "--accent"})` }} />
                  {s.title}
                </div>
                <div className="tv">{s.body}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      {showChart && chartRows.length > 0 && (
        <div
          className="modal-backdrop"
          onClick={() => setShowChart(false)}
          role="dialog"
          aria-modal="true"
          aria-label="The chart behind this reading"
        >
          <div className="modal chart-modal" onClick={(e) => e.stopPropagation()}>
            <button className="modal-close" aria-label="Close" onClick={() => setShowChart(false)}>
              ×
            </button>
            <p className="lbl">The chart behind this reading</p>
            <p className="hint">The computed details your reading is drawn from.</p>
            <dl className="chart-grid">
              {chartRows.map(([k, v]) => (
                <div className="chart-row" key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            {teaser.kundali && (
              <details className="reveal-chart">
                <summary>Full kundali (positions)</summary>
                <pre>{teaser.kundali}</pre>
              </details>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
