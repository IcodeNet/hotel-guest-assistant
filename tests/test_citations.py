"""A reply must cite at least one passage it was given, or it becomes a hand-over."""


def test_reply_without_citation_becomes_handover(scripted):
    outcome = scripted("Parking is free behind the building.").handle("Where can I park my car?")
    assert outcome.status == "handover"
    assert outcome.reason_code == "no_citation"
    assert outcome.reply == ""


def test_citation_to_an_invented_passage_does_not_count(scripted):
    outcome = scripted("We have a gym [GYM-01].").handle("Where can I park my car?")
    assert outcome.status == "handover"
    assert outcome.reason_code == "no_citation"


def test_model_saying_not_in_pack_becomes_handover(scripted):
    outcome = scripted("NOT_IN_PACK").handle("Where can I park my car?")
    assert outcome.status == "handover"
    assert outcome.reason_code == "not_in_pack"


def test_question_the_pack_does_not_answer_hands_over_without_calling_the_model(make_assistant):
    from .conftest import ModelMustNotBeCalled

    outcome = make_assistant(ModelMustNotBeCalled()).handle("Do you have a helipad?")
    assert outcome.status == "handover"
    assert outcome.reason_code == "not_in_pack"


def test_cited_reply_becomes_a_draft_with_its_sources(scripted):
    outcome = scripted(
        "Our car park behind the hotel is free [PARKING-01].\n\nThe Hotel Aster front desk"
    ).handle("Where can I park my car?")
    assert outcome.status == "draft"
    assert outcome.citation_ids == ["PARKING-01"]
    assert outcome.citations[0].title == "Parking"
