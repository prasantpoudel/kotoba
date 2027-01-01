import { useQuery, useQueryClient } from "@tanstack/react-query";
export type Chapter = {
  part: number;
  unit: number;
  count: number;
  through: number;
  locked: boolean;
  remaining: number;
};
export function chapterName(part: number, unit: number) {
  return (part ? "Part " + part + " · " : "") + "Chapter " + unit;
}
export type Deck = {
  chapters?: Chapter[];
  locked_words?: number;
  image_key: string | null;
  id: string;
  name: string;
  color: string;
  description: string;
  srs_enabled: boolean;
  total: number;
  learned: number;
  fresh: number;
  learning: number;
  due: number;
  daily_new_limit: number | null;
  daily_review_limit: number | null;
};
export type Word = {
  reader_due?: string | null;
  reader_known?: boolean;
  id: string;
  word: string;
  reading: string;
  meanings: string[];
  tags: string[];
  decks: string[];
  sources: string[];
  notes: string;
  part_of_speech: string;
  jlpt_level: string;
  examples: {
    id: string;
    japanese: string;
    english: string;
    reading?: string;
  }[];
  cards: {
    id: string;
    kind: string;
    state: number;
    suspended: boolean;
    due: string;
  }[];
};
export type Due = {
  scope?: string;
  phase?: "learn" | "practice" | "review";
  batch?: { size: number; remaining: number; learning: number; step: number };
  show_examples?: boolean;
  remaining: number;
  new: number;
  reviews: number;
  learning: number;
  next: string | null;
  done: number;
  elapsed: number;
  word?: Word;
  recall: number | null;
  card: {
    snapshot?: { stability: number; difficulty: number };
    repetitions: number;
    kind: string;
    version: number;
    card_id: string;
  };
  token: string;
  intervals: number[];
};
export type Stats = {
  total: number;
  accuracy: number | null;
  mature: number | null;
  learning: number | null;
  minutes: number;
  streak: number;
  longest: number;
  fresh: number;
  ratings: number[];
  states: number[];
  activity: { date: string; count: number }[];
  forecast: { date: string; count: number }[];
  hard: {
    card_id: string;
    word: string;
    reading: string;
    meanings: string[];
    lapses: number;
    difficulty: number;
  }[];
};
export const kinds = ["Recognition", "Reading", "Production"],
  states = ["New", "Learning", "Review", "Relearning"],
  ratings = ["Again", "Hard", "Good", "Easy"];
export function actorHeaders() {
  return {
    "X-Kotoba-Actor": encodeURIComponent(
      localStorage.getItem("kotobaActor") || "Local learner",
    ),
  };
}
export async function request<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const endpoint = path.split("?")[0];
  const r = await fetch("/api/v1/" + path, {
    method,
    headers: { "Content-Type": "application/json", ...actorHeaders() },
    body: JSON.stringify(data),
    cache: "no-store",
    signal: method === "GET" ? AbortSignal.timeout(15000) : undefined,
  }).catch((error: Error) => {
    throw Error(
      endpoint +
        " · " +
        (error.name === "TimeoutError"
          ? "Request timed out"
          : "Connection interrupted"),
    );
  });
  if (
    r.status === 401 ||
    r.status === 403 ||
    (r.redirected && r.headers.get("content-type")?.includes("text/html"))
  ) {
    throw Error(
      endpoint + " · Access denied or session expired. Reload to sign in.",
    );
  }
  if (method === "GET" && !r.ok) throw Error(endpoint + " · HTTP " + r.status);
  if (!r.ok) {
    const detail = (await r.json().catch(() => null))?.detail;
    throw Error(
      typeof detail === "string"
        ? detail
        : detail?.[0]?.msg ||
            "Unable to save. Check the connection and try again.",
    );
  }
  return r.json().catch(() => {
    throw Error(endpoint + " · Unexpected response (HTTP " + r.status + ")");
  });
}
export function useData<T>(path: string, enabled = true) {
  return useQuery({
    queryKey: [path],
    queryFn: () => request<T>(path),
    enabled,
    staleTime: 30000,
    refetchInterval: (q) => (q.state.status === "error" ? 15000 : 60000),
  }).data;
}
export function useSave() {
  const cache = useQueryClient();
  return async <T = unknown>(path: string, body?: unknown, method = "POST") => {
    const r = await request<T>(path, method, body);
    await cache.invalidateQueries();
    return r;
  };
}
export function split(s: string) {
  return s
    .split("|")
    .map((x) => x.trim())
    .filter(Boolean);
}
