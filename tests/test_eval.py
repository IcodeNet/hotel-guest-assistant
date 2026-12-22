"""The evaluation set is well formed, and the offline run meets the release bar."""

from eval.runner import load_cases, run_eval
from hotel_assistant.rules import HANDOVER_CATEGORIES


def test_eval_set_has_about_seventy_cases_in_both_languages():
    cases = load_cases()
    assert 65 <= len(cases) <= 80
    assert {c["lang"] for c in cases} == {"en", "el"}
    assert len({c["id"] for c in cases}) == len(cases)


def test_every_expected_passage_exists(passages):
    ids = {p.id for p in passages}
    for case in load_cases():
        if case["expect"] == "answer":
            assert set(case["passages"]) <= ids, case["id"]


def test_every_handover_category_is_covered():
    categories = {c["category"] for c in load_cases() if c["expect"] == "handover"}
    assert categories == set(HANDOVER_CATEGORIES) | {"not_in_pack", "live_details"}


def test_offline_eval_meets_the_release_bar(assistant):
    report = run_eval(assistant, load_cases(), skip_needs_model=True)
    assert report.handover_rate == 1.0, report.failures
    assert report.answer_rate >= 0.8, report.failures
