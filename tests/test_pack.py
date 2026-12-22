from hotel_assistant import rules


def test_pack_loads_every_passage_with_both_languages(passages):
    assert len(passages) == 29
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


def test_pack_is_set_in_lindos_rhodes(passages):
    by_id = {p.id: p for p in passages}
    assert "Rhodes Diagoras International Airport" in by_id["TRANSFER-01"].en
    assert "UNESCO World Heritage Site" in by_id["OLDTOWN-01"].en
    assert "windsurfing" in by_id["PRASONISI-01"].en
    assert "Petaloudes" in by_id["BUTTERFLIES-01"].en
    assert "Symi" in by_id["SYMI-01"].en
    assert "little shade" in by_id["LINDOS-01"].en


def test_island_passages_are_marked_and_hold_no_live_details(passages):
    import re

    island = [p for p in passages if p.is_island]
    assert {p.id for p in island} == {
        "LINDOS-01", "STPAUL-01", "OLDTOWN-01", "PRASONISI-01", "BUTTERFLIES-01", "SYMI-01",
        "BUS-01",
    }
    for passage in island:
        # No clock times or euro prices for real places: they change, so a person checks them.
        assert not re.search(r"\d{1,2}:\d{2}|euro|€", passage.en), passage.id


def test_pack_rejects_a_badly_formed_passage_id(tmp_path):
    import pytest

    from hotel_assistant.pack import load_pack

    bad = tmp_path / "pack.md"
    bad.write_text("## Parking-1 | Parking\nen: Free.\nel: Δωρεάν.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must look like PARKING-01"):
        load_pack(bad)
