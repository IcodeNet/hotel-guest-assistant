"""Stand-ins for the real model and embeddings, so tests and CI run offline at no cost.

- KeywordEmbeddings turns text into a word-count vector. Texts that share words score higher.
  It is crude but predictable, which is what a test needs.
- ExtractiveFakeChatModel "answers" by copying the top-ranked passage from the prompt and
  citing it. It shows the plumbing works; it says nothing about how good a real model is.
"""

from __future__ import annotations

import math
import re
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from .pack import PASSAGE_ID, Passage
from .text import normalise, words

# Common words that carry no meaning for search, in normalised form (no accents).
STOPWORDS = set(
    """
    a an and are as at be been but by can could do does for from had has have hello hi how i
    if in is it its me my of on or our please please, so than that the their them then there
    these they this to too us was we were what when where which who will with would you your
    hotel aster dear thanks thank regards any there also just about get want like need
    το τα τη την της του των ο η οι και να με σε στο στη στην στον στα για απο ειναι εχει
    εχετε υπαρχει θα μου μας σας πως που τι ποτε ποια ποιο ποιες αν ενα μια δεν ξενοδοχειο
    καλησπερα γεια ευχαριστω παρακαλω μας τον τις τουσ μπορω μπορουμε μπορειτε μπορουν
    out near nearby close ειμαστε θελω θελουμε θελαμε ηθελα
    """.split()
)
STOPWORDS = {normalise(w) for w in STOPWORDS}

STEM_LENGTH = 4
DIMENSIONS = 4096


def _stems(text: str) -> list[str]:
    """Keep the first few letters of each meaningful word, a rough way to ignore endings."""
    stems = []
    for word in words(text):
        if word in STOPWORDS or word.isdigit():
            continue
        if word.isascii() and len(word) > 3 and word.endswith("s"):
            word = word[:-1]  # "dogs" and "dog" become the same word
        stems.append(word[:STEM_LENGTH])
    return stems


class KeywordEmbeddings(Embeddings):
    """Deterministic word-overlap embeddings for offline tests (a small TF-IDF).

    Each word stem met in the pack gets its own slot in the vector. A stem that appears in
    many passages ("room", "free") gets a lower weight than a rare one ("dog", "Wi-Fi").
    Words in a question that never appear in the pack are ignored, so they cannot make an
    unrelated passage look close. Add every document in one call: the weights come from it.
    """

    def __init__(self) -> None:
        self.slots: dict[str, int] = {}
        self.weights: dict[str, float] = {}

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * (DIMENSIONS + 1)
        for stem in _stems(text):
            if stem in self.slots:
                vector[self.slots[stem]] += self.weights[stem]
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0:
            vector[DIMENSIONS] = 1.0  # a slot no document uses, so an empty query matches nothing
            return vector
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        doc_stems = [set(_stems(t)) for t in texts]
        for stems in doc_stems:
            for stem in sorted(stems):
                self.slots.setdefault(stem, len(self.slots))
        if len(self.slots) > DIMENSIONS:
            raise ValueError("Pack vocabulary is larger than the fake vector size")
        for stem in self.slots:
            count = sum(stem in stems for stems in doc_stems)
            self.weights[stem] = math.log(1 + len(texts) / max(count, 1))
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


SOURCE_LINE = re.compile(rf"^\[({PASSAGE_ID})\]", re.MULTILINE)


class ExtractiveFakeChatModel(BaseChatModel):
    """Replies with the text of the first passage listed in the prompt, and cites it."""

    passages: dict[str, Passage]

    @property
    def _llm_type(self) -> str:
        return "extractive-fake"

    def _generate(
        self, messages: list[BaseMessage], stop: list[str] | None = None, **kwargs: Any
    ) -> ChatResult:
        prompt = "\n".join(str(m.content) for m in messages)
        found = SOURCE_LINE.findall(prompt)
        if not found or found[0] not in self.passages:
            text = "NOT_IN_PACK"
        else:
            passage = self.passages[found[0]]
            if "Reply in Greek" in prompt:
                text = (
                    "Σας ευχαριστούμε για το μήνυμά σας. "
                    f"{passage.el} [{passage.id}]\n\nΜε εκτίμηση,\nΗ ρεσεψιόν του Hotel Aster"
                )
            else:
                text = (
                    "Thank you for your message. "
                    f"{passage.en} [{passage.id}]\n\nKind regards,\nThe Hotel Aster front desk"
                )
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])
