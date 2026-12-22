// The small JSON API added to the FastAPI app. Nothing here sends anything to a guest:
// /api/draft only drafts, and /api/review only records a staff decision.

export type Source = { id: string; title: string; text: string; kind: "hotel" | "island" };

export type DraftResponse = {
  status: "draft" | "handover";
  reply: string;
  reason_code: string;
  reason: string;
  reason_title: string;
  answered_by: string;
  language: "en" | "el";
  sources: Source[];
};

export type Sample = {
  index: number;
  guest: string;
  room: string;
  time: string;
  channel: string;
  arrival: string;
  subject: string;
  message: string;
  for_person: boolean;
};

/** A staff decision. Every one of these is made by a person, never by the assistant. */
export type Decision = "approve" | "reject" | "handover" | "assign" | "self";

export type ReviewResponse = { decision: string; sent: false };

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    let detail = "The assistant could not answer. Please reply by hand, or try again.";
    try {
      const data = (await response.json()) as { detail?: unknown };
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      // keep the plain message
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export async function fetchSamples(): Promise<Sample[]> {
  const response = await fetch("/api/samples");
  if (!response.ok) throw new Error("Could not load today's messages.");
  return (await response.json()) as Sample[];
}

export const requestDraft = (message: string) =>
  postJson<DraftResponse>("/api/draft", { message });

export const recordReview = (review: {
  decision: Decision;
  reply?: string;
  original?: string;
  sources?: string[];
}) => postJson<ReviewResponse>("/api/review", review);
