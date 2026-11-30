import { useState, type FormEvent } from "react";
import type { BirthDetails } from "../api";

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

  const submit = (e: FormEvent) => {
    e.preventDefault();
    onSubmit({
      name: name.trim(),
      dob,
      tob,
      place: place.trim(),
      birth_time_confident: sure,
    });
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
        <input
          value={place}
          onChange={(e) => setPlace(e.target.value)}
          placeholder="City, Country"
          required
        />
      </label>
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
