import pytest

CASES = [
    ("Where can I park my car?", "PARKING-01"),
    ("What time is check-in?", "CHECKIN-01"),
    ("When is breakfast served?", "BREAKFAST-01"),
    ("Do you have vegan food?", "DIET-01"),
    ("How do I get from the airport to the hotel?", "TRANSFER-01"),
    ("Can we bring our dog?", "PETS-01"),
    ("What is the Wi-Fi password?", "WIFI-01"),
    ("Is the pool heated?", "POOL-01"),
    ("Τι ώρα σερβίρεται το πρωινό;", "BREAKFAST-01"),
    ("Υπάρχει χώρος στάθμευσης;", "PARKING-01"),
    ("Μπορούμε να φέρουμε τον σκύλο μας;", "PETS-01"),
]


@pytest.mark.parametrize(("message", "expected"), CASES)
def test_retrieval_returns_the_right_passage_first(assistant, message, expected):
    top_passage, _score = assistant.retrieve(message)[0]
    assert top_passage.id == expected


def test_unrelated_question_scores_below_the_bar(assistant):
    scores = [score for _p, score in assistant.retrieve("Do you have a helipad?")]
    assert all(score < assistant.min_score for score in scores)
