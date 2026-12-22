"""The staff review screen. Run: python -m hotel_assistant.web (--fake: no Ollama needed)

A member of staff picks a guest message from the inbox, or pastes one, reads the draft and its
sources, then approves, edits, rejects or hands it to a person. Approving does not send
anything: staff copy the approved text into the hotel's own email or messaging system. The
screen keeps a short decision log in memory only, with no guest text in it, so no personal data
is stored by this demo.

The page is plain HTML rendered on the server, with one CSS block and no build step. The look
(Aegean blue, sand and bougainvillea, Commissioner and Noto Serif Display type) follows the
approved design for Hotel Aster in Lindos, Rhodes.
"""

from __future__ import annotations

import argparse
import logging
from dataclasses import dataclass
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import rules
from .assistant import GuestAssistant, Outcome
from .text import is_greek

log = logging.getLogger(__name__)

# Design tokens, from the approved design. Every text colour pair meets 4.5:1 contrast.
STYLE = """
:root {
  --ground: #FBF8F2; --ink: #12263A; --ink-2: #3E4F60; --muted: #5A6B7B;
  --aegean: #1F5F99; --aegean-pressed: #123F6B; --aegean-tint: #E3EEF7; --aegean-line: #C7DAEA;
  --sand: #F4EEE3; --sand-line: #E6DCCB; --white: #FFFFFF;
  --bougainvillea: #8C2350; --bougainvillea-tint: #F7E3EB; --bougainvillea-bg: #FFF8FA;
  --bougainvillea-line: #E9C3D3; --gold: #E7C98A; --night: #1C3854; --mist: #C9D6E2;
  --serif: 'Noto Serif Display', Georgia, serif;
  --sans: Commissioner, system-ui, sans-serif;
  --mono: ui-monospace, Menlo, monospace;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--ground); color: var(--ink); font-family: var(--sans);
       font-size: 15px; line-height: 1.5; }
a { color: var(--aegean); } a:hover { color: var(--aegean-pressed); }
h1, h2, h3 { margin: 0; }
.visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden;
                   clip: rect(0 0 0 0); white-space: nowrap; }
:focus-visible { outline: 3px solid var(--aegean); outline-offset: 2px; }

.topbar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
          gap: 16px; padding: 18px 32px; background: var(--ink); color: var(--ground); }
.brand { display: flex; align-items: center; gap: 14px; color: inherit; text-decoration: none; }
.brand:hover { color: inherit; }
.brand-name { display: block; font-family: var(--serif); font-size: 22px; font-weight: 600;
              letter-spacing: .02em; }
.brand-place { display: block; font-size: 12px; color: var(--mist); letter-spacing: .08em;
               text-transform: uppercase; }
.topbar-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: 13px; }
.demo-pill { padding: 6px 12px; border-radius: 999px; background: var(--night);
             color: var(--gold); }
.topbar-meta .who { color: var(--mist); }

.layout { display: flex; flex-wrap: wrap; min-height: calc(100vh - 76px); }
.inbox { order: -1; flex: 1 1 320px; max-width: 380px; border-right: 1px solid var(--sand-line);
         background: var(--sand); padding: 24px 16px; display: flex; flex-direction: column;
         gap: 10px; }
.inbox-head { display: flex; align-items: baseline; justify-content: space-between;
              padding: 0 8px 6px; gap: 8px; }
.inbox-head h2 { font-family: var(--serif); font-size: 20px; font-weight: 600; }
.inbox-head span { font-size: 13px; color: var(--muted); }
.inbox form { margin: 0; }
.inbox-card { all: unset; box-sizing: border-box; display: block; width: 100%; min-height: 44px;
              cursor: pointer; padding: 14px 16px; border-radius: 14px; background: transparent; }
.inbox-card:hover { background: rgba(255, 255, 255, .6); }
.inbox-card:focus-visible { outline: 3px solid var(--aegean); outline-offset: 2px; }
.inbox-card[aria-current="true"] { background: var(--white); box-shadow: 0 0 0 2px var(--aegean); }
.inbox-card .line1 { display: flex; justify-content: space-between; gap: 8px; font-size: 13px;
                     color: var(--muted); }
.inbox-card .subject { display: block; font-weight: 600; margin-top: 4px; color: var(--ink); }
.inbox-card .preview { display: block; font-size: 13px; color: var(--ink-2); margin-top: 2px; }
.inbox .hint { padding: 6px 8px; }
.tag { display: inline-block; margin-top: 8px; padding: 2px 10px; border-radius: 999px;
       font-size: 12px; font-weight: 600; background: var(--aegean-tint);
       color: var(--aegean-pressed); }
.tag.person { background: var(--bougainvillea-tint); color: var(--bougainvillea); }

main { flex: 999 1 560px; min-width: 0; padding: 28px 36px 40px; display: flex;
       flex-direction: column; gap: 22px; }
main.narrow { max-width: 1040px; margin: 0 auto; padding-top: 40px; }
.page-head { display: flex; flex-wrap: wrap; align-items: flex-start;
             justify-content: space-between; gap: 16px; }
.eyebrow { font-size: 13px; color: var(--muted); letter-spacing: .06em; text-transform: uppercase; }
.page-head h1 { margin-top: 4px; font-family: var(--serif); font-size: 32px; font-weight: 600;
                line-height: 1.2; }
.meta { margin-top: 6px; color: var(--ink-2); }
.badge { padding: 8px 14px; border-radius: 999px; background: var(--aegean-tint);
         color: var(--aegean-pressed); font-weight: 600; font-size: 13px; }
.badge.person { background: var(--bougainvillea-tint); color: var(--bougainvillea); }

.card { background: var(--white); border: 1px solid var(--sand-line); border-radius: 16px;
        padding: 20px 24px; }
.card.draft { border-color: var(--aegean-line); }
.card.sand { background: var(--sand); }
.stack { display: flex; flex-direction: column; gap: 14px; margin: 0; }
.card-label { margin: 0 0 8px; font-size: 14px; font-weight: 600; color: var(--muted); }
.card-title { font-family: var(--serif); font-size: 20px; font-weight: 600; }
.card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px;
             flex-wrap: wrap; }
.hint { font-size: 13px; color: var(--muted); margin: 0; }
.guest-text { margin: 0; font-size: 17px; line-height: 1.6; white-space: pre-line; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 22px; }

/* The field edge uses --muted: 5.39:1 against the field's #FBFDFF, above WCAG's 3:1 for
   the edge of a control (non-text contrast). */
textarea { width: 100%; font: inherit; border: 1px solid var(--muted); border-radius: 12px;
           padding: 14px 16px; font-size: 16px; line-height: 1.6; color: var(--ink);
           background: #FBFDFF; resize: vertical; }
.actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.btn { min-height: 46px; padding: 0 22px; border-radius: 12px; font: inherit; font-weight: 600;
       cursor: pointer; border: 1px solid var(--aegean); background: var(--white);
       color: var(--aegean); display: inline-flex; align-items: center; justify-content: center;
       text-decoration: none; }
.btn:hover { color: var(--aegean-pressed); border-color: var(--aegean-pressed); }
.btn.primary { border: 0; background: var(--aegean); color: var(--white); }
.btn.primary:hover, .btn.primary:active { background: var(--aegean-pressed); color: var(--white); }
.btn.quiet { border-color: #D5DFE8; color: var(--ink-2); font-weight: 400; }
.btn.rose { border: 0; background: var(--bougainvillea); color: var(--white); }
.btn.rose:hover { background: #6E1B3F; color: var(--white); }
.btn.rose-outline { border-color: var(--bougainvillea); color: var(--bougainvillea); }
.link-btn { display: inline-flex; align-items: center; min-height: 46px; padding: 0 12px;
            font-weight: 600; text-decoration: none; }

.sources { display: flex; flex-direction: column; gap: 12px; }
.source { background: var(--white); border-radius: 12px; padding: 14px 16px;
          border: 1px solid var(--sand-line); }
.source-head { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.source-id { font-family: var(--mono); font-size: 12px; padding: 3px 8px; border-radius: 6px;
             background: var(--aegean-tint); color: var(--aegean-pressed); }
.source-kind { font-size: 12px; color: var(--muted); }
.source p { margin: 8px 0 0; font-size: 14px; color: var(--ink-2); }

.stats { display: flex; flex-wrap: wrap; gap: 14px; }
.stat { flex: 1 1 200px; background: var(--white); border: 1px solid var(--sand-line);
        border-radius: 14px; padding: 14px 18px; }
.stat-label { font-size: 13px; color: var(--muted); }
.stat-value { font-size: 26px; font-weight: 700; }
.stat-value small { font-size: 14px; font-weight: 500; color: var(--muted); }

.handover { background: var(--bougainvillea-bg); border: 1px solid var(--bougainvillea-line);
            border-radius: 16px; padding: 24px 28px; display: flex; flex-direction: column;
            gap: 16px; }
.handover-head { display: flex; gap: 14px; align-items: flex-start; }
.handover-head svg { flex: none; margin-top: 2px; }
.handover-head h2 { font-family: var(--serif); font-size: 22px; font-weight: 600; }
.handover-head p { margin: 6px 0 0; color: var(--ink-2); }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }
.fact { background: var(--white); border-radius: 12px; padding: 14px 16px;
        border: 1px solid #F0D6E1; }
.fact-label { font-size: 13px; color: var(--muted); }
.fact-value { font-weight: 600; margin-top: 2px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { padding: 6px 14px; border-radius: 999px; background: var(--white);
        border: 1px solid var(--sand-line); }

table { border-collapse: collapse; width: 100%; font-size: 14px; margin-top: 8px; }
th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--sand-line); }
th { color: var(--muted); font-weight: 600; }
pre.approved { margin: 0; white-space: pre-wrap; font: inherit; font-size: 16px; line-height: 1.6; }

@media (max-width: 600px) {
  .topbar { padding: 14px 20px; }
  .brand svg { width: 32px; height: 32px; }
  .brand-name { font-size: 18px; }
  .brand-place { font-size: 11px; }
  .topbar-meta .who { display: none; }
  .layout { flex-direction: column; }
  .inbox { order: 2; max-width: none; flex-basis: auto; border-right: 0;
           border-top: 1px solid var(--sand-line); }
  main, main.narrow { order: 1; flex-basis: auto; padding: 20px; gap: 16px; }
  .page-head h1 { font-size: 24px; line-height: 1.25; }
  .eyebrow { font-size: 12px; }
  .card, .handover { padding: 14px 16px; border-radius: 14px; }
  .grid { grid-template-columns: 1fr; gap: 16px; }
  .actions { flex-direction: column; align-items: stretch; }
  .btn { min-height: 50px; width: 100%; }
  .link-btn { justify-content: center; }
  .guest-text { font-size: 16px; }
  .stat { flex-basis: 100%; }
}
"""

FONTS = (
    "<link rel='preconnect' href='https://fonts.googleapis.com'>"
    "<link rel='preconnect' href='https://fonts.gstatic.com' crossorigin>"
    "<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Commissioner:"
    "wght@400;500;600;700&family=Noto+Serif+Display:wght@500;600&display=swap'>"
)

LOGO = (
    "<svg width='40' height='40' viewBox='0 0 40 40' aria-hidden='true'>"
    "<circle cx='20' cy='20' r='19' fill='none' stroke='#E7C98A' stroke-width='1.5'/>"
    "<path d='M8 25c4-3 8-3 12 0s8 3 12 0' fill='none' stroke='#E7C98A' stroke-width='1.5'/>"
    "<path d='M8 30c4-3 8-3 12 0s8 3 12 0' fill='none' stroke='#7FB2D9' stroke-width='1.5'/>"
    "<circle cx='20' cy='15' r='4' fill='#E7C98A'/></svg>"
)

PERSON_ICON = (
    "<svg width='28' height='28' viewBox='0 0 24 24' fill='none' stroke='#8C2350' "
    "stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round' aria-hidden='true'>"
    "<circle cx='12' cy='8' r='4'/><path d='M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6'/></svg>"
)

NO_SEND = (
    "This screen never sends anything. A person approves, edits or rejects every draft, "
    "then copies an approved reply into the hotel's usual email or messaging system."
)


@dataclass(frozen=True)
class SampleMessage:
    """An invented guest message for the inbox, so the demo works without pasting anything."""

    guest: str
    room: str
    time: str
    channel: str
    arrival: str
    subject: str
    message: str

    @property
    def preview(self) -> str:
        return self.message if len(self.message) <= 44 else self.message[:42].rstrip() + "…"


# Every guest, room and message here is invented for the demo.
SAMPLES = [
    SampleMessage("Ms Hartley", "Room 12", "09:14", "Email", "Thursday",
                  "Getting here from the airport",
                  "Hello! We land at Rhodes airport at 18:40 on Thursday. What is the best way "
                  "to reach the hotel in Lindos, and can you arrange a taxi?"),
    SampleMessage("Κ. Παπαδόπουλος", "Room 4", "09:02", "WhatsApp", "Saturday",
                  "Πρωινό χωρίς γλουτένη",
                  "Καλημέρα! Υπάρχουν επιλογές χωρίς γλουτένη στο πρωινό;"),
    SampleMessage("Mr Okafor", "Room 21", "08:47", "Booking site", "today",
                  "Visiting the Acropolis of Lindos",
                  "Is the Acropolis of Lindos a long walk from the hotel? We have a young "
                  "child with us."),
    SampleMessage("Mrs Lindqvist", "Room 9", "08:30", "Email", "next week",
                  "Refund for a cancelled night",
                  "Our flight has changed and we now arrive a day late. Can we have a refund "
                  "for the first night, or move it to the end of our stay?"),
    SampleMessage("Ms Rossi", "Room 17", "08:12", "WhatsApp", "Friday",
                  "Day trip to Rhodes Old Town",
                  "Can we get to the Old Town of Rhodes by bus for a day trip?"),
    SampleMessage("Mr Demir", "Room 2", "07:55", "Email", "Sunday", "Medication fridge",
                  "I need to keep my insulin cold during our stay. Is there a fridge I can use?"),
]

# Who usually answers each kind of hand-over at the fictional hotel.
ANSWERED_BY = {
    "payment": "Reservations manager",
    "refund": "Reservations manager",
    "safety": "Duty manager",
    "complaint": "Duty manager",
    "medical": "Duty manager",
    "legal": "General manager",
}

REASON_TITLES = {
    "not_in_pack": "Not in the information pack",
    "no_citation": "The draft did not cite the pack",
    "live_details": "Hours, prices or tickets of a real place",
}

ALWAYS_TO_A_PERSON = [
    "Payments", "Refunds", "Safety", "Complaints", "Medical needs", "Legal questions",
    "Opening hours, prices and tickets of real places", "Anything the pack does not cover",
]

# The in-memory decision log keeps only the most recent decisions; older ones are dropped.
MAX_DECISIONS = 500

DECISIONS = {
    "approve": "Approved",
    "reject": "Rejected",
    "handover": "Handed to a person",
    # Nothing is sent to the colleague: the label says so, so the log does not overstate it.
    "assign": "Marked for a colleague: pass it on yourself",
    "self": "Answered by staff",
}


def lang_attr(text: str) -> str:
    """` lang='el'` for Greek text, so screen readers read it with a Greek voice.

    The page itself is marked English; this uses the same check the assistant uses to pick
    the reply language (any Greek letter means Greek)."""
    return " lang='el'" if is_greek(text) else ""


def reason_title(code: str) -> str:
    """A short, plain-English title for a hand-over reason code."""
    if code in rules.HANDOVER_CATEGORIES:
        return str(rules.HANDOVER_CATEGORIES[code]["label"])
    return REASON_TITLES.get(code, "Needs a person")


def _sample(index: str | None) -> SampleMessage | None:
    try:
        number = int(index or "")
    except ValueError:
        return None
    return SAMPLES[number] if 0 <= number < len(SAMPLES) else None


def _inbox(current: int | None) -> str:
    for_person = sum(1 for s in SAMPLES if rules.check(s.message))
    cards = []
    for i, s in enumerate(SAMPLES):
        tag = ("<span class='tag person'>For a person</span>" if rules.check(s.message)
               else "<span class='tag'>Ready to draft</span>")
        current_attr = " aria-current='true'" if i == current else ""
        el = lang_attr(s.message)
        cards.append(
            "<form method='post' action='/draft'>"
            f"<input type='hidden' name='message' value='{escape(s.message)}'>"
            f"<input type='hidden' name='sample' value='{i}'>"
            f"<button type='submit' class='inbox-card'{current_attr}>"
            f"<span class='line1'><span><span{lang_attr(s.guest)}>{escape(s.guest)}</span> · "
            f"{escape(s.room)}</span>"
            f"<span>{escape(s.time)}</span></span>"
            f"<span class='subject'{lang_attr(s.subject)}>{escape(s.subject)}</span>"
            f"<span class='preview'{el}>{escape(s.preview)}</span>{tag}</button></form>"
        )
    return (
        "<aside class='inbox' aria-label='Guest messages'>"
        "<div class='inbox-head'><h2>Today</h2>"
        f"<span>{len(SAMPLES)} messages · {for_person} for a person</span></div>"
        + "".join(cards)
        + "<p class='hint'>Invented messages for the demo. <a href='/'>Paste your own</a>.</p>"
        "</aside>"
    )


def _page(main: str, *, title: str, current: int | None = None, inbox: bool = True,
          narrow: bool = False) -> HTMLResponse:
    main_class = " class='narrow'" if narrow else ""
    return HTMLResponse(
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>{escape(title)} · Hotel Aster, Lindos</title>{FONTS}"
        f"<style>{STYLE}</style></head><body>"
        "<header class='topbar'><a class='brand' href='/'>" + LOGO + "<span>"
        "<span class='brand-name'>Hotel Aster</span>"
        "<span class='brand-place'>Lindos · Rhodes · Guest message desk</span></span></a>"
        "<div class='topbar-meta'>"
        "<span class='demo-pill'>Demo · fictional hotel · nothing is sent</span>"
        "<span class='who'>Front desk: Eleni</span></div></header>"
        "<div class='layout'>"
        f"<main id='main'{main_class}>{main}"
        f"<p class='hint'>Demo with a fictional hotel in Lindos, Rhodes. {NO_SEND}</p></main>"
        + (_inbox(current) if inbox else "")
        + "</div></body></html>"
    )


def _head(eyebrow: str, heading: str, meta: str, badge: str, *, person: bool = False) -> str:
    badge_class = "badge person" if person else "badge"
    return (
        "<div class='page-head'><div>"
        f"<div class='eyebrow'>{escape(eyebrow)}</div>"
        f"<h1{lang_attr(heading)}>{escape(heading)}</h1>"
        f"<div class='meta'>{escape(meta)}</div></div>"
        f"<span class='{badge_class}'>{escape(badge)}</span></div>"
    )


def _guest_card(message: str) -> str:
    return (
        "<section class='card' aria-labelledby='guest-wrote'>"
        "<h2 class='card-label' id='guest-wrote'>What the guest wrote</h2>"
        f"<p class='guest-text'{lang_attr(message)}>{escape(message)}</p></section>"
    )


def _sources(outcome: Outcome) -> str:
    greek = is_greek(outcome.message)
    el = " lang='el'" if greek else ""
    cards = "".join(
        "<article class='source'><div class='source-head'>"
        f"<span class='source-id'>{escape(p.id)}</span><strong>{escape(p.title)}</strong>"
        + ("<span class='source-kind'>General fact about Rhodes</span>" if p.is_island else "")
        + f"</div><p{el}>{escape(p.text_for(greek))}</p></article>"
        for p in outcome.citations
    )
    return (
        "<section class='card sand sources' aria-labelledby='sources-title'>"
        "<h2 class='card-title' id='sources-title'>Where the answer comes from</h2>"
        "<p class='hint'>Every sentence in the draft must come from the hotel's own "
        "information pack. The ID in square brackets in the draft points to its card here.</p>"
        f"{cards}</section>"
    )


def _context(message: str, sample: SampleMessage | None) -> tuple[str, str, str]:
    language = "Greek" if is_greek(message) else "English"
    if sample:
        return (
            f"Guest message · {sample.channel}",
            sample.subject,
            f"{sample.guest} · {sample.room} · arrives {sample.arrival} · writes in {language}",
        )
    return "Guest message · pasted", "A guest message", f"Writes in {language}"


WEB_UI_DIST = Path(__file__).resolve().parent.parent / "web-ui" / "dist"


class DraftRequest(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class SourceOut(BaseModel):
    id: str
    title: str
    text: str
    kind: str


class DraftResponse(BaseModel):
    """What the assistant-ui screen shows: a draft with its sources, or a hand-over."""

    status: Literal["draft", "handover"]
    reply: str
    reason_code: str
    reason: str
    reason_title: str
    answered_by: str
    language: Literal["en", "el"]
    sources: list[SourceOut]


class ReviewRequest(BaseModel):
    decision: Literal["approve", "reject", "handover", "assign", "self"]
    reply: str = ""
    original: str = ""
    # A draft cites a handful of passages; more than 20 IDs is not a real review, so the API
    # refuses it (422, invalid request) rather than log it.
    sources: list[str] = Field(default=[], max_length=20)


class ReviewResponse(BaseModel):
    decision: str
    sent: Literal[False] = False  # nothing is ever sent


def _draft_response(outcome: Outcome) -> DraftResponse:
    greek = is_greek(outcome.message)
    return DraftResponse(
        status=outcome.status,
        reply=outcome.reply,
        reason_code=outcome.reason_code,
        reason=outcome.reason,
        reason_title=reason_title(outcome.reason_code) if outcome.status == "handover" else "",
        answered_by=ANSWERED_BY.get(outcome.reason_code, "Front desk")
        if outcome.status == "handover" else "",
        language="el" if greek else "en",
        sources=[SourceOut(id=p.id, title=p.title, text=p.text_for(greek), kind=p.kind)
                 for p in outcome.citations],
    )


def create_app(assistant: GuestAssistant) -> FastAPI:
    app = FastAPI(title="Hotel guest message assistant")
    app.state.decisions = []  # metadata only: time, decision, source IDs. No guest text.
    # Only IDs that exist in the information pack are ever logged, so a crafted form cannot
    # put guest text (or anything else) into the log.
    app.state.passage_ids = set(getattr(assistant, "passages", {}))

    # JSON API for the assistant-ui screen in web-ui/. Approving, handing over and rejecting
    # stay human actions: these endpoints only draft and record a decision; nothing is sent.
    @app.get("/api/samples")
    def api_samples() -> list[dict[str, object]]:
        return [
            {"index": i, "guest": s.guest, "room": s.room, "time": s.time,
             "channel": s.channel, "arrival": s.arrival, "subject": s.subject,
             "message": s.message, "for_person": bool(rules.check(s.message))}
            for i, s in enumerate(SAMPLES)
        ]

    @app.post("/api/draft")
    def api_draft(request: DraftRequest) -> DraftResponse:
        try:
            outcome = assistant.handle(request.message)
        except Exception as error:  # the model or embedding service is down or failed
            log.exception("Drafting failed")
            raise HTTPException(
                status_code=503,
                detail="The assistant could not draft a reply. Please reply by hand, or try "
                "again in a minute. Nothing has been drafted or sent.",
            ) from error
        return _draft_response(outcome)

    @app.post("/api/review")
    def api_review(request: ReviewRequest) -> ReviewResponse:
        label = record_decision(app, request.decision, request.reply, request.original,
                                request.sources)
        return ReviewResponse(decision=label)

    if WEB_UI_DIST.is_dir():  # the built assistant-ui screen, after `npm run build`
        app.mount("/ui", StaticFiles(directory=WEB_UI_DIST, html=True), name="web-ui")

    def _stats() -> str:
        decisions = app.state.decisions
        approved = sum(1 for d in decisions if d["decision"].startswith("Approved"))
        to_person = sum(
            1 for d in decisions
            if d["decision"] in {DECISIONS["handover"], DECISIONS["assign"], DECISIONS["self"]}
        )
        return (
            "<section class='stats' aria-label='This session'>"
            "<div class='stat'><div class='stat-label'>Drafts approved this session</div>"
            f"<div class='stat-value'>{approved}</div></div>"
            "<div class='stat'><div class='stat-label'>Marked for a person to answer</div>"
            f"<div class='stat-value'>{to_person}</div></div>"
            "<div class='stat'><div class='stat-label'>Sent automatically</div>"
            "<div class='stat-value'>0 <small>always</small></div></div></section>"
        )

    @app.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        rows = "".join(
            f"<tr><td>{escape(d['time'])}</td><td>{escape(d['decision'])}</td>"
            f"<td>{escape(', '.join(d['sources']) or '-')}</td></tr>"
            for d in reversed(app.state.decisions[-10:])
        )
        decision_log = (
            "<section class='card' aria-labelledby='log-title'>"
            "<h2 class='card-title' id='log-title'>Recent decisions</h2>"
            "<p class='hint'>This session only: the time, the decision and the passage IDs, "
            "never the guest's words.</p>"
            "<table><thead><tr><th scope='col'>Time</th><th scope='col'>Decision</th>"
            f"<th scope='col'>Sources cited</th></tr></thead><tbody>{rows}</tbody></table>"
            "</section>"
            if rows
            else ""
        )
        form = (
            "<section class='card draft'><form method='post' action='/draft' class='stack'>"
            "<label for='message' class='card-title'>Guest message</label>"
            "<p class='hint' id='message-hint'>Paste a message in English or Greek, or pick one "
            "from today's inbox.</p>"
            "<textarea id='message' name='message' rows='6' required "
            "aria-describedby='message-hint'></textarea>"
            "<div class='actions'><button type='submit' class='btn primary'>Draft a reply"
            "</button></div></form></section>"
        )
        return _page(
            _head("Guest message desk", "Kalimera, Eleni",
                  "Pick a message to see its draft, or paste a new one.",
                  "Nothing is sent from here")
            + form + _stats() + decision_log,
            title="Guest messages",
        )

    @app.post("/draft", response_class=HTMLResponse)
    def draft(message: str = Form(...), sample: str = Form("")) -> HTMLResponse:
        chosen = _sample(sample)
        current = SAMPLES.index(chosen) if chosen else None
        eyebrow, heading, meta = _context(message, chosen)
        try:
            outcome = assistant.handle(message)
        except Exception:  # the model or embedding service is down or failed
            log.exception("Drafting failed")
            main = (
                _head(eyebrow, heading, meta, "No draft · the assistant is unavailable",
                      person=True)
                + _guest_card(message)
                + "<section class='handover' role='alert' aria-labelledby='error-title'>"
                "<div class='handover-head'>" + PERSON_ICON + "<div>"
                "<h2 id='error-title'>The assistant could not draft a reply</h2>"
                "<p>The model or the search service did not answer. Nothing has been drafted "
                "or sent. Please reply to the guest by hand, or try again in a minute. If you "
                "run the demo with Ollama, check that it is running.</p></div></div>"
                "<form method='post' action='/draft' class='actions'>"
                f"<input type='hidden' name='message' value='{escape(message)}'>"
                f"<input type='hidden' name='sample' value='{escape(sample)}'>"
                "<button type='submit' class='btn rose'>Try again</button>"
                "<a class='link-btn' href='/'>Back to the inbox</a></form></section>"
            )
            return _page(main, title="No draft", current=current)

        if outcome.status == "handover":
            who = ANSWERED_BY.get(outcome.reason_code, "Front desk")
            received = chosen.time + " today" if chosen else datetime.now().strftime("%H:%M")
            chips = "".join(f"<span class='chip'>{escape(c)}</span>" for c in ALWAYS_TO_A_PERSON)
            main = (
                _head(eyebrow, heading, meta, "Hand over to a person · nothing drafted",
                      person=True)
                + _guest_card(message)
                + "<section class='handover' aria-labelledby='handover-title'>"
                "<div class='handover-head'>" + PERSON_ICON + "<div>"
                "<h2 id='handover-title'>This one needs a member of staff</h2>"
                f"<p>{escape(outcome.reason)}</p>"
                "<p>Nothing has been drafted. Please reply to the guest yourself or pass the "
                "message to a colleague.</p></div></div>"
                "<div class='facts'>"
                "<div class='fact'><div class='fact-label'>Why it was handed over</div>"
                f"<div class='fact-value'>{escape(reason_title(outcome.reason_code))}</div>"
                "</div><div class='fact'><div class='fact-label'>Who usually answers</div>"
                f"<div class='fact-value'>{escape(who)}</div></div>"
                "<div class='fact'><div class='fact-label'>Waiting since</div>"
                f"<div class='fact-value'>{escape(received)}</div></div></div>"
                "<form method='post' action='/review' class='actions'>"
                "<button type='submit' name='decision' value='assign' class='btn rose'>"
                f"Assign to the {escape(who.lower())}</button>"
                "<button type='submit' name='decision' value='self' class='btn rose-outline'>"
                "I'll answer it myself</button>"
                "<a class='link-btn' href='/'>Back to the inbox</a></form></section>"
                "<section class='card sand' aria-labelledby='always-title'>"
                "<h2 class='card-label' id='always-title'>Always handed to a person</h2>"
                f"<div class='chips'>{chips}</div></section>"
            )
            return _page(main, title="Hand over to a person", current=current)

        sources = ",".join(outcome.citation_ids)
        main = (
            _head(eyebrow, heading, meta, "Draft ready to check")
            + _guest_card(message)
            + "<div class='grid'>"
            "<section class='card draft' aria-labelledby='draft-title'>"
            "<form method='post' action='/review' class='stack'>"
            "<div class='card-head'><h2 class='card-title' id='draft-title'>Draft reply</h2>"
            "<span class='hint'>Edit freely before approving</span></div>"
            "<label for='reply' class='visually-hidden'>Draft reply text</label>"
            f"<textarea name='reply' id='reply' rows='10'{lang_attr(outcome.message)}>"
            f"{escape(outcome.reply)}</textarea>"
            f"<input type='hidden' name='original' value='{escape(outcome.reply)}'>"
            f"<input type='hidden' name='sources' value='{escape(sources)}'>"
            "<div class='actions'>"
            "<button type='submit' name='decision' value='approve' class='btn primary'>"
            "Approve reply</button>"
            "<button type='submit' name='decision' value='handover' class='btn'>"
            "Hand to a person</button>"
            "<button type='submit' name='decision' value='reject' class='btn quiet'>Reject"
            "</button></div>"
            "<p class='hint'>Approving shows the reply for you to copy and send yourself. "
            "This screen never sends anything to a guest.</p></form></section>"
            + _sources(outcome)
            + "</div>"
        )
        return _page(main, title="Draft reply", current=current)

    @app.post("/review", response_class=HTMLResponse)
    def review(
        decision: str = Form(...),
        reply: str = Form(""),
        original: str = Form(""),
        sources: str = Form(""),
    ) -> HTMLResponse:
        label = record_decision(app, decision, reply, original, sources.split(","))
        if label.startswith("Approved"):
            body = (
                f"<p>{label}. Copy this reply into your usual email or messaging system. "
                "It has not been sent.</p>"
                f"<div class='card'><pre class='approved'{lang_attr(reply)}>{escape(reply)}</pre>"
                "</div>"
            )
        elif label == "Rejected":
            body = "<p>Draft rejected. Please reply to the guest yourself.</p>"
        elif decision == "assign":
            body = ("<p>Marked for a colleague. Nothing has been sent to them or to the guest: "
                    "pass the message on yourself.</p>")
        else:
            body = ("<p>Noted. A member of staff replies to the guest; nothing has been "
                    "sent.</p>")
        main = (
            _head("Decision recorded", label, "The log keeps the time, the decision and the "
                  "passage IDs only, never the guest's words.", "Nothing is sent",
                  person=not label.startswith("Approved"))
            + f"<section class='card stack'>{body}<div class='actions'>"
            "<a class='btn primary' href='/'>Next message</a></div></section>"
        )
        return _page(main, title=label, narrow=True, inbox=False)

    return app


def record_decision(app: FastAPI, decision: str, reply: str, original: str,
                    sources: list[str]) -> str:
    """Log a staff decision with no guest text, and return its plain-English label.

    `sources` is the list of passage IDs the draft cited. Only IDs that are in the pack are
    kept, so a crafted request cannot put guest text (or anything else) into the log."""
    label = DECISIONS.get(decision, "Rejected")
    if decision == "approve" and reply.strip() != original.strip():
        label = "Approved with edits"
    app.state.decisions.append(
        {
            "time": datetime.now().strftime("%H:%M:%S"),
            "decision": label,
            "sources": [
                s for s in dict.fromkeys(part.strip() for part in sources)  # no duplicates
                if s in getattr(app.state, "passage_ids", set())
            ],
        }
    )
    del app.state.decisions[:-MAX_DECISIONS]  # keep only the most recent entries
    return label


def main() -> None:
    import uvicorn

    from .config import build_assistant

    parser = argparse.ArgumentParser(description="Run the staff review screen.")
    parser.add_argument("--fake", action="store_true", help="use the offline fake model")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    app = create_app(build_assistant(fake=args.fake))
    print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.")
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
