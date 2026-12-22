import {
  MessagePrimitive,
  type TextMessagePartComponent,
  type ToolCallMessagePartComponent,
} from "@assistant-ui/react";
import type { Source } from "../api";
import { useReview } from "../review";
import { PersonIcon } from "./Logo";

/** The guest's message, shown as the user turn of the thread. Once the draft arrives it is
 * marked with the language the assistant detected (`el` for Greek), so a screen reader reads
 * Greek with a Greek voice, as on the server-rendered screen. */
const GuestText: TextMessagePartComponent = ({ text }) => {
  const review = useReview();
  return <p className="guest-text" lang={review.outcome?.language}>{text}</p>;
};

export function GuestMessage() {
  return (
    <MessagePrimitive.Root className="card" aria-labelledby="guest-wrote">
      <h2 className="card-label" id="guest-wrote">What the guest wrote</h2>
      <MessagePrimitive.Parts components={{ Text: GuestText }} />
    </MessagePrimitive.Root>
  );
}

/** The draft, shown as the assistant's text part: editable, with three human actions. */
const DraftText: TextMessagePartComponent = () => {
  const review = useReview();
  if (review.decision) {
    const approved = review.decision.startsWith("Approved");
    return (
      <section className="card draft stack" aria-labelledby="draft-title" role="status">
        <h2 className="card-title" id="draft-title">{review.decision}</h2>
        {approved ? (
          <>
            <p className="hint">Copy this reply into your usual email or messaging system. It has
              not been sent.</p>
            <pre className="approved" lang={review.outcome?.language}>{review.editedReply}</pre>
          </>
        ) : (
          <p className="hint">Please reply to the guest yourself. Nothing has been sent.</p>
        )}
      </section>
    );
  }
  return (
    <section className="card draft stack" aria-labelledby="draft-title">
      <div className="card-head">
        <h2 className="card-title" id="draft-title">Draft reply</h2>
        <span className="hint">Edit freely before approving</span>
      </div>
      <textarea
        aria-labelledby="draft-title"
        lang={review.outcome?.language}
        rows={10}
        value={review.editedReply}
        onChange={(event) => review.setEditedReply(event.target.value)}
      />
      <div className="actions">
        <button type="button" className="btn primary" disabled={review.busy}
          onClick={() => void review.decide("approve")}>Approve reply</button>
        <button type="button" className="btn" disabled={review.busy}
          onClick={() => void review.decide("handover")}>Hand to a person</button>
        <button type="button" className="btn quiet" disabled={review.busy}
          onClick={() => void review.decide("reject")}>Reject</button>
      </div>
      <p className="hint">Approving shows the reply for you to copy and send yourself. This screen
        never sends anything to a guest.</p>
    </section>
  );
};

/** Custom tool UI: the passages the draft cites, as source cards. */
export const SourcesToolUI: ToolCallMessagePartComponent<{ sources: Source[] }> = ({ args }) => {
  const review = useReview();
  return (
  <section className="card sand sources" aria-labelledby="sources-title">
    <h2 className="card-title" id="sources-title">Where the answer comes from</h2>
    <p className="hint">Every sentence in the draft must come from the hotel's own information
      pack. The ID in square brackets in the draft points to its card here.</p>
    {(args.sources ?? []).map((source) => (
      <article className="source" key={source.id}>
        <div className="source-head">
          <span className="source-id">{source.id}</span>
          <strong>{source.title}</strong>
          {source.kind === "island" && (
            <span className="source-kind">General fact about Rhodes</span>
          )}
        </div>
        <p lang={review.outcome?.language}>{source.text}</p>
      </article>
    ))}
  </section>
  );
};

type HandOverArgs = { reason: string; reason_title: string; answered_by: string };

const ALWAYS_TO_A_PERSON = [
  "Payments", "Refunds", "Safety", "Complaints", "Medical needs", "Legal questions",
  "Opening hours, prices and tickets of real places", "Anything the pack does not cover",
];

/** Custom tool UI: a hand-over to a person, in the bougainvillea style, with no draft. */
export const HandOverToolUI: ToolCallMessagePartComponent<HandOverArgs> = ({ args }) => {
  const review = useReview();
  return (
    <div className="stack wide">
      <section className="handover" aria-labelledby="handover-title">
        <div className="handover-head">
          <PersonIcon />
          <div>
            <h2 id="handover-title">This one needs a member of staff</h2>
            <p>{args.reason}</p>
            <p>Nothing has been drafted. Please reply to the guest yourself or pass the message to
              a colleague.</p>
          </div>
        </div>
        <div className="facts">
          <div className="fact"><div className="fact-label">Why it was handed over</div>
            <div className="fact-value">{args.reason_title}</div></div>
          <div className="fact"><div className="fact-label">Who usually answers</div>
            <div className="fact-value">{args.answered_by}</div></div>
        </div>
        {review.decision ? (
          <p role="status"><strong>{review.decision}.</strong> Nothing has been sent.</p>
        ) : (
          <div className="actions">
            <button type="button" className="btn rose" disabled={review.busy}
              onClick={() => void review.decide("assign")}>
              Assign to the {args.answered_by.toLowerCase()}
            </button>
            <button type="button" className="btn rose-outline" disabled={review.busy}
              onClick={() => void review.decide("self")}>I'll answer it myself</button>
          </div>
        )}
      </section>
      <section className="card sand" aria-labelledby="always-title">
        <h2 className="card-label" id="always-title">Always handed to a person</h2>
        <div className="chips">
          {ALWAYS_TO_A_PERSON.map((label) => <span className="chip" key={label}>{label}</span>)}
        </div>
      </section>
    </div>
  );
};

export function AssistantMessage() {
  return (
    <MessagePrimitive.Root className="grid">
      <MessagePrimitive.Parts
        components={{
          Text: DraftText,
          tools: { by_name: { cite_sources: SourcesToolUI, hand_over: HandOverToolUI } },
        }}
      />
    </MessagePrimitive.Root>
  );
}
