"""A tiny staff review screen. Run: python -m hotel_assistant.web (--fake: no Ollama needed)

A member of staff pastes a guest message, reads the draft and its sources, then approves,
edits or rejects it. Approving does not send anything: staff copy the approved text into the
hotel's own email or messaging system. The screen keeps a short decision log in memory only,
with no guest text in it, so no personal data is stored by this demo.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from html import escape

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse

from .assistant import GuestAssistant, Outcome
from .text import is_greek

STYLE = """
body { font-family: system-ui, sans-serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem;
       color: #1d2733; line-height: 1.5; }
textarea { width: 100%; font: inherit; padding: .5rem; }
button { font: inherit; padding: .4rem 1rem; margin-right: .5rem; cursor: pointer; }
.box { border: 1px solid #c8d1dc; border-radius: 6px; padding: 1rem; margin: 1rem 0; }
.handover { border-color: #b4532a; background: #fff6f1; }
.source { font-size: .9rem; background: #f3f6f9; padding: .5rem; margin: .5rem 0; }
.note { font-size: .9rem; color: #4a5866; }
table { border-collapse: collapse; font-size: .9rem; }
td, th { border: 1px solid #c8d1dc; padding: .25rem .5rem; text-align: left; }
"""

NO_SEND = (
    "This screen never sends anything. A person approves, edits or rejects every draft, "
    "then copies an approved reply into the hotel's usual email or messaging system."
)


def _page(body: str) -> HTMLResponse:
    return HTMLResponse(
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Hotel Aster - guest message drafts</title>"
        f"<style>{STYLE}</style></head><body>"
        "<h1>Hotel Aster - guest message drafts</h1>"
        f"<p class='note'>Demo with a fictional hotel. {NO_SEND}</p>{body}</body></html>"
    )


def _sources(outcome: Outcome) -> str:
    greek = is_greek(outcome.message)
    return "".join(
        f"<div class='source'><strong>[{escape(p.id)}] {escape(p.title)}</strong><br>"
        f"{escape(p.text_for(greek))}</div>"
        for p in outcome.citations
    )


def create_app(assistant: GuestAssistant) -> FastAPI:
    app = FastAPI(title="Hotel guest message assistant")
    app.state.decisions = []  # metadata only: time, decision, source IDs. No guest text.

    @app.get("/", response_class=HTMLResponse)
    def home() -> HTMLResponse:
        rows = "".join(
            f"<tr><td>{escape(d['time'])}</td><td>{escape(d['decision'])}</td>"
            f"<td>{escape(', '.join(d['sources']) or '-')}</td></tr>"
            for d in reversed(app.state.decisions[-10:])
        )
        log = (
            "<h2>Recent decisions (this session only)</h2><table><tr><th>Time</th>"
            f"<th>Decision</th><th>Sources cited</th></tr>{rows}</table>"
            if rows
            else ""
        )
        return _page(
            "<form method='post' action='/draft'><label for='message'><strong>Guest message"
            "</strong> (English or Greek)</label><textarea id='message' name='message' rows='6' "
            "required></textarea><p><button type='submit'>Draft a reply</button></p></form>"
            + log
        )

    @app.post("/draft", response_class=HTMLResponse)
    def draft(message: str = Form(...)) -> HTMLResponse:
        outcome = assistant.handle(message)
        guest = f"<div class='box'><strong>Guest message</strong><br>{escape(message)}</div>"
        if outcome.status == "handover":
            return _page(
                guest + "<div class='box handover'><h2>Hand over to a person</h2>"
                f"<p>{escape(outcome.reason)}</p><p>Nothing has been drafted. Please reply "
                "to the guest yourself or pass the message to the duty manager.</p></div>"
                "<p><a href='/'>Next message</a></p>"
            )
        sources = ",".join(outcome.citation_ids)
        return _page(
            guest + "<form method='post' action='/review' class='box'>"
            "<h2>Draft reply - check it before you use it</h2>"
            f"<textarea name='reply' rows='10'>{escape(outcome.reply)}</textarea>"
            f"<input type='hidden' name='original' value='{escape(outcome.reply)}'>"
            f"<input type='hidden' name='sources' value='{escape(sources)}'>"
            "<p><button name='decision' value='approve'>Approve (with any edits above)</button>"
            "<button name='decision' value='reject'>Reject</button></p>"
            f"<h3>Sources from the information pack</h3>{_sources(outcome)}</form>"
        )

    @app.post("/review", response_class=HTMLResponse)
    def review(
        decision: str = Form(...),
        reply: str = Form(""),
        original: str = Form(""),
        sources: str = Form(""),
    ) -> HTMLResponse:
        if decision == "approve":
            label = "Approved" if reply.strip() == original.strip() else "Approved with edits"
        else:
            label = "Rejected"
        app.state.decisions.append(
            {
                "time": datetime.now().strftime("%H:%M:%S"),
                "decision": label,
                "sources": [s for s in sources.split(",") if s],
            }
        )
        if label == "Rejected":
            body = "<p>Draft rejected. Please reply to the guest yourself.</p>"
        else:
            body = (
                f"<p>{label}. Copy this reply into your usual email or messaging system. "
                "It has not been sent.</p>"
                f"<div class='box'><pre style='white-space: pre-wrap'>{escape(reply)}</pre></div>"
            )
        return _page(f"<div class='box'><h2>{label}</h2>{body}</div><a href='/'>Next message</a>")

    return app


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
