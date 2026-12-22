"""Shared test fixtures. Every test runs offline: fake embeddings and fake or scripted models."""

from __future__ import annotations

from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import BaseMessage

from hotel_assistant import GuestAssistant, build_assistant, load_pack
from hotel_assistant.config import FAKE_MIN_SCORE
from hotel_assistant.fakes import KeywordEmbeddings


class ModelMustNotBeCalled(BaseChatModel):
    """Fails the test if the pipeline asks the model anything."""

    @property
    def _llm_type(self) -> str:
        return "must-not-be-called"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, **kwargs: Any):
        raise AssertionError("The model was called, but the rules should have handed over first")


@pytest.fixture(scope="session")
def passages():
    return load_pack()


@pytest.fixture(scope="session")
def assistant():
    return build_assistant(fake=True)


@pytest.fixture
def make_assistant(passages):
    """Build an assistant around any model, with the offline keyword embeddings."""

    def _make(llm: BaseChatModel) -> GuestAssistant:
        return GuestAssistant(passages, KeywordEmbeddings(), llm, min_score=FAKE_MIN_SCORE)

    return _make


@pytest.fixture
def scripted(make_assistant):
    """An assistant whose model always gives the reply you script."""

    def _make(reply: str) -> GuestAssistant:
        return make_assistant(FakeListChatModel(responses=[reply]))

    return _make
