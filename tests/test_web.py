"""The staff review screen: drafts are shown for approval, hand-overs show no draft."""

import pytest
from fastapi.testclient import TestClient

from hotel_assistant.web import create_app


@pytest.fixture
def client(assistant):
    return TestClient(create_app(assistant))


def test_home_page_has_the_message_form_and_no_send_notice(client):
    page = client.get("/").text
    assert "Guest message" in page
    assert "never sends anything" in page


def test_answerable_message_shows_draft_with_sources_and_review_buttons(client):
    page = client.post("/draft", data={"message": "Where can I park my car?"}).text
    assert "Draft reply" in page
    assert "[PARKING-01] Parking" in page
    assert "Approve" in page and "Reject" in page


def test_handover_message_shows_reason_and_no_draft(client):
    page = client.post("/draft", data={"message": "I want a refund"}).text
    assert "Hand over to a person" in page
    assert "Nothing has been drafted" in page
    assert "<textarea name='reply'" not in page


def test_review_records_decision_without_guest_text(client):
    page = client.post(
        "/review",
        data={"decision": "approve", "reply": "Edited text", "original": "Draft text",
              "sources": "PARKING-01"},
    ).text
    assert "Approved with edits" in page
    assert "has not been sent" in page
    decisions = client.app.state.decisions
    assert decisions[-1]["decision"] == "Approved with edits"
    assert decisions[-1]["sources"] == ["PARKING-01"]
    assert set(decisions[-1]) == {"time", "decision", "sources"}


def test_reject_records_rejection(client):
    client.post("/review", data={"decision": "reject", "sources": "PARKING-01"})
    assert client.app.state.decisions[-1]["decision"] == "Rejected"


def test_guest_text_is_escaped(client):
    page = client.post("/draft", data={"message": "<script>alert(1)</script> refund"}).text
    assert "<script>alert(1)</script>" not in page
