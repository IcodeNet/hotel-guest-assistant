import { createContext, useContext } from "react";
import type { Decision, DraftResponse } from "./api";

/** The draft under review, the staff member's edits, and the human decision buttons. */
export type ReviewState = {
  outcome: DraftResponse | null;
  editedReply: string;
  setEditedReply: (text: string) => void;
  decide: (decision: Decision) => Promise<void>;
  decision: string | null;
  busy: boolean;
};

export const ReviewContext = createContext<ReviewState | null>(null);

export function useReview(): ReviewState {
  const review = useContext(ReviewContext);
  if (!review) throw new Error("useReview must be used inside ReviewContext");
  return review;
}
