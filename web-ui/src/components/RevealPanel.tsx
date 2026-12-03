import type { TeaserResponse } from "../api";

/**
 * The free, pre-login "nature & behaviour" reveal (S178; editorial layout S178.3).
 * Reads as ONE page, not a stack of notebook cells: a warm hero title ("What the
 * stars say about you"), the jargon identity line DEMOTED to a caption, then the
 * sections as sub-headed paragraphs inside a single reading panel, and the
 * technical chart details tucked into a collapsible at the end. The deep, sourced
 * reading is the gated Ask tab; this is the value-first teaser.
 */
export default function RevealPanel({ teaser }: { teaser: TeaserResponse }) {
  const sig = teaser.signature || {};

  // Jargon identity -> a small caption under the warm title, never the headline.
  const idBits: string[] = [];
  if (sig.nakshatra) idBits.push(`${sig.nakshatra} Moon`);
  if (sig.ascendant) idBits.push(`${sig.ascendant} rising`);
  if (sig.gana) idBits.push(`${sig.gana} nature`);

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
      <header className="card reveal-hero">
        <p className="reveal-eyebrow">Your nature</p>
        <h2 className="reveal-title">What the stars say about you</h2>
        {idBits.length > 0 && <p className="reveal-identity">{idBits.join("  ·  ")}</p>}
        <p className="reveal-fine">{teaser.disclaimer}</p>
      </header>

      {teaser.sections.length > 0 && (
        <div className="card reveal-reading">
          {teaser.sections.map((s) => (
            <section className="reveal-section" key={s.title}>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
            </section>
          ))}
        </div>
      )}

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
            The computed details the reading is drawn from — the astrology, kept separate
            from the plain read above.
          </p>
        </details>
      )}
    </div>
  );
}
