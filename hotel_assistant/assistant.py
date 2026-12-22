"""The drafting pipeline: rules, search, draft, check citations, rules again.

    guest message
      -> 1. hand-over rules (plain code)       -> hand over if any match
      -> 2. search the pack                     -> hand over if nothing is close enough
            (or if it asks for hours, prices or tickets of a real place on Rhodes)
      -> 3. the model drafts a reply with [ID] citations, or says NOT_IN_PACK
      -> 4. citation check                      -> hand over if no real passage is cited
      -> 5. hand-over rules again on the draft  -> hand over if any match
      -> a draft for a member of staff to approve, edit or reject

Nothing here sends anything. The result is always either a draft for review or a hand-over.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore

from . import rules
from .pack import PASSAGE_ID, Passage
from .text import is_greek

NOT_IN_PACK = "NOT_IN_PACK"
CITATION = re.compile(rf"\[({PASSAGE_ID})\]")

SYSTEM_PROMPT = """You draft replies for the front desk of Hotel Aster, a fictional hotel
in Lindos, Rhodes.
A member of staff reads every draft before anything is sent.

Rules:
- Use ONLY the facts in the SOURCES below. Do not add facts, prices or times that are not there.
- After each fact, cite its source ID in square brackets, for example [PARKING-01].
- If the SOURCES do not answer the question, reply with exactly NOT_IN_PACK and nothing else.
- Never discuss payments, refunds, safety complaints, medical needs or legal matters.
- Be warm and brief: three to five sentences, then sign off as "The Hotel Aster front desk".
- {language_rule}"""

HUMAN_PROMPT = """SOURCES:
{sources}

GUEST MESSAGE:
{message}"""

REASONS = {
    "not_in_pack": "The information pack does not answer this message.",
    "no_citation": "The draft did not cite the information pack, so it cannot be trusted.",
    "live_details": "The message asks for opening hours, prices, timetables or tickets for a "
    "place outside the hotel. These change, so the pack does not hold them",
}


@dataclass
class Outcome:
    """What the staff screen shows: a draft to review, or a hand-over with its reason."""

    message: str
    status: Literal["draft", "handover"]
    reason_code: str = ""
    reason: str = ""
    reply: str = ""
    citations: list[Passage] = field(default_factory=list)
    retrieved: list[tuple[Passage, float]] = field(default_factory=list)

    @property
    def citation_ids(self) -> list[str]:
        return [p.id for p in self.citations]


class GuestAssistant:
    def __init__(
        self,
        passages: list[Passage],
        embeddings: Embeddings,
        llm: BaseChatModel,
        *,
        top_k: int = 3,
        min_score: float = 0.5,
    ) -> None:
        self.passages = {p.id: p for p in passages}
        self.top_k = top_k
        self.min_score = min_score
        self.store = InMemoryVectorStore(embeddings)
        self.store.add_documents([doc for p in passages for doc in p.to_documents()])
        prompt = ChatPromptTemplate.from_messages(
            [("system", SYSTEM_PROMPT), ("human", HUMAN_PROMPT)]
        )
        self.chain = prompt | llm | StrOutputParser()

    def retrieve(self, message: str) -> list[tuple[Passage, float]]:
        """Return the closest passages with their similarity score (1.0 is identical)."""
        # Each passage is stored once per language, so fetch extra and keep the best per ID.
        hits = self.store.similarity_search_with_score(message, k=self.top_k * 2)
        best: dict[str, float] = {}
        for doc, score in hits:
            best[doc.metadata["id"]] = max(score, best.get(doc.metadata["id"], -1.0))
        ranked = sorted(best.items(), key=lambda item: item[1], reverse=True)[: self.top_k]
        return [(self.passages[pid], score) for pid, score in ranked]

    def handle(self, message: str) -> Outcome:
        # 1. Plain-code rules first: some topics always go to a person.
        matches = rules.check(message)
        if matches:
            return _rule_handover(message, matches, after_draft=False)

        # 2. Search the pack; if nothing is close enough, a person answers.
        retrieved = [(p, s) for p, s in self.retrieve(message) if s >= self.min_score]
        if not retrieved:
            return Outcome(message, "handover", "not_in_pack", REASONS["not_in_pack"])

        # 2b. Hours, prices, timetables and tickets for real places change, so the pack never
        # holds them. If the closest passage is about the island, a person checks the source.
        top = retrieved[0][0]
        live = rules.asks_for_live_details(message)
        if top.is_island and live:
            return Outcome(
                message, "handover", "live_details",
                f"{REASONS['live_details']} (matched \"{live}\", closest passage {top.id} "
                f"\"{top.title}\"). A person checks the official site.",
                retrieved=retrieved,
            )

        # 3. Ask the model for a draft grounded in those passages.
        greek = is_greek(message)
        sources = "\n".join(f"[{p.id}] {p.title}: {p.text_for(greek)}" for p, _ in retrieved)
        language_rule = "Reply in Greek." if greek else "Reply in British English."
        reply = self.chain.invoke(
            {"sources": sources, "message": message, "language_rule": language_rule}
        ).strip()
        if NOT_IN_PACK in reply:
            return Outcome(message, "handover", "not_in_pack", REASONS["not_in_pack"],
                           retrieved=retrieved)

        # 4. A reply must cite at least one passage it was actually given.
        given = {p.id for p, _ in retrieved}
        cited_ids = [i for i in dict.fromkeys(CITATION.findall(reply)) if i in given]
        if not cited_ids:
            return Outcome(message, "handover", "no_citation", REASONS["no_citation"],
                           retrieved=retrieved)

        # 5. Check the draft itself against the same rules.
        matches = rules.check(reply)
        if matches:
            outcome = _rule_handover(message, matches, after_draft=True)
            outcome.retrieved = retrieved
            return outcome

        return Outcome(
            message,
            "draft",
            reply=reply,
            citations=[self.passages[i] for i in cited_ids],
            retrieved=retrieved,
        )


def _rule_handover(message: str, matches: list[rules.RuleMatch], *, after_draft: bool) -> Outcome:
    labels = ", ".join(m.label.lower() for m in matches)
    where = "The draft touched on" if after_draft else "The message is about"
    return Outcome(
        message,
        "handover",
        reason_code=matches[0].category,
        reason=f"{where} {labels} (matched \"{matches[0].matched}\"). A person must handle it.",
    )
