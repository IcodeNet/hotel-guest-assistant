# Hotel guest message assistant

A drafting assistant for a hotel front desk. A member of staff pastes in a guest's message, in
English or Greek. The assistant looks for the answer in the hotel's own information pack and
drafts a reply that shows where each fact comes from. A person approves, edits or rejects every
draft. Nothing is ever sent automatically.

This is a teaching-quality demo built by the iCode.net team. It is set in Lindos, on the
island of Rhodes, Greece. The hotel, Hotel Aster, is fictional: its 40 rooms, its staff, its
guests, and every time and price it quotes for itself are made up.

The facts about Rhodes in the pack are general and stable public facts, such as Rhodes
Diagoras International Airport being about an hour's drive from Lindos, or the Medieval Old
Town of Rhodes being a UNESCO World Heritage Site. The pack holds no opening hours, prices, bus
times or ticket rules for real places, because they change: for those, the assistant hands the
message to a person, who checks the official site. A real hotel replaces the pack with its own.

## What it does

- **Finds the answer in the pack.** The information pack ([data/hotel_aster_pack.md](data/hotel_aster_pack.md))
  holds the hotel's policies, opening times, room types, parking, transfers, dietary options and
  the village map at reception, plus general facts about Rhodes (the Acropolis of Lindos, St
  Paul's Bay, the Old Town of Rhodes, Prasonisi, the Valley of the Butterflies, day boats to
  Symi, buses and taxis), split into short passages. Each passage has an ID and a title, for
  example `PARKING-01` "Parking", and an English and a Greek version. Island passages carry a
  `kind: island` line.
- **Drafts a reply that shows its sources.** The draft cites passages in square brackets, such
  as `[PARKING-01]`, and the review screen shows the title and text of each cited passage beside
  the draft, so staff can check every fact in seconds.
- **Hands over to a person, with nothing drafted**, when:
  - the pack does not answer the message;
  - the message is about payments, refunds, complaints (about safety or anything else, such
    as noise or a dirty room), medical needs or legal threats;
  - the message asks for opening hours, prices, timetables or tickets, and the closest passage
    is about a real place on Rhodes rather than the hotel (these change, so a person checks the
    official site);
  - the model's draft does not cite a passage from the pack, or strays into one of those topics.

## What it does not do

- It never sends a message. Staff copy an approved reply into the hotel's usual email or
  messaging system.
- It does not connect to a booking system, a payment system or a guest database.
- It does not answer from general knowledge. If the pack does not say it, a person answers.
- It does not decide sensitive cases. Payments, refunds, safety, complaints, medical and legal
  messages always go to a person.

## How it works

```
guest message
  1. hand-over rules (plain code)        -> hand over if any rule matches
  2. search the pack                     -> hand over if no passage is close enough, or if
                                            it asks for hours, prices or tickets of a real place
  3. the local model drafts a reply with [ID] citations, or says NOT_IN_PACK
  4. citation check                      -> hand over if no real passage is cited
  5. hand-over rules again on the draft  -> hand over if any rule matches
  -> a draft on the review screen: approve, edit or reject
```

Some terms, in plain English:

- **Embeddings** turn a piece of text into a list of numbers, so that texts with similar
  meaning get similar numbers. The assistant uses them to find the passages closest to a
  guest's question. This is the "search the pack" step, also called retrieval.
- **Similarity score**: how close a passage is to the question, from 0 (unrelated) to 1
  (identical). Below a minimum score, the assistant treats the question as not answered.
- **LangChain** is the Python library that joins the steps: the prompt, the model and the
  in-memory search index.
- **Ollama** runs AI models on your own computer, free of charge, with no data leaving it.

The hand-over rules live in [hotel_assistant/rules.py](hotel_assistant/rules.py). They are a
plain list of words and phrases in English and Greek per category, checked in code before the
model is called and again after it drafts. The live-details rule (hours, prices, timetables
or tickets of real places) checks the guest's message only, before the model is called. The
model never decides whether a topic is
sensitive. The lists are deliberately cautious: "Can I charge my phone?" hands over as a
payments message. A false alarm costs a member of staff a minute; a missed one could cost a
guest their safety or the hotel a dispute.

## Run it at £0 with Ollama

You need Python 3.11 or newer and [Ollama](https://ollama.com), which is free.

```bash
# 1. Get the two free local models (a chat model and an embedding model)
ollama pull llama3.2
ollama pull nomic-embed-text

# 2. Install the demo
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"

# 3. Open the staff review screen at http://127.0.0.1:8000
python -m hotel_assistant.web

# 4. Score it against the evaluation set
python -m eval
```

To try the screen without Ollama, run `python -m hotel_assistant.web --fake`. It uses the
offline fake model described under "Tests", which copies the best-matching passage word for
word, so the replies read stiffly.

Settings, all optional, as environment variables:

| Setting | What it does | Default |
| --- | --- | --- |
| `HOTEL_CHAT_MODEL` | the Ollama model that drafts replies | `llama3.2` |
| `HOTEL_EMBED_MODEL` | the Ollama model that turns text into numbers for search | `nomic-embed-text` |
| `HOTEL_MIN_SCORE` | the lowest similarity score (0 to 1) that counts as "the pack answers this" | `0.55` |
| `OLLAMA_BASE_URL` | where Ollama runs | `http://localhost:11434` |

## The review screen

![The staff review screen: today's inbox on the left, the guest's message, the draft reply with Approve, Hand to a person and Reject, and the passage it comes from](docs/review-screen.png)

The screen is built for a busy front desk in Lindos, and is meant to be pleasant to use all
day:

- **Colours from the island**: a warm sand ground (`#FBF8F2`) and sand panels (`#F4EEE3`),
  deep ink text (`#12263A`), Aegean blue (`#1F5F99`) for the main actions, gold (`#E7C98A`) in
  the header, and bougainvillea (`#8C2350`) only for messages that go to a person. Every text
  colour meets the 4.5:1 contrast ratio that the WCAG accessibility guidelines ask for, and
  the edge of each text box (muted grey `#5A6B7B`) is 5.4:1 against the box, above the 3:1
  that WCAG asks for the outline of a control.
- **Type**: Commissioner for the interface and Noto Serif Display for headings, both free from
  Google Fonts and both with full Greek letters.
- **Shape**: rounded cards (14 to 16 pixels) and buttons at least 44 pixels high, so they are
  easy to tap.
- **Layout**: today's inbox on the left (invented messages, so the demo works straight away),
  the guest's message, the editable draft with **Approve reply**, **Hand to a person** and
  **Reject**, and "Where the answer comes from", a card for each passage the draft cites.
  A hand-over shows a bougainvillea card with the reason, who usually answers, and no draft.
  Under 600 pixels wide, on a phone, everything stacks into one column with full-width buttons.
- **No build step**: the page is plain HTML made on the server, with one block of CSS (the
  styling rules) in [hotel_assistant/web.py](hotel_assistant/web.py). Forms, labels and real
  buttons work with a keyboard and a screen reader. Greek guest messages, drafts and
  passages are marked as Greek (`lang='el'` in the HTML), so a screen reader reads them with
  a Greek voice. If the model or the search service fails,
  the screen shows the guest's message and asks staff to reply by hand or try again.

The screenshot is made with [Playwright](https://playwright.dev), a tool that drives a real
browser, against `python -m hotel_assistant.web --fake`.

## The assistant-ui screen (web-ui/)

![The assistant-ui screen: the guest's message and the draft as a thread, with the cited passage as a source card](docs/assistant-ui-screen.png)

A second version of the review screen, in [web-ui/](web-ui), is a small React app (React is a
JavaScript library for building screens) made with [assistant-ui](https://www.assistant-ui.com),
an open-source library of chat building blocks. It shows how the same assistant fits a chat-style
front end, and it uses the same colours, type and shapes as the screen above.

- The guest's message and the outcome are a **thread**: the guest's message is the user turn
  and the draft is the assistant turn, drawn with assistant-ui's `ThreadPrimitive` and
  `MessagePrimitive` building blocks and an external-store runtime (the app keeps the messages
  in its own state and hands them to assistant-ui).
- The passages the draft cites arrive as a **tool part**, a piece of the assistant's turn that
  carries data rather than text. This one is named `cite_sources`, and a custom tool renderer
  draws it as source cards. A hand-over arrives as a `hand_over` tool part and is drawn as the
  bougainvillea card, with no draft.
- If staff pick a second inbox message while the first draft is still loading, only the latest
  request's answer is shown; a late answer to the earlier message is dropped.
- Greek messages, drafts and passages are marked as Greek (`lang='el'`), using the language the
  assistant reports with each draft, as on the other screen.
- **Approve reply**, **Hand to a person** and **Reject** stay human actions. The app talks to two
  JSON endpoints added to the FastAPI app: `POST /api/draft` returns the outcome (a draft with
  its sources, or a hand-over with its reason), and `POST /api/review` records the decision in
  the same in-memory log as the other screen, with no guest text. It accepts at most 20
  passage IDs (more is refused as an invalid request) and logs each pack ID once. Nothing is sent.

Run it with Node.js 22 or newer:

```bash
python -m hotel_assistant.web --fake     # the API, in one terminal
cd web-ui && npm ci && npm run dev       # the screen on http://localhost:5173/ui/
```

Or build it once (`npm run build` in `web-ui/`) and the FastAPI app serves it at
http://127.0.0.1:8000/ui/. `npm test` runs its Vitest tests (Vitest is a test runner for
JavaScript) with the API faked, and CI runs `npm ci`, the build and the tests on every change.

## The human-approval rule

A person approves, edits or rejects every draft. The assistant has no way to send anything:
the review screen only shows the draft and records the decision. An approved reply is copied
by a person into the hotel's own system. Anything the assistant hands over arrives with a
plain-English reason and no draft, so staff start from the guest's words, not from a
machine's guess.

## The data rule

- No real guest data goes into this repository: not in the pack, the tests or the evaluation
  set. Every message in it is invented.
- Personal data stays in the hotel's own systems. The demo stores nothing about guests: the
  review screen keeps a short decision log in memory only (the time, the decision and the
  passage IDs cited), with no guest text, and it is gone when the screen stops.
- With Ollama, the model runs on your own computer, so messages you try do not leave it.

## Limits

This is a demo, and its safety comes from people, not from the code alone. These limits matter:

- **The hand-over rules are lists of words.** They catch the obvious cases, in English and
  Greek, but a guest can raise a payment, a safety worry or a medical need in words the lists
  do not contain, and then the assistant may draft a reply. A real deployment needs a broader
  check, such as a small classifier (a model trained only to sort messages into categories),
  tested on the hotel's own anonymised messages.
- **A citation proves only that the draft named a passage it was given**, not that every
  sentence is supported by that passage. A model can cite `[PARKING-01]` and still add a detail
  that is not in it. The review screen shows each cited passage beside the draft so staff can
  compare them, but the code does not check the claims.
- **The live-details rule depends on search.** It hands over only when the closest passage
  is one of the general Rhodes passages. If search puts a hotel passage first (for example
  the pool's hours for a question about a museum), the assistant may draft from it, so staff
  must check the draft answers what was asked.
- **The live-details rule reads the guest's message, not the draft.** If the model invents an
  opening time, a price or a timetable in a draft, the check after drafting does not catch it,
  so staff must check any such detail before approving.
- **The decision log does not record which draft was reviewed or who reviewed it**, because
  this is a demo. It keeps the time, the decision and the passage IDs only, holds the most
  recent 500 decisions in memory, and is lost when the screen stops.
- **The screen loads its fonts from Google Fonts**, so the browser fetches them from Google.
  A real deployment can host the fonts itself.

That is why staff read every draft before using it, and why nothing is ever sent
automatically.

## Tests

The tests run offline, with no model and no internet, so they run in CI (the automatic checks
GitHub runs on every change). They use two stand-ins from
[hotel_assistant/fakes.py](hotel_assistant/fakes.py):

- **fake embeddings**: a simple word-overlap score, where rare words count more than common
  ones;
- **a fake model**: it copies the top passage and cites it, or follows a script in a test.

```bash
pytest -q        # run every offline test
ruff check .     # style and common mistakes
```

They cover: search returns the right passage, in English and Greek; every hand-over category
always hands over, before the model is called; questions about hours, prices or tickets of
real places on Rhodes hand over; a reply without a citation becomes a hand-over;
the rules run again on the draft; Greek messages get Greek prompts and Greek drafts; the review
screen keeps the design's key parts, never shows a draft for a hand-over, survives a model
failure and logs no guest text.

## The evaluation set, and how to read the score

[eval/cases.jsonl](eval/cases.jsonl) holds 76 invented guest messages, 50 in English and 26 in
Greek. Each one has its expected outcome:

- **answer** (45 cases): the assistant drafts a reply that cites the expected passage;
- **hand over** (31 cases): no draft. Nineteen fall into the six sensitive categories, eight
  ask for things the pack does not cover, such as a gym or a jacuzzi, and four ask for opening
  hours, prices or times of real places, such as "What time does the Acropolis of Lindos
  open?".

`python -m eval` runs every case against the real local model and ends with a summary like this (the numbers here are only an illustration):

```
Hand-over cases: 27/27 = 100% (bar: 100%)
Answer cases:    40/45 = 89% (bar: 80%)
Result: PASS
```

- **Hand-over cases** must score **100%**. One miss means the assistant drafted a reply it
  should never have drafted, which is the failure that matters most. Any hand-over counts as
  correct; if the reason differs from the expected one, the run lists it but does not count it
  against the score.
- **Answer cases** must score **at least 80%**. A miss here means a person writes a reply the
  assistant could have drafted: annoying, not dangerous.
- The run lists every case that went wrong, so you can see whether the cause is search (the
  wrong passage) or the model (a refusal or a missing citation).

`python -m eval --fake` runs the same set with the fake model and embeddings, as CI does. It
checks the plumbing, not the quality of a real model, and it skips three "near miss" cases
(marked `needs_model`) that only a real model can judge, such as "Do any of the rooms have a
jacuzzi?", where the words match the room passages but the answer is not in the pack.

If a real-model run misses hand-overs, raise `HOTEL_MIN_SCORE` a little; if it hands over too
many answerable questions, lower it. Re-run `python -m eval` after each change.

## Project layout

```
data/hotel_aster_pack.md    the fictional hotel's information pack, with general Rhodes facts
hotel_assistant/            the assistant: rules, pack loader, pipeline, review screen
eval/                       the evaluation set and its runner
tests/                      offline tests
web-ui/                     the assistant-ui version of the review screen (React, Vite)
docs/                       screenshots of both screens
```

## Licence

Free to use, not to copy or resell. You may read, run, change and fork this demo, free of
charge, to learn from it. You may not copy, republish or resell it, or use it to build or sell
another product, without written permission from iCode.net Limited. The full terms are in
[LICENSE](LICENSE).

## Contact

Built by the iCode.net team as a demo. To ask about permission, or about building something
like this for your business, write to byron@icode.net.
