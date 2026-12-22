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
    assert "<span class='source-id'>PARKING-01</span><strong>Parking</strong>" in page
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


def test_log_keeps_only_pack_ids_never_free_text(client):
    client.post(
        "/review",
        data={"decision": "reject",
              "sources": "PARKING-01,Ms Hartley room 12 phone 0700,<script>x</script>,NOPE-99"},
    )
    assert client.app.state.decisions[-1]["sources"] == ["PARKING-01"]


def test_reject_records_rejection(client):
    client.post("/review", data={"decision": "reject", "sources": "PARKING-01"})
    assert client.app.state.decisions[-1]["decision"] == "Rejected"


def test_guest_text_is_escaped(client):
    page = client.post("/draft", data={"message": "<script>alert(1)</script> refund"}).text
    assert "<script>alert(1)</script>" not in page


class BrokenAssistant:
    """Stands in for an assistant whose model or embedding service is down."""

    def handle(self, message):
        raise ConnectionError("Ollama is not running")


def test_page_uses_the_rhodes_design_tokens_and_fonts(client):
    page = client.get("/").text
    for token in ("#FBF8F2", "#12263A", "#1F5F99", "#123F6B", "#F4EEE3", "#E6DCCB", "#8C2350",
                  "#E7C98A"):
        assert token in page
    assert "family=Commissioner" in page and "Noto+Serif+Display" in page
    assert "Lindos · Rhodes · Guest message desk" in page
    assert "min-height: 46px" in page and "@media (max-width: 600px)" in page
    assert "<meta name='viewport'" in page


def test_inbox_lists_invented_messages_as_real_buttons(client):
    page = client.get("/").text
    assert "<aside class='inbox' aria-label='Guest messages'>" in page
    assert page.count("<button type='submit' class='inbox-card'") == 6
    assert "Getting here from the airport" in page
    assert "<span class='tag person'>For a person</span>" in page


def test_picking_an_inbox_message_shows_its_context_and_marks_it_current(client):
    from hotel_assistant.web import SAMPLES

    page = client.post("/draft", data={"message": SAMPLES[0].message, "sample": "0"}).text
    assert "Ms Hartley · Room 12 · arrives Thursday · writes in English" in page
    assert "aria-current='true'" in page
    assert "<span class='source-id'>TRANSFER-01</span>" in page


def test_draft_card_has_labelled_text_area_and_three_human_actions(client):
    page = client.post("/draft", data={"message": "Where can I park my car?"}).text
    assert "<label for='reply' class='visually-hidden'>Draft reply text</label>" in page
    assert "<textarea name='reply' id='reply'" in page
    assert "value='approve' class='btn primary'>Approve reply</button>" in page
    assert "value='handover' class='btn'>Hand to a person</button>" in page
    assert "value='reject' class='btn quiet'>Reject</button>" in page
    assert "Where the answer comes from" in page
    assert "never sends anything" in page


def test_island_source_is_labelled_as_a_general_rhodes_fact(client):
    page = client.post("/draft", data={"message": "Is the Acropolis of Lindos a long walk?"}).text
    assert "<span class='source-id'>LINDOS-01</span>" in page
    assert "General fact about Rhodes" in page


def test_handover_page_uses_the_bougainvillea_card_with_who_answers(client):
    page = client.post("/draft", data={"message": "I want a refund for my room"}).text
    assert "<section class='handover'" in page
    assert "This one needs a member of staff" in page
    assert "Refunds and compensation" in page
    assert "Reservations manager" in page
    assert "I'll answer it myself" in page
    assert "Always handed to a person" in page


def test_live_details_handover_explains_why(client):
    message = "What time does the Acropolis of Lindos open?"
    page = client.post("/draft", data={"message": message}).text
    assert "Hours, prices or tickets of a real place" in page
    assert "<textarea name='reply'" not in page


def test_hand_to_a_person_from_a_draft_is_logged_without_guest_text(client):
    client.post("/review", data={"decision": "handover", "reply": "Guest words",
                                 "original": "Guest words", "sources": "PARKING-01"})
    entry = client.app.state.decisions[-1]
    assert entry["decision"] == "Handed to a person"
    assert "Guest words" not in str(entry)


def test_service_failure_shows_the_escaped_message_and_guidance_not_an_error(passages):
    client = TestClient(create_app(BrokenAssistant()))
    response = client.post("/draft", data={"message": "<b>Hi</b> is there parking?"})
    assert response.status_code == 200
    assert "&lt;b&gt;Hi&lt;/b&gt; is there parking?" in response.text
    assert "<b>Hi</b>" not in response.text
    assert "reply to the guest by hand, or try again" in response.text
    assert "Try again</button>" in response.text


def test_greek_message_draft_and_passages_are_marked_as_greek(client):
    """Screen readers need lang='el' to read Greek with a Greek voice; the page is English."""
    page = client.post(
        "/draft", data={"message": "Γεια σας, υπάρχει χώρος στάθμευσης στο ξενοδοχείο;"}
    ).text
    assert "<html lang='en'>" in page
    assert "<p class='guest-text' lang='el'>Γεια σας" in page
    assert "<textarea name='reply' id='reply' rows='10' lang='el'>" in page
    assert "<p lang='el'>" in page  # the cited passage, shown in Greek
    # The Greek sample in the inbox is marked too; English samples are not.
    assert "<span class='subject' lang='el'>Πρωινό χωρίς γλουτένη</span>" in page
    assert "<span class='subject'>Getting here from the airport</span>" in page


def test_english_message_is_not_marked_as_greek(client):
    page = client.post("/draft", data={"message": "Where can I park my car?"}).text
    assert "<p class='guest-text'>Where can I park" in page
    assert "<textarea name='reply' id='reply' rows='10'>" in page
    assert "<p lang='el'>" not in page


def test_approved_greek_reply_is_marked_as_greek(client):
    page = client.post(
        "/review",
        data={"decision": "approve", "reply": "Το πάρκινγκ είναι δωρεάν [PARKING-01].",
              "original": "Το πάρκινγκ είναι δωρεάν [PARKING-01].", "sources": "PARKING-01"},
    ).text
    assert "<pre class='approved' lang='el'>" in page


def test_text_area_border_meets_non_text_contrast(client):
    """WCAG asks 3:1 for the edge of a control; the field edge uses --muted (#5A6B7B)."""
    page = client.get("/").text
    assert "border: 1px solid var(--muted)" in page
    assert "#D5DFE8; border-radius: 12px" not in page


def test_assign_says_nothing_was_sent_to_the_colleague(client):
    page = client.post("/review", data={"decision": "assign"}).text
    assert "Marked for a colleague: pass it on yourself" in page
    assert "Nothing has been sent to them or to the guest" in page
    assert "Assigned to a colleague" not in page
    assert client.app.state.decisions[-1]["decision"] == (
        "Marked for a colleague: pass it on yourself")
    home = client.get("/").text
    assert "Marked for a person to answer</div><div class='stat-value'>1</div>" in home


def test_decision_log_keeps_only_the_most_recent_500(client):
    for _ in range(502):
        client.post("/review", data={"decision": "reject", "sources": "PARKING-01"})
    client.post("/review", data={"decision": "assign"})
    decisions = client.app.state.decisions
    assert len(decisions) == 500
    assert decisions[-1]["decision"].startswith("Marked for a colleague")
