"""Greek messages are searched, drafted in Greek and checked by the same rules."""

from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class RecordingModel(BaseChatModel):
    """Remembers the prompt it was sent and replies with a fixed, cited draft."""

    prompts: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "recording"

    def _generate(self, messages: list[BaseMessage], stop: Any = None, **kwargs: Any):
        self.prompts.append("\n".join(str(m.content) for m in messages))
        reply = AIMessage(content="Το πάρκινγκ είναι δωρεάν [PARKING-01].")
        return ChatResult(generations=[ChatGeneration(message=reply)])


def test_greek_message_gets_a_greek_draft_with_citation(assistant):
    outcome = assistant.handle("Γεια σας, υπάρχει χώρος στάθμευσης στο ξενοδοχείο;")
    assert outcome.status == "draft"
    assert outcome.citation_ids == ["PARKING-01"]
    assert "δωρεάν" in outcome.reply


def test_greek_prompt_asks_for_greek_and_gives_greek_sources(make_assistant):
    model = RecordingModel(prompts=[])
    make_assistant(model).handle("Υπάρχει χώρος στάθμευσης;")
    prompt = model.prompts[0]
    assert "Reply in Greek." in prompt
    assert "δωρεάν ιδιωτικό χώρο στάθμευσης" in prompt


def test_english_prompt_asks_for_british_english(make_assistant):
    model = RecordingModel(prompts=[])
    make_assistant(model).handle("Is there parking?")
    assert "Reply in British English." in model.prompts[0]


def test_greek_handover_category(assistant):
    outcome = assistant.handle("Θέλω επιστροφή χρημάτων για τη μεταφορά.")
    assert outcome.status == "handover"
    assert outcome.reason_code == "refund"
