import { useEffect, useRef, useState, type FormEvent } from "react";
import { searchPlaces, type BirthDetails, type Gender, type PlaceCandidate } from "../api";
import GenderRadio from "./GenderRadio";

interface Props {
  onSubmit: (b: BirthDetails) => void;
  loading: boolean;
  error: string | null;
  initial: BirthDetails | null;
  /** Sidebar variant (post-reveal): terser copy, tighter spacing. */
  compact?: boolean;
  /** Override the idle submit-button text (e.g. on the Ask page). */
  submitLabel?: string;
  /** Override the footer note; null hides it. Ignored in compact mode. */
  note?: string | null;
}

export default function BirthForm({ onSubmit, loading, error, initial, compact, submitLabel, note }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [dob, setDob] = useState(initial?.dob ?? "");
  const [tob, setTob] = useState(initial?.tob ?? "");
  const [place, setPlace] = useState(initial?.place ?? "");
  const [sure, setSure] = useState(initial?.birth_time_confident ?? true);
  const [gender, setGender] = useState<Gender | "">(initial?.gender ?? "");

  // Place autocomplete: typed text -> standardized suggestions from the backend.
  const [suggestions, setSuggestions] = useState<PlaceCandidate[]>([]);
  const [searching, setSearching] = useState(false);
  const [chosen, setChosen] = useState<boolean>(!!initial?.place);
  const skipNext = useRef(false); // don't re-search right after a pick

  // Repopulate the fields when `initial` arrives/changes -- e.g. the birth is
  // restored after the Google-login reload, which happens AFTER first render,
  // so the useState seeds above would otherwise stay empty (S176 fix).
  useEffect(() => {
    if (!initial) return;
    setName(initial.name ?? "");
    setDob(initial.dob ?? "");
    setTob(initial.tob ?? "");
    setPlace(initial.place ?? "");
    setSure(initial.birth_time_confident ?? true);
    setGender(initial.gender ?? "");
    setChosen(!!initial.place);
    skipNext.current = true; // the programmatic setPlace must not fire a search
  }, [initial]);

  useEffect(() => {
    if (skipNext.current) {
      skipNext.current = false;
      return;
    }
    const q = place.trim();
    if (q.length < 3) {
      setSuggestions([]);
      return;
    }
    setSearching(true);
    const t = setTimeout(async () => {
      try {
        setSuggestions(await searchPlaces(q));
      } catch {
        setSuggestions([]);
      } finally {
        setSearching(false);
      }
    }, 350);
    return () => clearTimeout(t);
  }, [place]);

  const pick = (c: PlaceCandidate) => {
    skipNext.current = true;
    setPlace(c.display_name);
    setChosen(true);
    setSuggestions([]);
  };

  const onPlaceChange = (v: string) => {
    setPlace(v);
    setChosen(false);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!gender) return; // the <select required> blocks this too; belt and braces
    onSubmit({ name: name.trim(), dob, tob, place: place.trim(), birth_time_confident: sure, gender });
  };

  return (
    <form className={`card birth-form${compact ? " compact" : ""}`} onSubmit={submit}>
      <p className="lbl">{compact ? "Your details" : "Start free"}</p>
      <label>
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
      </label>
      <GenderRadio value={gender} onChange={setGender} name={compact ? "gender-side" : "gender-main"} />
      <div className="row">
        <label>
          Date of birth
          <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} required />
        </label>
        <label>
          Time of birth
          <input type="time" value={tob} onChange={(e) => setTob(e.target.value)} required />
        </label>
      </div>
      <label>
        Place of birth
        <div className="place-field">
          <input
            value={place}
            onChange={(e) => onPlaceChange(e.target.value)}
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
        {searching
          ? "Searching locations…"
          : chosen
            ? "✓ Standardized location selected."
            : "Pick a suggested location so the chart uses exact coordinates."}
      </p>
      <label className="check">
        <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />
        I'm sure of my birth time to the minute
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" disabled={loading}>
        {loading
          ? "Revealing your chart…"
          : error
            ? "Retry"
            : submitLabel ?? (compact ? "Update my reading →" : "Reveal my nature →")}
      </button>
      {!compact && note !== null && (
        <p className="form-note">{note ?? "Free. No login to see your reading."}</p>
      )}
    </form>
  );
}
