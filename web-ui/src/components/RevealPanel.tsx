import type { TeaserResponse } from "../api";

/**
 * Free pre-login "nature & behaviour" reveal (S179 mockup layout): ident hero →
 * nakshatra share card → "your chapter" (filled accent) → traits (2-col grid with
 * graha dots) → "chart behind this" (collapsible). Binds to real teaser props;
 * no illustrative data. The deep, sourced reading is the gated Ask tab.
 *
 * NOTE (S179): the North-Indian kundali SVG + "show the math" drawer are NOT built
 * here — the teaser payload carries `signature` + a formatted `kundali` string but
 * NOT structured planet/house positions the SVG needs. Per the restyle brief we
 * keep the existing chart block (the collapsible details grid) and flag it.
 */
const GRAHA_BY_TITLE: Record<string, string> = {
  Character: "--g-moon",
  "How you come across": "--g-sun",
  "Your mind": "--g-mercury",
  "Drive & energy": "--g-mars",
  "Love & connection": "--g-venus",
  "Purpose & direction": "--g-jupiter",
};

export default function RevealPanel({ teaser }: { teaser: TeaserResponse }) {
  const sig = teaser.signature || {};
  const anchors = teaser.anchors || [];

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
  if (sig.gana) chartRows.push(["Gana", sig.gana]);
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
    <div className="reveal">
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

      {chapter && (
        <div className="card chapter">
          <p className="lbl">Right now · your chapter</p>
          <p className="txt">{chapter.body}</p>
        </div>
      )}

      {traits.length > 0 && (
        <div className="grid2">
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
          <p className="hint">The computed details the reading is drawn from.</p>
        </details>
      )}
    </div>
  );
}
