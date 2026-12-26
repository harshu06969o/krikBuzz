from random import Random
from uuid import UUID

from app.domain.cricket import Card, Outcome

WEIGHTS = {
    Outcome.DOT: 25,
    Outcome.ONE: 32,
    Outcome.TWO: 12,
    Outcome.THREE: 2,
    Outcome.FOUR: 13,
    Outcome.SIX: 6,
    Outcome.BOWLED: 5,
    Outcome.WIDE: 3,
    Outcome.NO_BALL: 2,
}


def choose(card: Card, seed: UUID, seq: int) -> Outcome:
    weights = [
        0
        if (card.free_hit and key == Outcome.BOWLED)
        or (card.illegal_streak >= 2 and not key.legal)
        else weight
        for key, weight in WEIGHTS.items()
    ]
    return Random(f"{seed}:{seq}").choices(list(WEIGHTS), weights)[0]
