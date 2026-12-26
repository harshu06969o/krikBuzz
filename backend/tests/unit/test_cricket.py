from uuid import UUID

import pytest

from app.database.append import MAX_SEQ, cursor
from app.domain.cricket import Card, Outcome, Pick, opening, reduce_ball
from app.domain.selection import choose


def play(*values: str, target: int | None = None) -> Card:
    card = opening(target)
    for value in values:
        card = reduce_ball(card, Outcome(value))
    return card


def test_legal_progression() -> None:
    initial = opening()
    assert initial.score().run_rate is None and initial.score().overs == "0.0"
    assert initial.eligible() == Pick(innings=1, over=1)
    assert reduce_ball(initial, Outcome.WIDE).eligible() == Pick(innings=1, over=2)
    assert initial.wides == 0
    fifth = play(*"00000", "wide", "noBall")
    assert fifth.legal_balls == 5 and fifth.runs == 2 and fifth.free_hit
    assert fifth.batting["1-1"].balls == 6
    sixth = reduce_ball(fifth, Outcome.ONE)
    assert sixth.striker == "1-1" and sixth.non_striker == "1-2"
    assert sixth.bowler == "2-8" and sixth.bowling["2-7"].runs == 3
    assert sixth.score().overs == "1.0" and sixth.score().run_rate == 3
    assert not sixth.free_hit and sixth.eligible() == Pick(innings=1, over=2)
    wicket = play(*"00000", "bowled")
    assert (wicket.striker, wicket.non_striker) == ("1-2", "1-3")
    assert wicket.batting["1-1"].bowled_by == "2-7"
    assert wicket.bowling["2-7"].wickets == 1


def test_free_hit_and_weighted_selection() -> None:
    card = play("noBall", "wide")
    with pytest.raises(ValueError):
        reduce_ball(card, Outcome.BOWLED)
    for n in range(500):
        choice = choose(card, UUID(int=7), n)
        assert choice.legal and choice != Outcome.BOWLED
        assert choose(card, UUID(int=7), n) == choice
    assert not reduce_ball(card, Outcome.DOT).free_hit


def test_endings() -> None:
    assert play(*"0" * 24).eligible() == Pick(innings=1, over=5)
    assert play(*"0" * 25).eligible() == Pick(innings=2, over=1)
    assert play(*"0" * 25, target=10).eligible() is None
    all_out = play(*(["bowled"] * 10))
    assert all_out.done and all_out.legal_balls == 10
    with pytest.raises(ValueError):
        reduce_ball(all_out, Outcome.FOUR)
    assert opening(10).score().required_rate == 2
    win = play("wide", target=1)
    assert win.result() == "chased" and win.legal_balls == 0
    assert win.score().required_rate is None
    assert play(*"0" * 30, target=1).result() == "tie"
    assert play(*"0" * 30, target=2).result() == "defended"
    assert play(*"0" * 29, "6", target=6).result() == "chased"


def test_cursor() -> None:
    assert cursor(MAX_SEQ) == MAX_SEQ
    for bad in (-1, True, MAX_SEQ + 1):
        with pytest.raises(ValueError):
            cursor(bad)
