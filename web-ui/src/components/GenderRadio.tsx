import { GENDER_OPTIONS, type Gender } from "../api";

/**
 * Inline radio-button gender picker. Replaces the full-width <select>, which
 * stretched the whole row and looked oversized for a 3-way choice. Three pill
 * options with clear gaps; a choice is required.
 *
 * `name` must be UNIQUE per instance: two pickers on one form (e.g. You /
 * partner on the Marriage page) are separate radio groups, so they must not
 * share a name or picking one would clear the other.
 */
export default function GenderRadio({
  value,
  onChange,
  name,
}: {
  value: Gender | "";
  onChange: (g: Gender) => void;
  name: string;
}) {
  return (
    <div className="gender-field">
      <span className="field-label">Gender</span>
      <div className="gender-opts" role="radiogroup" aria-label="Gender">
        {GENDER_OPTIONS.map((g) => (
          <label key={g.value} className={`gender-opt${value === g.value ? " on" : ""}`}>
            <input
              type="radio"
              name={name}
              value={g.value}
              checked={value === g.value}
              onChange={() => onChange(g.value)}
              required
            />
            {g.label}
          </label>
        ))}
      </div>
    </div>
  );
}
