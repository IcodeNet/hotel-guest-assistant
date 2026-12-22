import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

const SAMPLES = [
  {
    index: 0, guest: "Ms Hartley", room: "Room 12", time: "09:14", channel: "Email",
    arrival: "Thursday", subject: "Getting here from the airport",
    message: "Can you arrange a taxi from Rhodes airport?", for_person: false,
  },
  {
    index: 1, guest: "Mrs Lindqvist", room: "Room 9", time: "08:30", channel: "Email",
    arrival: "next week", subject: "Refund for a cancelled night",
    message: "Can we have a refund for the first night?", for_person: true,
  },
];

const DRAFT = {
  status: "draft", reply: "Reception books a private transfer. [TRANSFER-01]",
  reason_code: "", reason: "", reason_title: "", answered_by: "", language: "en",
  sources: [{
    id: "TRANSFER-01", title: "Airport transfers", kind: "hotel",
    text: "Rhodes Diagoras International Airport is about an hour's drive from Lindos.",
  }],
};

const HANDOVER = {
  status: "handover", reply: "", reason_code: "refund",
  reason: "The message is about refunds and compensation. A person must handle it.",
  reason_title: "Refunds and compensation", answered_by: "Reservations manager",
  language: "en", sources: [],
};

type Call = { url: string; body: unknown };
let calls: Call[];

beforeEach(() => {
  calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ url, body });
    const json = (data: unknown) => new Response(JSON.stringify(data), { status: 200 });
    if (url === "/api/samples") return json(SAMPLES);
    if (url === "/api/draft") return json(body.message.includes("refund") ? HANDOVER : DRAFT);
    if (url === "/api/review") {
      const labels: Record<string, string> = {
        approve: body.reply === body.original ? "Approved" : "Approved with edits",
        handover: "Handed to a person", reject: "Rejected", assign: "Marked for a colleague: pass it on yourself",
      };
      return json({ decision: labels[body.decision], sent: false });
    }
    return new Response("not found", { status: 404 });
  }));
});

afterEach(() => vi.unstubAllGlobals());

describe("assistant-ui review screen", () => {
  it("shows the guest message, the editable draft and its source card", async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /Getting here from the airport/ }));

    expect(
      await screen.findByText("Can you arrange a taxi from Rhodes airport?", { selector: "p.guest-text" }),
    ).toBeInTheDocument();
    const draft = await screen.findByRole("textbox", { name: "Draft reply" });
    expect(draft).toHaveValue(DRAFT.reply);

    const sources = screen.getByRole("region", { name: "Where the answer comes from" });
    expect(within(sources).getByText("TRANSFER-01")).toBeInTheDocument();
    expect(within(sources).getByText("Airport transfers")).toBeInTheDocument();

    expect(screen.getByRole("button", { name: "Approve reply" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hand to a person" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();
  });

  it("records an edited approval as a human decision and sends nothing", async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /Getting here from the airport/ }));
    const draft = await screen.findByRole("textbox", { name: "Draft reply" });
    await userEvent.type(draft, " See you soon.");
    await userEvent.click(screen.getByRole("button", { name: "Approve reply" }));

    expect(await screen.findByText("Approved with edits")).toBeInTheDocument();
    expect(screen.getByText(/It has\s+not been sent/)).toBeInTheDocument();
    const review = calls.find((c) => c.url === "/api/review");
    expect(review?.body).toMatchObject({
      decision: "approve", original: DRAFT.reply, sources: ["TRANSFER-01"],
    });
  });

  it("shows a hand-over in the bougainvillea card with no draft", async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /Refund for a cancelled night/ }));

    expect(await screen.findByText("This one needs a member of staff")).toBeInTheDocument();
    expect(screen.getByText("Reservations manager")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Draft reply" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Assign to the reservations manager" }));
    await waitFor(() => expect(
      screen.getByText("Marked for a colleague: pass it on yourself."),
    ).toBeInTheDocument());
    expect(screen.getByRole("status")).toHaveTextContent("Nothing has been sent.");
  });

  it("keeps the second message's draft when the first draft arrives late", async () => {
    // Hold the first draft request open until the second one has been answered.
    let releaseFirst: (response: Response) => void = () => {};
    const firstDraft = new Promise<Response>((resolve) => { releaseFirst = resolve; });
    const defaultFetch = globalThis.fetch;
    let draftCount = 0;
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (url === "/api/draft" && ++draftCount === 1) return firstDraft;
      return defaultFetch(url, init);
    }));

    render(<App />);
    await userEvent.click(await screen.findByRole("button", { name: /Getting here from the airport/ }));
    await userEvent.click(screen.getByRole("button", { name: /Refund for a cancelled night/ }));
    expect(await screen.findByText("This one needs a member of staff")).toBeInTheDocument();

    // The airport draft now arrives, after the refund hand-over: it must not replace it.
    releaseFirst(new Response(JSON.stringify(DRAFT), { status: 200 }));
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.getByText("This one needs a member of staff")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Draft reply" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Refund for a cancelled night");
  });

  it("marks a Greek message, its draft and its passages as Greek", async () => {
    const greekDraft = {
      ...DRAFT, language: "el", reply: "Το πάρκινγκ είναι δωρεάν [PARKING-01].",
      sources: [{ id: "PARKING-01", title: "Parking", kind: "hotel",
        text: "Το ξενοδοχείο έχει δωρεάν ιδιωτικό πάρκινγκ." }],
    };
    const defaultFetch = globalThis.fetch;
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) =>
      url === "/api/draft"
        ? new Response(JSON.stringify(greekDraft), { status: 200 })
        : defaultFetch(url, init)));

    render(<App />);
    await userEvent.type(await screen.findByRole("textbox", { name: "Guest message" }),
      "Υπάρχει πάρκινγκ;");
    await userEvent.click(screen.getByRole("button", { name: "Draft a reply" }));

    const draft = await screen.findByRole("textbox", { name: "Draft reply" });
    expect(draft).toHaveAttribute("lang", "el");
    expect(screen.getByText("Υπάρχει πάρκινγκ;", { selector: "p.guest-text" }))
      .toHaveAttribute("lang", "el");
    expect(screen.getByText("Το ξενοδοχείο έχει δωρεάν ιδιωτικό πάρκινγκ."))
      .toHaveAttribute("lang", "el");
  });
});
