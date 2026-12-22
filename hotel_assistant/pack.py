"""Load the hotel's information pack into passages that can be searched and cited.

The pack is a Markdown file. Each passage starts with a heading `## ID | Title`, followed by
an `en:` line (English) and an `el:` line (Greek). An optional `kind: island` line marks a
general public fact about Rhodes rather than a fact about the hotel itself. See
data/hotel_aster_pack.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document

# A passage ID is capital letters, a hyphen and two digits, for example PARKING-01. This is the
# one definition: the citation check and the fake model reuse it.
PASSAGE_ID = r"[A-Z]+-\d{2}"
_PASSAGE_ID_ONLY = re.compile(rf"^{PASSAGE_ID}$")

DEFAULT_PACK = Path(__file__).resolve().parent.parent / "data" / "hotel_aster_pack.md"


@dataclass(frozen=True)
class Passage:
    """One citable piece of the pack, for example PARKING-01, "Parking"."""

    id: str
    title: str
    en: str
    el: str
    kind: str = "hotel"  # "hotel" for the hotel's own facts, "island" for facts about Rhodes

    @property
    def is_island(self) -> bool:
        return self.kind == "island"

    def text_for(self, greek: bool) -> str:
        return self.el if greek else self.en

    def to_documents(self) -> list[Document]:
        """One searchable document per language, so a short question in either language
        is compared with text in its own language. Both carry the same passage ID."""
        meta = {"id": self.id, "title": self.title}
        return [
            Document(page_content=f"{self.title}. {self.en}", metadata={**meta, "lang": "en"}),
            Document(page_content=self.el, metadata={**meta, "lang": "el"}),
        ]


def load_pack(path: Path | str = DEFAULT_PACK) -> list[Passage]:
    passages: list[Passage] = []
    current: dict[str, str] | None = None

    def finish() -> None:
        if current is None:
            return
        if not current.get("en") or not current.get("el"):
            raise ValueError(f"Passage {current['id']} needs both an en: and an el: line")
        kind = current.get("kind", "hotel")
        if kind not in {"hotel", "island"}:
            raise ValueError(f"Passage {current['id']} has an unknown kind: {kind}")
        passages.append(
            Passage(current["id"], current["title"], current["en"], current["el"], kind)
        )

    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            finish()
            passage_id, _, title = line[3:].partition("|")
            if not _PASSAGE_ID_ONLY.match(passage_id.strip()):
                raise ValueError(
                    f"Passage ID {passage_id.strip()!r} must look like PARKING-01: capital "
                    "letters, a hyphen and two digits"
                )
            current = {"id": passage_id.strip(), "title": title.strip()}
        elif current is not None and line.startswith(("en:", "el:")):
            current[line[:2]] = line[3:].strip()
        elif current is not None and line.startswith("kind:"):
            current["kind"] = line[5:].strip()
    finish()

    ids = [p.id for p in passages]
    if len(ids) != len(set(ids)):
        raise ValueError("Passage IDs in the pack must be unique")
    return passages
