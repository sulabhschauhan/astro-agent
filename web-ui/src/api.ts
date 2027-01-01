export const API_BASE: string = (
  import.meta.env.VITE_API_BASE ?? "http://localhost:8000"
).replace(/\/+$/, "");

export interface BirthDetails {
  name: string;
  dob: string; // YYYY-MM-DD
  tob: string; // HH:MM
  place: string;
  birth_time_confident: boolean;
  // REQUIRED by the API. "" = not yet chosen in the UI (forms enforce a pick;
  // a request carrying "" is rejected 422 by the backend).
  gender: Gender | "";
}

export type Gender = "male" | "female" | "other";

export const GENDER_OPTIONS: { value: Gender; label: string }[] = [
  { value: "male", label: "Male" },
  { value: "female", label: "Female" },
  { value: "other", label: "Other" },
];

export interface ChartResponse {
  chart_id: string;
  kundali: string;
}

export interface NatureSignature {
  ascendant?: string | null;
  ascendant_lord?: string | null;
  moon_sign?: string | null;
  nakshatra?: string | null;
  pada?: number | null;
  nakshatra_lord?: string | null;
  gana?: string | null;
}

export interface DashaPeriod {
  lord?: string;
  start?: string;
  end?: string;
}

export interface NatureSection {
  title: string;
  body: string;
}

export interface NatureAnchor {
  term: string; // the chart term, e.g. "Vishakha Moon"
  meaning: string; // its plain-English gloss
}

// Free, pre-login nature reveal (S178).
export interface TeaserResponse {
  chart_id: string | null;
  kundali: string;
  headline: string | null;
  summary: string | null; // plain 1-line read
  anchors: NatureAnchor[]; // glossed chart terms
  nakshatra_gloss: string | null; // one-line nakshatra meaning
  signature: NatureSignature;
  sections: NatureSection[];
  dasha_line: string | null;
  dasha: { mahadasha?: DashaPeriod; antardasha?: DashaPeriod };
  disclaimer: string;
}

export interface HistoryTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AskRequest {
  birth: BirthDetails;
  question: string;
  history: HistoryTurn[];
}

export interface Balance {
  granted_credits: number;
  used_credits: number;
  remaining_credits: number;
  real_cost_usd_used: number;
  free_cap_usd: number;
  usd_per_credit: number;
}

export interface AskResponse {
  answer: string;
  run_id: string;
  chart_id: string;
  refused: boolean;
  declined: string;
  cost_usd?: number | null;
  balance?: Balance | null;
}

export interface MeResponse {
  authenticated: boolean;
  user_id: string | null;
  google_enabled: boolean;
  dev_login_enabled: boolean;
  balance: Balance | null;
  profile: BirthDetails | null; // the user's own saved birth details (pre-fill)
}

export interface FeedbackRequest {
  run_id: string;
  rating: "up" | "down" | string;
  reason?: string;
}

export interface PlaceCandidate {
  display_name: string;
  lat: number;
  lon: number;
}

export interface FriendCompatRequest {
  you: BirthDetails;
  friend: BirthDetails;
}

export type Valence = "strong" | "good" | "mixed" | "friction";

export interface Signal {
  koota: string;
  label: string;
  tier: "core" | "secondary";
  valence: Valence;
  meaning: string;
  note?: string;
}

export interface OverlaySignal {
  from: "a" | "b";
  to: "a" | "b";
  planet: string;
  house: number;
  theme: string;
}

export interface Person {
  name: string;
  moon_sign: string;
  nakshatra: string;
  ascendant: string;
  time_confident: boolean;
}

export interface FriendCompatResponse {
  headline: string;
  one_line: string;
  core_signals: Signal[];
  secondary_signals: Signal[];
  overlay_signals: OverlaySignal[];
  caveats: string[];
  people: { a?: Person; b?: Person };
  // S194: warm, number-free plain-English reading of the signals; null when off.
  reading: {
    sections: { title: string; body: string; valence?: Valence }[];
    model: string;
  } | null;
  run_id: string;
}

export interface MarriageCompatRequest {
  you: BirthDetails;
  partner: BirthDetails;
  you_role: "groom" | "bride";
}

export interface KootaRow {
  koota: string;
  label: string;
  covers: string;
  score: number;
  max: number;
  level: "supportive" | "partial" | "mindful";
  line: string;
}

export interface MarriageCompatResponse {
  headline: string;
  one_line: string;
  total_score: number;
  max_score: number;
  band: string;
  kootas: KootaRow[];
  mindful_areas: { label: string; line: string }[];
  mangal: { who: string; status: string; line: string }[];
  mangal_note: string | null;
  mangal_explainer: string | null;
  caveats: string[];
  people: { a?: Person; b?: Person };
  // S182 #4: grounded, non-fatalistic per-koota LLM reading; null when not enabled.
  // Each section is enriched (backend-owned) with the koota's score for inline display.
  reading: {
    sections: { title: string; body: string; label?: string; score?: number; max?: number; level?: string }[];
    cited_units: string[];
    model: string;
  } | null;
  run_id: string;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "include", // send/receive the session cookie (S176 auth)
    });
  } catch {
    throw new ApiError(`Could not reach the server at ${API_BASE}. Is it running?`, 0);
  }
  if (!res.ok) {
    let detail = "";
    try {
      const j = await res.json();
      detail = typeof j?.detail === "string" ? j.detail : JSON.stringify(j?.detail ?? j);
    } catch {
      /* non-JSON body */
    }
    throw new ApiError(`Server error ${res.status}${detail ? `: ${detail}` : ""}`, res.status);
  }
  return (await res.json()) as T;
}

export const health = () => request<{ status: string }>("/health");
export const createChart = (b: BirthDetails) => request<ChartResponse>("/api/chart", b);
export const natureTeaser = (b: BirthDetails) => request<TeaserResponse>("/api/teaser", b);

// Today / daily card (S178 Phase 3.1).
export type DayQuality = "good" | "steady" | "tender" | "low";
export interface TodayCard {
  headline: string;
  body: string;
  do: string;
  ease?: string | null;
  dasha_line?: string | null;
  why: string;
}
export interface DayAhead {
  date: string;
  weekday: string;
  quality: DayQuality;
  area: string;
  note: string;
}
export interface TodayEvent {
  kind: string;
  when?: string | null;
  text: string;
}
export interface TodayResponse {
  chart_id: string | null;
  date: string;
  card: TodayCard;
  days_ahead: DayAhead[];
  events: TodayEvent[];
  disclaimer: string;
}
export const today = (b: BirthDetails, as_of?: string) =>
  request<TodayResponse>("/api/today", { ...b, as_of });
export const ask = (r: AskRequest) => request<AskResponse>("/api/ask", r);

// Year Ahead (Varshaphal / annual solar-return). Login-gated, not credit-charged.
export interface YearAheadPeriod {
  lord: string;
  start: string;
  end: string;
  phase: "current" | "future";
  gloss?: string | null;
}
export interface YearAheadResponse {
  chart_id: string | null;
  year: number | null;
  window: { start?: string; end?: string };
  theme: { lord?: string; gloss?: string | null };
  focus_area: { house?: number; sign?: string; gloss?: string | null };
  periods: YearAheadPeriod[];
  disclaimer: string;
  // Plain-English reading of the view; null when the readings switch is off or
  // the call fails (the deterministic view above still stands).
  reading: { sections: { title: string; body: string }[]; model: string } | null;
  run_id: string;
}
export const yearAhead = (b: BirthDetails, as_of?: string) =>
  request<YearAheadResponse>("/api/year-ahead", { ...b, as_of });
export const sendFeedback = (r: FeedbackRequest) =>
  request<{ ok: boolean }>("/api/feedback", r);
export const searchPlaces = (q: string) =>
  request<PlaceCandidate[]>(`/api/places?q=${encodeURIComponent(q)}`);
export const marriageCheck = (r: MarriageCompatRequest) =>
  request<MarriageCompatResponse>("/api/marriage", r);
export const friendshipCheck = (r: FriendCompatRequest) =>
  request<FriendCompatResponse>("/api/friendship", r);

// ---- auth (S176) ----
export const getMe = () => request<MeResponse>("/api/me");
export const devLogin = (subject = "dev-user") =>
  request<{ authenticated: boolean; user_id: string; balance: Balance }>(
    "/api/auth/dev",
    { subject },
  );
export const logout = () => request<{ authenticated: boolean }>("/api/auth/logout", {});
// Google login is a full-page redirect (OAuth), not a fetch.
export const googleLoginUrl = () => `${API_BASE}/api/auth/login`;
