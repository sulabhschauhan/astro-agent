import type { TeaserResponse } from "../api";

/**
 * The free, pre-login "nature & behaviour" reveal (S178), restructured S178.2 to
 * an AstroSage-style multi-section reading: the LAYMAN prose lives in titled
 * section cards; the TECHNICAL chart details are segregated into their own panel
 * at the end (never mixed into the prose). The deep, sourced reading is the gated
 * Ask tab; this is the value-first teaser.
 */
export default function RevealPanel({ teaser }: { teaser: TeaserResponse }) {
  const sig = teaser.signature || {};
  const chartRows: Array<[string, string]> = [];
  if (sig.nakshatra)
    chartRows.push(["Moon nakshatra", `${sig.nakshatra}${sig.pada ? ` · pada ${sig.pada}` : ""}`]);
  if (sig.nakshatra_lord) chartRows.push(["Nakshatra lord", sig.nakshatra_lord]);
  if (sig.moon_sign) chartRows.push(["Moon sign", sig.moon_sign]);
  if (sig.ascendant)
    chartRows.push(["Ascendant", `${sig.ascendant}${sig.ascendant_lord ? ` (lord ${sig.ascendant_lord})` : ""}`]);
  if (sig.gana) chartRows.push(["Gana", sig.gana]);
  if (teaser.dasha?.mahadasha?.lord) {
    const md = teaser.dasha.mahadasha.lord;
    const ad = teaser.dasha.antardasha?.lord;
    chartRows.push(["Current period", ad ? `${md}–${ad}` : md]);
  }

  return (
    <div className="reveal">
      {teaser.headline && (
        <div className="card reveal-head">
          <p className="verdict reveal-headline">{teaser.headline}</p>
          <p className="reveal-fine">{teaser.disclaimer}</p>
        </div>
      )}

      {teaser.sections.map((s) => (
        <article className="card reveal-section" key={s.title}>
          <h3>{s.title}</h3>
          <p>{s.body}</p>
        </article>
      ))}

      {chartRows.length > 0 && (
        <details className="card reveal-chart">
          <summary>The chart behind this reading</summary>
          <dl className="chart-grid">
            {chartRows.map(([k, v]) => (
              <div className="chart-row" key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <p className="hint">
            These are the computed details the reading is drawn from — the astrology, kept
            separate from the plain read above.
          </p>
        </details>
      )}
    </div>
  );
}
