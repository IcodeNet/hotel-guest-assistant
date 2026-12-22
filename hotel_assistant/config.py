"""Build an assistant from environment settings: the real local model, or the offline fakes.

Settings (all optional):
- HOTEL_CHAT_MODEL   Ollama chat model, default "llama3.2"
- HOTEL_EMBED_MODEL  Ollama embedding model, default "nomic-embed-text"
- HOTEL_MIN_SCORE    lowest search similarity (0 to 1) that counts as an answer, default 0.55
- OLLAMA_BASE_URL    where Ollama runs, default http://localhost:11434
"""

from __future__ import annotations

import os

from langchain_core.embeddings import Embeddings

from .assistant import GuestAssistant
from .fakes import ExtractiveFakeChatModel, KeywordEmbeddings
from .pack import DEFAULT_PACK, load_pack

FAKE_MIN_SCORE = 0.15


class NomicEmbeddings(Embeddings):
    """nomic-embed-text works best when it knows which side is the question and which the text."""

    def __init__(self, inner: Embeddings) -> None:
        self.inner = inner

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.inner.embed_documents([f"search_document: {t}" for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self.inner.embed_query(f"search_query: {text}")


def build_assistant(*, fake: bool = False, pack_path=DEFAULT_PACK) -> GuestAssistant:
    passages = load_pack(pack_path)
    if fake:
        llm = ExtractiveFakeChatModel(passages={p.id: p for p in passages})
        return GuestAssistant(passages, KeywordEmbeddings(), llm, min_score=FAKE_MIN_SCORE)

    from langchain_ollama import ChatOllama, OllamaEmbeddings

    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    llm = ChatOllama(
        model=os.getenv("HOTEL_CHAT_MODEL", "llama3.2"), temperature=0, base_url=base_url
    )
    embeddings = NomicEmbeddings(
        OllamaEmbeddings(model=os.getenv("HOTEL_EMBED_MODEL", "nomic-embed-text"),
                         base_url=base_url)
    )
    min_score = float(os.getenv("HOTEL_MIN_SCORE", "0.55"))
    return GuestAssistant(passages, embeddings, llm, min_score=min_score)
