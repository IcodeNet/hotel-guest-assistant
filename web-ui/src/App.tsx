import {
  AssistantRuntimeProvider,
  ComposerPrimitive,
  ThreadPrimitive,
  useExternalStoreRuntime,
  type AppendMessage,
  type ThreadMessageLike,
} from "@assistant-ui/react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  fetchSamples,
  recordReview,
  requestDraft,
  type Decision,
  type DraftResponse,
  type Sample,
} from "./api";
import { AssistantMessage, GuestMessage } from "./components/Messages";
import { Logo } from "./components/Logo";
import { ReviewContext, type ReviewState } from "./review";

/** Turn the API's outcome into an assistant turn: the draft text plus a tool part. */
export function outcomeToMessage(outcome: DraftResponse): ThreadMessageLike {
  if (outcome.status === "handover") {
    return {
      role: "assistant",
      id: "outcome",
      content: [{
        type: "tool-call",
        toolCallId: "hand-over",
        toolName: "hand_over",
        args: {
          reason: outcome.reason,
          reason_title: outcome.reason_title,
          answered_by: outcome.answered_by,
        },
        result: { drafted: false },
      }],
    };
  }
  return {
    role: "assistant",
    id: "outcome",
    content: [
      { type: "text", text: outcome.reply },
      {
        type: "tool-call",
        toolCallId: "sources",
        toolName: "cite_sources",
        args: { sources: outcome.sources },
        result: { cited: outcome.sources.map((s) => s.id) },
      },
    ],
  };
}

function textOf(message: AppendMessage): string {
  return message.content
    .map((part) => (part.type === "text" ? part.text : ""))
    .join("\n")
    .trim();
}

export function App() {
  const [samples, setSamples] = useState<Sample[]>([]);
  const [current, setCurrent] = useState<{ message: string; sample: Sample | null } | null>(null);
  const [outcome, setOutcome] = useState<DraftResponse | null>(null);
  const [editedReply, setEditedReply] = useState("");
  const [decision, setDecision] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Counts draft requests. If staff pick a second message while the first is still loading,
  // only the answer to the latest request is shown; a late answer to an earlier one is dropped.
  const latestRequest = useRef(0);

  useEffect(() => {
    fetchSamples().then(setSamples).catch((e: Error) => setError(e.message));
  }, []);

  async function draft(message: string, sample: Sample | null) {
    setCurrent({ message, sample });
    setOutcome(null);
    setDecision(null);
    setError(null);
    setRunning(true);
    const request = ++latestRequest.current;
    const isStale = () => request !== latestRequest.current;
    try {
      const result = await requestDraft(message);
      if (isStale()) return;
      setOutcome(result);
      setEditedReply(result.reply);
    } catch (e) {
      if (isStale()) return;
      setError((e as Error).message);
    } finally {
      if (!isStale()) setRunning(false);
    }
  }

  const messages = useMemo<ThreadMessageLike[]>(() => {
    if (!current) return [];
    const guest: ThreadMessageLike = { role: "user", id: "guest", content: current.message };
    return outcome ? [guest, outcomeToMessage(outcome)] : [guest];
  }, [current, outcome]);

  const runtime = useExternalStoreRuntime<ThreadMessageLike>({
    messages,
    isRunning: running,
    convertMessage: (message) => message,
    onNew: async (message) => draft(textOf(message), null),
  });

  const review: ReviewState = {
    outcome,
    editedReply,
    setEditedReply,
    busy,
    decision,
    decide: async (choice: Decision) => {
      if (!outcome) return;
      setBusy(true);
      try {
        const result = await recordReview({
          decision: choice,
          reply: editedReply,
          original: outcome.reply,
          sources: outcome.sources.map((s) => s.id),
        });
        setDecision(result.decision);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setBusy(false);
      }
    },
  };

  const sample = current?.sample ?? null;
  const language = current && /[\u0370-\u03ff\u1f00-\u1fff]/.test(current.message)
    ? "Greek" : "English";
  const forPerson = samples.filter((s) => s.for_person).length;

  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ReviewContext.Provider value={review}>
        <header className="topbar">
          <span className="brand">
            <Logo />
            <span>
              <span className="brand-name">Hotel Aster</span>
              <span className="brand-place">Lindos · Rhodes · Guest message desk</span>
            </span>
          </span>
          <div className="topbar-meta">
            <span className="demo-pill">Demo · fictional hotel · nothing is sent</span>
            <span className="who">Front desk: Eleni</span>
          </div>
        </header>
        <div className="layout">
          <main id="main">
            <div className="page-head">
              <div>
                <div className="eyebrow">
                  {sample ? `Guest message · ${sample.channel}` : "Guest message desk"}
                </div>
                <h1>{sample ? sample.subject : current ? "A guest message" : "Kalimera, Eleni"}</h1>
                <div className="meta">
                  {sample
                    ? `${sample.guest} · ${sample.room} · arrives ${sample.arrival} · writes in ${language}`
                    : current
                      ? `Writes in ${language}`
                      : "Pick a message to see its draft, or paste a new one."}
                </div>
              </div>
              <span className={outcome?.status === "handover" ? "badge person" : "badge"}>
                {running
                  ? "Drafting…"
                  : outcome?.status === "handover"
                    ? "Hand over to a person · nothing drafted"
                    : outcome
                      ? "Draft ready to check"
                      : "Nothing is sent from here"}
              </span>
            </div>

            {error && (
              <section className="handover" role="alert">
                <div className="handover-head"><div>
                  <h2>The assistant could not help with this one</h2>
                  <p>{error}</p>
                </div></div>
              </section>
            )}

            <ThreadPrimitive.Root className="thread">
              <ThreadPrimitive.Viewport className="stack">
                <ThreadPrimitive.Messages
                  components={{ UserMessage: GuestMessage, AssistantMessage }}
                />
              </ThreadPrimitive.Viewport>
              <ComposerPrimitive.Root className="card draft stack composer">
                <label htmlFor="composer-input" className="card-title">Guest message</label>
                <p className="hint" id="composer-hint">
                  Paste a message in English or Greek, or pick one from today's inbox.
                </p>
                <ComposerPrimitive.Input
                  id="composer-input"
                  aria-describedby="composer-hint"
                  rows={4}
                  placeholder="For example: Is breakfast included?"
                />
                <div className="actions">
                  <ComposerPrimitive.Send className="btn primary">Draft a reply</ComposerPrimitive.Send>
                </div>
              </ComposerPrimitive.Root>
            </ThreadPrimitive.Root>

            <p className="hint">
              Demo with a fictional hotel in Lindos, Rhodes. This screen never sends anything. A
              person approves, edits or rejects every draft, then copies an approved reply into the
              hotel's usual email or messaging system.
            </p>
          </main>

          <aside className="inbox" aria-label="Guest messages">
            <div className="inbox-head">
              <h2>Today</h2>
              <span>{samples.length} messages · {forPerson} for a person</span>
            </div>
            {samples.map((s) => (
              <button
                type="button"
                key={s.index}
                className="inbox-card"
                aria-current={sample?.index === s.index ? "true" : undefined}
                onClick={() => void draft(s.message, s)}
              >
                <span className="line1"><span>{s.guest} · {s.room}</span><span>{s.time}</span></span>
                <span className="subject">{s.subject}</span>
                <span className="preview">
                  {s.message.length > 44 ? `${s.message.slice(0, 42).trimEnd()}…` : s.message}
                </span>
                <span className={s.for_person ? "tag person" : "tag"}>
                  {s.for_person ? "For a person" : "Ready to draft"}
                </span>
              </button>
            ))}
            <p className="hint">Invented messages for the demo.</p>
          </aside>
        </div>
      </ReviewContext.Provider>
    </AssistantRuntimeProvider>
  );
}
