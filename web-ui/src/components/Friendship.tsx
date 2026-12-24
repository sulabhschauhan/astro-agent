import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  friendshipCheck,
  searchPlaces,
  type BirthDetails,
  type FriendCompatResponse,
  type OverlaySignal,
  type PlaceCandidate,
  type Signal,
  type Valence,
} from "../api";
import GenderRadio from "./GenderRadio";

const EMPTY: BirthDetails = {
  name: "",
  dob: "",
  tob: "",
  place: "",
  birth_time_confident: true,
  gender: "",
};

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

// Friendship is FREE and no longer login-gated (S178 GATE #4), so there is no
// login redirect to survive -- the old FRIEND_PENDING_KEY stash is gone.

/** One person's birth fields, controlled by the parent. Includes the same
 * backend-backed place autocomplete the main form uses. */
export function PersonFields({
  title,
  value,
  onChange,
}: {
  title: string;
  value: BirthDetails;
  onChange: (b: BirthDetails) => void;
}) {
  const [suggestions, setSuggestions] = useState<PlaceCandidate[]>([]);
  const [chosen, setChosen] = useState<boolean>(!!value.place);
  const skipNext = useRef(false);

  useEffect(() => {
    if (skipNext.current) {
      skipNext.current = false;
      return;
    }
    const q = value.place.trim();
    if (q.length < 3) {
      setSuggestions([]);
      return;
    }
    const t = setTimeout(async () => {
      try {
        setSuggestions(await searchPlaces(q));
      } catch {
        setSuggestions([]);
      }
    }, 350);
    return () => clearTimeout(t);
  }, [value.place]);

  const set = (patch: Partial<BirthDetails>) => onChange({ ...value, ...patch });

  const pick = (c: PlaceCandidate) => {
    skipNext.current = true;
    setChosen(true);
    setSuggestions([]);
    set({ place: c.display_name });
  };

  return (
    <fieldset className="person-fields">
      <legend>{title}</legend>
      <label>
        Name
        <input value={value.name} onChange={(e) => set({ name: e.target.value })} required />
      </label>
      <GenderRadio
        value={value.gender}
        onChange={(g) => set({ gender: g })}
        name={`gender-${title.replace(/\s+/g, "-")}`}
      />
      <div className="row">
        <label>
          Date of birth
          <input type="date" value={value.dob} onChange={(e) => set({ dob: e.target.value })} required />
        </label>
        <label>
          Time of birth
          <input type="time" value={value.tob} onChange={(e) => set({ tob: e.target.value })} required />
        </label>
      </div>
      <label>
        Place of birth
        <div className="place-field">
          <input
            value={value.place}
            onChange={(e) => {
              setChosen(false);
              set({ place: e.target.value });
            }}
            placeholder="Start typing a city, then pick a match"
            autoComplete="off"
            required
          />
          {suggestions.length > 0 && (
            <ul className="place-suggest">
              {suggestions.map((c, i) => (
                <li key={`${c.display_name}-${i}`}>
                  <button type="button" onClick={() => pick(c)}>
                    {c.display_name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </label>
      <p className="hint">
        {chosen ? "✓ Standardized location selected." : "Pick a suggested location for exact coordinates."}
      </p>
      <label className="check">
        <input
          type="checkbox"
          checked={value.birth_time_confident}
          onChange={(e) => set({ birth_time_confident: e.target.checked })}
        />
        Birth time known to the minute
      </label>
    </fieldset>
  );
}

const VALENCE_WORD: Record<Valence, string> = {
  strong: "Strong",
  good: "Good",
  mixed: "Mixed",
  friction: "Needs effort",
};

function SignalRow({ s }: { s: Signal }) {
  return (
    <div className="sig">
      <div className="sl">
        {s.label}
        <small>
          {s.meaning}
          {s.note ? ` — ${s.note}` : ""}
        </small>
      </div>
      <span className={`badge badge-${s.valence}`}>{VALENCE_WORD[s.valence]}</span>
    </div>
  );
}

function overlayText(o: OverlaySignal, nameA: string, nameB: string): string {
  const owner = o.from === "a" ? nameA : nameB; // whose planet
  const host = o.to === "a" ? nameA : nameB; // in whose chart
  const ord = o.house === 11 ? "11th" : o.house === 3 ? "3rd" : `${o.house}th`;
  return `${owner}'s ${o.planet} sits in ${host}'s ${ord} house — ${o.theme}.`;
}

export default function Friendship({ selfBirth }: { selfBirth: BirthDetails | null }) {
  // Seed "You" from the saved profile (if logged in); "Friend" starts blank.
  const [you, setYou] = useState<BirthDetails>(() => (selfBirth ? { ...selfBirth } : { ...EMPTY }));
  const [friend, setFriend] = useState<BirthDetails>(() => ({ ...EMPTY }));

  // Pre-fill "You" with the user's own saved details once they arrive (after the
  // /api/me fetch or a login), but only while the user hasn't typed their own --
  // never clobber in-progress edits (S176). "Friend" always starts blank.
  const youTouched = useRef(false);
  useEffect(() => {
    if (selfBirth && !youTouched.current && !you.name && !you.dob && !you.place) {
      setYou({ ...selfBirth });
    }
  }, [selfBirth]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FriendCompatResponse | null>(null);

  const ready =
    you.name && you.gender && you.dob && you.tob && you.place && friend.name && friend.gender && friend.dob && friend.tob && friend.place;

  const runCheck = async () => {
    setLoading(true);
    setError(null);
    try {
      setResult(await friendshipCheck({ you, friend }));
    } catch (err) {
      setError(msg(err));
    } finally {
      setLoading(false);
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!ready) return;
    await runCheck();
  };

  const nameA = result?.people?.a?.name || "You";
  const nameB = result?.people?.b?.name || "Your friend";

  return (
    <section className="friendship">
      <form className="card" onSubmit={submit}>
        <h2>Friendship compatibility</h2>
        <p className="sub">
          A platonic reading from both charts — mental rapport, temperament and the ways you land in
          each other's world. It is deliberately different from a romantic match, and shows no score.
        </p>
        <div className="two-people">
          <PersonFields
            title="You"
            value={you}
            onChange={(b) => {
              youTouched.current = true;
              setYou(b);
            }}
          />
          <PersonFields title="Your friend" value={friend} onChange={setFriend} />
        </div>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" disabled={loading || !ready}>
          {loading ? "Reading the charts…" : "See our friendship"}
        </button>
      </form>

      {result && (
        <div className="friend-result">
          <div className="card ident friend-ident">
            <div className="avatars">
              <div className="av">{(nameA[0] || "?").toUpperCase()}</div>
              <div className="av">{(nameB[0] || "?").toUpperCase()}</div>
            </div>
            <p className="lbl">Maitri · {nameA} &amp; {nameB}</p>
            <div className="arche">{result.one_line}</div>
            <p className="muted-line">{result.headline}</p>
          </div>

          {/* S194: when the plain-English reading is on, show it and suppress the
              deterministic signal/overlay cards (the reading already covers both,
              incl. a "Shared circles" section) -- mirrors Marriage, never repeat.
              Reuses the .marriage-reading CSS (per-tab accent auto-applies). */}
          {result.reading && result.reading.sections.length > 0 ? (
            <div className="card marriage-reading">
              <p className="lbl">What this friendship looks like</p>
              {result.reading.sections.map((s, i) => (
                <div className="reading-section" key={i}>
                  <h4><span>{s.title}</span></h4>
                  <p>{s.body}</p>
                </div>
              ))}
              <p className="hint">AI-written from your shared signals.</p>
            </div>
          ) : (
            <>
              <div className="card">
                {[...result.core_signals, ...result.secondary_signals].map((s) => (
                  <SignalRow key={s.koota} s={s} />
                ))}
              </div>

              {result.overlay_signals.length > 0 && (
                <div className="card">
                  <p className="lbl">How you land in each other's world</p>
                  <ul className="overlays">
                    {result.overlay_signals.map((o, i) => (
                      <li key={i}>✦ {overlayText(o, nameA, nameB)}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          {result.caveats.length > 0 && (
            <div className="bubble cannot caveats">
              {result.caveats.map((c, i) => (
                <p key={i}>{c}</p>
              ))}
            </div>
          )}

          {/* Method chip: the friendship's classical source (not per-user data). */}
          <span className="chip mono method-chip">BPHS · Graha Maitri</span>
        </div>
      )}
    </section>
  );
}
