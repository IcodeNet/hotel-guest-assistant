"""Load the hotel's information pack into passages that can be searched and cited.

The pack is a Markdown file. Each passage starts with a heading `## ID | Title`, followed by
an `en:` line (English) and an `el:` line (Greek). See data/hotel_aster_pack.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document

DEFAULT_PACK = Path(__file__).resolve().parent.parent / "data" / "hotel_aster_pack.md"


@dataclass(frozen=True)
class Passage:
    """One citable piece of the pack, for example PARKING-01, "Parking"."""

    id: str
    title: str
    en: str
    el: str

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
        passages.append(Passage(current["id"], current["title"], current["en"], current["el"]))

    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            finish()
            passage_id, _, title = line[3:].partition("|")
            current = {"id": passage_id.strip(), "title": title.strip()}
        elif current is not None and line.startswith(("en:", "el:")):
            current[line[:2]] = line[3:].strip()
    finish()

    ids = [p.id for p in passages]
    if len(ids) != len(set(ids)):
        raise ValueError("Passage IDs in the pack must be unique")
    return passages
