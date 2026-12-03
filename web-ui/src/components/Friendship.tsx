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

const EMPTY: BirthDetails = {
  name: "",
  dob: "",
  tob: "",
  place: "",
  birth_time_confident: false,
};

const msg = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

// Both friendship forms are stashed across a Google login redirect so they are
// restored (and the tab is re-selected) on return -- mirrors the Ask form's
// PENDING_KEY (S176/S177).
export const FRIEND_PENDING_KEY = "astro_pending_friendship";

type FriendStash = { you: BirthDetails; friend: BirthDetails };

function readFriendStash(): FriendStash | null {
  try {
    const raw = sessionStorage.getItem(FRIEND_PENDING_KEY);
    return raw ? (JSON.parse(raw) as FriendStash) : null;
  } catch {
    return null;
  }
}

/** One person's birth fields, controlled by the parent. Includes the same
 * backend-backed place autocomplete the main form uses. */
function PersonFields({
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

function SignalCard({ s }: { s: Signal }) {
  return (
    <div className="signal">
      <div className="signal-head">
        <span className="signal-label">{s.label}</span>
        <span className={`badge badge-${s.valence}`}>{VALENCE_WORD[s.valence]}</span>
      </div>
      <p>{s.meaning}</p>
      {s.note && <p className="hint">{s.note}</p>}
    </div>
  );
}

function overlayText(o: OverlaySignal, nameA: string, nameB: string): string {
  const owner = o.from === "a" ? nameA : nameB; // whose planet
  const host = o.to === "a" ? nameA : nameB; // in whose chart
  const ord = o.house === 11 ? "11th" : o.house === 3 ? "3rd" : `${o.house}th`;
  return `${owner}'s ${o.planet} sits in ${host}'s ${ord} house — ${o.theme}.`;
}

export default function Friendship({
  authed,
  onNeedLogin,
  selfBirth,
}: {
  authed: boolean;
  onNeedLogin: () => void;
  selfBirth: BirthDetails | null;
}) {
  // Restore both forms from a pre-login stash (FRIEND_PENDING_KEY) so they
  // survive the Google redirect; otherwise seed "You" from the saved profile.
  const [you, setYou] = useState<BirthDetails>(
    () => readFriendStash()?.you ?? (selfBirth ? { ...selfBirth } : { ...EMPTY }),
  );
  const [friend, setFriend] = useState<BirthDetails>(() => readFriendStash()?.friend ?? { ...EMPTY });

  // Pre-fill "You" with the user's own saved details once they arrive (after the
  // /api/me fetch or a login), but only while the user hasn't typed their own --
  // never clobber in-progress edits (S176). "Friend" always starts blank. If a
  // stash was restored, treat "You" as already touched so the profile can't
  // clobber the restored values.
  const youTouched = useRef(readFriendStash() !== null);
  useEffect(() => {
    if (selfBirth && !youTouched.current && !you.name && !you.dob && !you.place) {
      setYou({ ...selfBirth });
    }
  }, [selfBirth]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FriendCompatResponse | null>(null);

  const ready =
    you.name && you.dob && you.tob && you.place && friend.name && friend.dob && friend.tob && friend.place;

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
    if (!authed) {
      // Stash both forms so they survive the Google login redirect, then gate.
      sessionStorage.setItem(FRIEND_PENDING_KEY, JSON.stringify({ you, friend }));
      onNeedLogin(); // login-gated (S176); friendship itself is free
      return;
    }
    await runCheck();
  };

  // After returning from a login redirect mid-friendship, auto-resume once we are
  // authenticated (friendship is a free deterministic call -- no credits spent).
  const resumed = useRef(false);
  useEffect(() => {
    if (resumed.current || !authed) return;
    if (!readFriendStash()) return;
    resumed.current = true;
    sessionStorage.removeItem(FRIEND_PENDING_KEY);
    void runCheck();
  }, [authed]);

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
        <div className="card friend-result">
          <p className="friend-headline">{result.headline}</p>
          <p className="friend-oneline">{result.one_line}</p>

          <h3>What's driving it</h3>
          <div className="signals">
            {result.core_signals.map((s) => (
              <SignalCard key={s.koota} s={s} />
            ))}
          </div>

          {result.secondary_signals.length > 0 && (
            <>
              <h3>Also worth noting</h3>
              <div className="signals">
                {result.secondary_signals.map((s) => (
                  <SignalCard key={s.koota} s={s} />
                ))}
              </div>
            </>
          )}

          {result.overlay_signals.length > 0 && (
            <>
              <h3>How you land in each other's world</h3>
              <ul className="overlays">
                {result.overlay_signals.map((o, i) => (
                  <li key={i}>✦ {overlayText(o, nameA, nameB)}</li>
                ))}
              </ul>
            </>
          )}

          {result.caveats.length > 0 && (
            <div className="bubble cannot caveats">
              {result.caveats.map((c, i) => (
                <p key={i}>{c}</p>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
