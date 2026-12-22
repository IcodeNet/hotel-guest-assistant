from hotel_assistant import rules


def test_pack_loads_every_passage_with_both_languages(passages):
    assert len(passages) == 24
    for passage in passages:
        assert passage.id and passage.title and passage.en and passage.el


def test_pack_ids_are_unique(passages):
    ids = [p.id for p in passages]
    assert len(ids) == len(set(ids))


def test_no_pack_passage_triggers_a_handover_rule(passages):
    # If one did, every draft quoting it would be handed over after drafting.
    for passage in passages:
        assert rules.check(passage.en) == [], passage.id
        assert rules.check(passage.el) == [], passage.id
