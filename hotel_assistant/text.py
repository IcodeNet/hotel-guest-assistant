"""Small text helpers shared by the rules and the offline embeddings.

Greek text often arrives with or without accents ("πάρκινγκ" or "παρκινγκ"), so every
comparison works on a normalised form: lower case, accents removed, final sigma made regular.
"""

from __future__ import annotations

import re
import unicodedata

GREEK_LETTER = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
WORD = re.compile(r"\w+", re.UNICODE)


def normalise(text: str) -> str:
    """Lower-case the text and strip accents, so "Πάρκινγκ" and "παρκινγκ" compare equal."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return stripped.replace("ς", "σ")


def words(text: str) -> list[str]:
    """Split normalised text into words."""
    return WORD.findall(normalise(text))


def is_greek(text: str) -> bool:
    """True when the message contains Greek letters, so the reply should be in Greek."""
    return bool(GREEK_LETTER.search(text))
