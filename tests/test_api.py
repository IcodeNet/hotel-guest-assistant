"""The JSON API used by the assistant-ui screen in web-ui/. Nothing is ever sent."""

import pytest
from fastapi.testclient import TestClient

from hotel_assistant.web import SAMPLES, create_app


@pytest.fixture
def client(assistant):
    return TestClient(create_app(assistant))


def test_samples_lists_the_invented_inbox(client):
    samples = client.get("/api/samples").json()
    assert len(samples) == len(SAMPLES)
    assert samples[0]["subject"] == "Getting here from the airport"
    assert {s["for_person"] for s in samples} == {True, False}


def test_draft_returns_the_reply_and_its_sources(client):
    body = client.post("/api/draft", json={"message": "Where can I park my car?"}).json()
    assert body["status"] == "draft"
    assert "[PARKING-01]" in body["reply"]
    assert body["sources"][0] == {
        "id": "PARKING-01", "title": "Parking", "kind": "hotel",
        "text": body["sources"][0]["text"],
    }
    assert body["language"] == "en"


def test_draft_marks_island_sources(client):
    body = client.post("/api/draft", json={"message": "Is the Acropolis of Lindos a long walk?"})
    assert body.json()["sources"][0]["kind"] == "island"


def test_greek_draft_gives_greek_sources(client):
    body = client.post("/api/draft", json={"message": "Υπάρχει χώρος στάθμευσης;"}).json()
    assert body["language"] == "el"
    assert "πάρκινγκ" in body["sources"][0]["text"]


def test_handover_returns_reason_and_no_reply(client):
    body = client.post("/api/draft", json={"message": "I want a refund"}).json()
    assert body["status"] == "handover"
    assert body["reply"] == "" and body["sources"] == []
    assert body["reason_title"] == "Refunds and compensation"
    assert body["answered_by"] == "Reservations manager"


def test_empty_message_is_refused(client):
    assert client.post("/api/draft", json={"message": ""}).status_code == 422


def test_service_failure_is_a_clear_503(passages):
    class Broken:
        def handle(self, message):
            raise ConnectionError("Ollama is not running")

    response = TestClient(create_app(Broken())).post("/api/draft", json={"message": "Hi"})
    assert response.status_code == 503
    assert "reply by hand" in response.json()["detail"]


@pytest.mark.parametrize(
    ("decision", "reply", "label"),
    [("approve", "Same", "Approved"), ("approve", "Edited", "Approved with edits"),
     ("handover", "Same", "Handed to a person"), ("reject", "Same", "Rejected"),
     ("assign", "Same", "Marked for a colleague: pass it on yourself")],
)
def test_review_records_the_decision_without_guest_text(client, decision, reply, label):
    body = client.post("/api/review", json={
        "decision": decision, "reply": reply, "original": "Same", "sources": ["PARKING-01"],
    }).json()
    assert body == {"decision": label, "sent": False}
    entry = client.app.state.decisions[-1]
    assert entry["decision"] == label and entry["sources"] == ["PARKING-01"]
    assert set(entry) == {"time", "decision", "sources"}


def test_review_refuses_an_unknown_decision(client):
    assert client.post("/api/review", json={"decision": "send"}).status_code == 422


def test_review_keeps_the_sources_list_as_sent_and_only_pack_ids(client):
    """The list is passed straight through, not joined and split, so an ID is never cut at a
    comma; anything that is not a pack ID is dropped."""
    client.post("/api/review", json={
        "decision": "reject",
        "sources": ["PARKING-01", "My name is Jane Doe, room 4", "PARKING-01,POOL-01"],
    })
    assert client.app.state.decisions[-1]["sources"] == ["PARKING-01"]


def test_review_refuses_more_than_20_sources(client):
    response = client.post("/api/review", json={"decision": "reject",
                                                "sources": ["PARKING-01"] * 21})
    assert response.status_code == 422
    assert client.app.state.decisions == []


def test_review_logs_each_source_id_once(client):
    client.post("/api/review", json={"decision": "reject",
                                     "sources": ["PARKING-01", " PARKING-01", "PARKING-01"]})
    assert client.app.state.decisions[-1]["sources"] == ["PARKING-01"]
