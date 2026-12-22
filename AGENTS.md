# AGENTS.md

A small, teaching-quality demo: a hotel front-desk drafting assistant (Python, LangChain,
Ollama). Read README.md for what it does.

## Commands

```bash
pip install -e ".[dev]"            # install
ruff check .                       # lint
pytest -q                          # offline tests (fake model, no Ollama)
python -m eval --fake              # offline evaluation, as CI runs it
python -m eval                     # real evaluation (needs Ollama with llama3.2 and nomic-embed-text)
python -m hotel_assistant.web      # staff review screen on http://127.0.0.1:8000 (--fake: no Ollama)
cd web-ui && npm ci && npm run build && npm test   # the assistant-ui screen (served at /ui)
```

## Rules

- Nothing is ever sent automatically. Every draft needs a person to approve, edit or reject it.
- Hand-over categories (payments, refunds, safety, other complaints, medical needs, legal
  threats)
  are decided in plain code in `hotel_assistant/rules.py`, before the model and again after
  drafting. So is the live-details hand-over (opening hours, prices, timetables or tickets for
  a real place on Rhodes), but that rule checks the guest message only, before the model, not
  the draft. Never move these decisions into the prompt or the model.
- A draft must cite at least one passage it was given, or it becomes a hand-over.
- Fictional, synthetic data only. The hotel (Hotel Aster, Lindos), its staff and its guests are
  invented. No real hotel, person, business or guest data, anywhere. The `kind: island`
  passages hold only well-known, stable public facts about Rhodes, and never opening hours,
  prices, bus or boat times or ticket rules for real places, because those change.
- The review screens (server-rendered and `web-ui/`) must not store guest text, and the JSON
  API only drafts and records decisions: approving, handing over and rejecting stay human.
- Tests and CI run offline with the fakes in `hotel_assistant/fakes.py`; never call a real
  model in a test.
- A change to the pack, the rules or the prompt needs `pytest -q` and `python -m eval --fake`
  green, and the README updated if it changes what a reader sees. Hand-over cases stay at 100%.
- British English, present tense, plain words; explain any technical term.
- Keep it small and readable. Licence: free to use, not to copy or resell (see LICENSE).
