import type { TeaserResponse } from "../api";

/**
 * The free, pre-login "nature & behaviour" reveal (S178). A value-first hook:
 * a specific, non-Barnum read of the visitor's temperament BEFORE any login.
 * The deep, sourced interpretation lives behind the gated Ask box below it.
 */
export default function RevealPanel({ teaser }: { teaser: TeaserResponse }) {
  const sig = teaser.signature || {};
  const chips: string[] = [];
  if (sig.nakshatra) chips.push(`${sig.nakshatra}${sig.pada ? ` · pada ${sig.pada}` : ""}`);
  if (sig.moon_sign) chips.push(`Moon in ${sig.moon_sign}`);
  if (sig.ascendant) chips.push(`${sig.ascendant} rising`);
  if (sig.gana) chips.push(`${sig.gana} gana`);

  return (
    <section className="card reveal" aria-label="Your nature">
      {teaser.headline && <p className="verdict reveal-headline">{teaser.headline}</p>}

      {chips.length > 0 && (
        <div className="reveal-chips">
          {chips.map((c) => (
            <span className="reveal-chip" key={c}>
              {c}
            </span>
          ))}
        </div>
      )}

      {teaser.nature.length > 0 && (
        <div className="reveal-nature">
          {teaser.nature.map((s, i) => (
            <p key={i}>{s}</p>
          ))}
        </div>
      )}

      {teaser.dasha_line && <p className="reveal-dasha">{teaser.dasha_line}</p>}

      <p className="reveal-fine">{teaser.disclaimer}</p>
    </section>
  );
}
