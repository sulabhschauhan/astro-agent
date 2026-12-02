export const API_BASE: string = (
  import.meta.env.VITE_API_BASE ?? "http://localhost:8000"
).replace(/\/+$/, "");

export interface BirthDetails {
  name: string;
  dob: string; // YYYY-MM-DD
  tob: string; // HH:MM
  place: string;
  birth_time_confident: boolean;
}

export interface ChartResponse {
  chart_id: string;
  kundali: string;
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

export interface AskResponse {
  answer: string;
  run_id: string;
  chart_id: string;
  refused: boolean;
  declined: string;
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
  disclaimer: string;
  people: { a?: Person; b?: Person };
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
export const ask = (r: AskRequest) => request<AskResponse>("/api/ask", r);
export const sendFeedback = (r: FeedbackRequest) =>
  request<{ ok: boolean }>("/api/feedback", r);
export const searchPlaces = (q: string) =>
  request<PlaceCandidate[]>(`/api/places?q=${encodeURIComponent(q)}`);
export const friendshipCheck = (r: FriendCompatRequest) =>
  request<FriendCompatResponse>("/api/friendship", r);
