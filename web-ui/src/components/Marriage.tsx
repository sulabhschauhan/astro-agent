import { useEffect, useRef, useState, type FormEvent } from "react";
import { marriageCheck, type BirthDetails, type MarriageCompatResponse } from "../api";
import { PersonFields } from "./Friendship";

const EMPTY: BirthDetails = {
  name: "",
  dob: "",
  tob: "",
  place: "",
  birth_time_confident: true,
  gender: "",
};

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export default function Marriage({ selfBirth }: { selfBirth: BirthDetails | null }) {
  // "You" auto-fills from the main-page birth / saved profile, same as Friendship.
  const [you, setYou] = useState<BirthDetails>(() => (selfBirth ? { ...selfBirth } : { ...EMPTY }));
  const [partner, setPartner] = useState<BirthDetails>(() => ({ ...EMPTY }));
  const [role, setRole] = useState<"groom" | "bride">("groom");
  // Default the classical role from "You" gender (male -> groom, female -> bride;
  // other -> leave the choice). Fires only when the gender changes, so a manual
  // override of the radio sticks until "You" gender is changed again.
  useEffect(() => {
    if (you.gender === "male") setRole("groom");
    else if (you.gender === "female") setRole("bride");
  }, [you.gender]);
  const youTouched = useRef(false);
  useEffect(() => {
    if (selfBirth && !youTouched.current && !you.name && !you.dob && !you.place) {
      setYou({ ...selfBirth });
    }
  }, [selfBirth]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<MarriageCompatResponse | null>(null);

  const ready =
    you.name && you.gender && you.dob && you.tob && you.place && partner.name && partner.gender && partner.dob && partner.tob && partner.place;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!ready) return;
    setLoading(true);
    setError(null);
    try {
      setResult(await marriageCheck({ you, partner, you_role: role }));
    } catch (err) {
      setError(msg(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="marriage">
      <form className="card" onSubmit={submit}>
        <h2>Marriage Compatibility (Guna Milan)</h2>
        <p className="sub">
          A classical marriage-matching system, best read for a committed partnership. It scores
          eight areas of harmony out of 36 — as a lens for reflection, never a verdict.
        </p>
        <div className="role-pick" role="radiogroup" aria-label="Your classical role">
          <span className="role-q">
            Classical matching counts one side as groom and one as bride. You are the:
          </span>
          <div className="role-options">
            <label className={`role-opt${role === "groom" ? " on" : ""}`}>
              <input type="radio" name="role" checked={role === "groom"} onChange={() => setRole("groom")} />
              Groom side
            </label>
            <label className={`role-opt${role === "bride" ? " on" : ""}`}>
              <input type="radio" name="role" checked={role === "bride"} onChange={() => setRole("bride")} />
              Bride side
            </label>
          </div>
        </div>
        <div className="two-people">
          <PersonFields
            title="You"
            value={you}
            onChange={(b) => {
              youTouched.current = true;
              setYou(b);
            }}
          />
          <PersonFields title="Your partner" value={partner} onChange={setPartner} />
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" disabled={loading || !ready}>
          {loading ? "Reading the charts…" : "See our Guna Milan"}
        </button>
      </form>

      {result && (
        <div className="marriage-result">
          <div className="card ident friend-ident">
            <p className="lbl">
              Guna Milan · {result.people.a?.name} &amp; {result.people.b?.name}
            </p>
            <div className="marriage-score">{result.headline}</div>
            <p className="muted-line">{result.one_line}</p>
            <p className="hint">{result.caveats[0]}</p>
          </div>

          <div className="card">
            <p className="lbl">The eight areas</p>
            {result.kootas.map((k) => (
              <div className="sig" key={k.koota}>
                <div className="sl">
                  {k.label}
                  <small>{k.line}</small>
                </div>
                <span className={`koota-score ${k.level === "mindful" ? "mindful" : ""}`}>
                  {k.score} / {k.max}
                </span>
              </div>
            ))}
          </div>

          <div className="card">
            <p className="lbl">Areas to be mindful of</p>
            {result.mindful_areas.length === 0 && (
              <p className="mangal-line">No classical flags came up in the eight areas.</p>
            )}
            {result.mindful_areas.map((m, i) => (
              <p className="mangal-line" key={i}>
                <strong>{m.label}</strong> — {m.line}
              </p>
            ))}
            {result.mangal.map((m, i) => (
              <p className="mangal-line" key={`m${i}`}>
                <strong>{m.who}</strong> — {m.line}
              </p>
            ))}
            {result.mangal_note && <p className="mangal-line">{result.mangal_note}</p>}
          </div>

          {result.caveats.length > 1 && (
            <div className="bubble cannot caveats">
              {result.caveats.slice(1).map((c, i) => (
                <p key={i}>{c}</p>
              ))}
            </div>
          )}
          <span className="chip mono method-chip">Ashtakoota · 36-point Guna Milan</span>
        </div>
      )}
    </section>
  );
}
