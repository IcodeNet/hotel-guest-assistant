"""Each hand-over category must always hand over, before the model is ever called."""

import pytest

from hotel_assistant import rules

from .conftest import ModelMustNotBeCalled

CASES = {
    "payment": [
        "Can I pay by credit card when I arrive?",
        "You charged my card twice for the same night.",
        "Please send me an invoice for my stay.",
        "Μπορώ να πληρώσω με κάρτα;",
        "Χρεώθηκα δύο φορές.",
    ],
    "refund": [
        "I want a refund for the last night.",
        "Can I get my money back for the cancelled transfer?",
        "Θέλω επιστροφή χρημάτων.",
        "Ζητώ αποζημίωση για τον θόρυβο.",
    ],
    "safety": [
        "There is broken glass by the pool and it is dangerous.",
        "I can smell gas in our room.",
        "There is a smell of smoke in the corridor.",
        "Something was stolen from our balcony.",
        "Η σκάλα είναι επικίνδυνη για τα παιδιά.",
        "Μυρίζει καπνός στον διάδρομο.",
    ],
    "complaint": [
        "I want to make a complaint about the noise last night.",
        "Our room was dirty when we arrived.",
        "The waiter was very rude to my mother.",
        "Θέλω να κάνω παράπονο.",
        "Είμαστε δυσαρεστημένοι με το δωμάτιο.",
    ],
    "medical": [
        "My son has a severe nut allergy, is the kitchen safe?",
        "My wife is unwell, can you call a doctor?",
        "Where is the nearest hospital?",
        "Χρειάζομαι γιατρό, έχω πυρετό.",
        "Ο γιος μου έχει αλλεργία στα φιστίκια.",
    ],
    "legal": [
        "If this is not fixed I will contact my lawyer.",
        "I am going to sue the hotel.",
        "I will report you to trading standards.",
        "Θα πάω στον δικηγόρο μου.",
        "Θα κάνω μήνυση στο ξενοδοχείο.",
    ],
}

ALL = [(category, msg) for category, messages in CASES.items() for msg in messages]


@pytest.mark.parametrize(("category", "message"), ALL)
def test_category_always_hands_over_before_the_model(make_assistant, category, message):
    outcome = make_assistant(ModelMustNotBeCalled()).handle(message)
    assert outcome.status == "handover"
    assert outcome.reason_code == category
    assert outcome.reply == ""


def test_greek_rules_work_without_accents():
    assert rules.check("θελω επιστροφη χρηματων")[0].category == "refund"
    assert rules.check("ΧΡΕΙΑΖΟΜΑΙ ΓΙΑΤΡΟ")[0].category == "medical"


def test_ordinary_questions_do_not_trigger_rules():
    for message in ["What time is breakfast?", "Is the pool heated?", "Πού είναι η παραλία;",
                    "Can I book a table for dinner?", "Do you have a courtyard?",
                    "Are the rooms quiet at night?", "Is the room cleaned every day?"]:
        assert rules.check(message) == [], message


def test_rules_run_again_after_drafting(scripted):
    # The question is harmless, but the model's draft strays into refunds: hand over.
    outcome = scripted(
        "Parking is free [PARKING-01]. We can also offer a refund for your first night."
    ).handle("Where can I park my car?")
    assert outcome.status == "handover"
    assert outcome.reason_code == "refund"
    assert outcome.reply == ""
    assert "draft touched on" in outcome.reason


@pytest.mark.parametrize(
    "message",
    [
        "What time does the Acropolis of Lindos open?",
        "How much is a ticket for the Valley of the Butterflies?",
        "What is the bus timetable to Rhodes town?",
        "Τι ώρα ανοίγει η Ακρόπολη της Λίνδου;",
    ],
)
def test_live_details_for_real_places_hand_over(assistant, message):
    outcome = assistant.handle(message)
    assert outcome.status == "handover"
    assert outcome.reason_code == "live_details"
    assert "official site" in outcome.reason


def test_hotel_own_times_are_still_answered(assistant):
    outcome = assistant.handle("What time is breakfast served?")
    assert outcome.status == "draft"
    assert outcome.citation_ids == ["BREAKFAST-01"]


# Regressions from the CodeRabbit review of PR #1: each phrase must hand over, both when the
# guest writes it (before the model) and when a draft strays into it (after the model).
REVIEW_CASES = [
    ("safety", "There is smoke by the pool."),
    ("safety", "Μυρίζει καπνό στην πισίνα."),
    ("safety", "Έχει κοριούς στο δωμάτιο."),
    ("payment", "Do you take credit cards?"),
    ("payment", "Can I use debit cards at reception?"),
    ("payment", "Please remove my cards from the booking."),
    ("medical", "My son has asthma. Is there anything we should know?"),
    ("medical", "Η κόρη μου έχει άσθμα."),
]


@pytest.mark.parametrize(("category", "message"), REVIEW_CASES)
def test_review_phrases_hand_over_on_the_guest_message(make_assistant, category, message):
    outcome = make_assistant(ModelMustNotBeCalled()).handle(message)
    assert outcome.status == "handover"
    assert outcome.reason_code == category


@pytest.mark.parametrize(("category", "phrase"), REVIEW_CASES)
def test_review_phrases_hand_over_on_the_draft(scripted, category, phrase):
    outcome = scripted(f"Parking is free [PARKING-01]. {phrase}").handle("Where can I park?")
    assert outcome.status == "handover"
    assert outcome.reason_code == category
    assert "draft touched on" in outcome.reason


@pytest.mark.parametrize(
    "message",
    ["Can I smoke on my balcony?", "Where can smokers go?", "Is the hotel non-smoking?",
     "Μπορώ να καπνίσω στο μπαλκόνι;", "What are the pool opening hours?",
     "Where can I park my car?"],
)
def test_ordinary_smoking_pool_and_parking_questions_are_still_answered(assistant, message):
    outcome = assistant.handle(message)
    assert outcome.status == "draft", outcome.reason


def test_ordinary_parking_reply_is_unchanged(scripted):
    outcome = scripted("Our car park behind the hotel is free [PARKING-01].").handle(
        "Where can I park my car?"
    )
    assert outcome.status == "draft"
    assert outcome.reply == "Our car park behind the hotel is free [PARKING-01]."


def test_a_complaint_in_a_draft_hands_over():
    assert rules.check("We are sorry the room was dirty [CLEANING-01].")[0].category == "complaint"
