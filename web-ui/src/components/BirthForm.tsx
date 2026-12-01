import { useEffect, useRef, useState, type FormEvent } from "react";
import { searchPlaces, type BirthDetails, type PlaceCandidate } from "../api";

interface Props {
  onSubmit: (b: BirthDetails) => void;
  loading: boolean;
  error: string | null;
  initial: BirthDetails | null;
}

export default function BirthForm({ onSubmit, loading, error, initial }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [dob, setDob] = useState(initial?.dob ?? "");
  const [tob, setTob] = useState(initial?.tob ?? "");
  const [place, setPlace] = useState(initial?.place ?? "");
  const [sure, setSure] = useState(initial?.birth_time_confident ?? false);

  // Place autocomplete: typed text -> standardized suggestions from the backend.
  const [suggestions, setSuggestions] = useState<PlaceCandidate[]>([]);
  const [searching, setSearching] = useState(false);
  const [chosen, setChosen] = useState<boolean>(!!initial?.place);
  const skipNext = useRef(false); // don't re-search right after a pick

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
    onSubmit({ name: name.trim(), dob, tob, place: place.trim(), birth_time_confident: sure });
  };

  return (
    <form className="card birth-form" onSubmit={submit}>
      <h2>Birth details</h2>
      <label>
        Name
        <input value={name} onChange={(e) => setName(e.target.value)} required autoComplete="name" />
      </label>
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
        <div style={{ position: "relative" }}>
          <input
            value={place}
            onChange={(e) => onPlaceChange(e.target.value)}
            placeholder="Start typing a city, then pick a match"
            autoComplete="off"
            required
          />
          {suggestions.length > 0 && (
            <ul
              style={{
                listStyle: "none",
                margin: "2px 0 0",
                padding: 0,
                position: "absolute",
                zIndex: 10,
                left: 0,
                right: 0,
                background: "#fff",
                border: "1px solid #ccc",
                borderRadius: 6,
                boxShadow: "0 4px 12px rgba(0,0,0,0.12)",
                maxHeight: 220,
                overflowY: "auto",
              }}
            >
              {suggestions.map((c, i) => (
                <li key={`${c.display_name}-${i}`}>
                  <button
                    type="button"
                    onClick={() => pick(c)}
                    style={{
                      display: "block",
                      width: "100%",
                      textAlign: "left",
                      padding: "8px 10px",
                      background: "none",
                      border: "none",
                      cursor: "pointer",
                      font: "inherit",
                    }}
                  >
                    {c.display_name}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </label>
      <p className="hint" style={{ marginTop: 4, fontSize: "0.85em", opacity: 0.75 }}>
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
        {loading ? "Calculating chart…" : error ? "Retry" : "Calculate chart"}
      </button>
    </form>
  );
}
