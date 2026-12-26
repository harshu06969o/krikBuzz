"""Reference totals use literal event codes, independent of Outcome properties."""

from uuid import UUID

from app.domain.cricket import opening, reduce_ball
from app.domain.points import BUCKETS, points
from app.domain.selection import choose


def test_hundred_games() -> None:
    seq = 0
    for game in range(100):
        target = None
        for side in (1, 2):
            card = opening(target)
            runs = wickets = balls = extras = total = 0
            while True:
                seq += 1
                event = choose(card, UUID(int=game), seq)
                code = event.value
                if code in ("wide", "noBall"):
                    extras += 1
                    add = 1
                else:
                    balls += 1
                    wickets += int(code == "bowled")
                    add = 0 if code == "bowled" else int(code)
                total += add
                runs += add
                card = reduce_ball(card, event)
                assert (card.runs, card.legal_balls, card.wickets) == (
                    runs,
                    balls,
                    wickets,
                )
                assert sum(p.runs for p in card.batting.values()) + extras == runs
                assert sum(b.runs for b in card.bowling.values()) == runs
                if code not in ("wide", "noBall") and balls % 6 == 0:
                    idx = 0 if total < 6 else 1 if total < 11 else 2
                    assert [points(p, total) for p in BUCKETS] == [
                        [10, 3, 0],
                        [3, 10, 3],
                        [0, 3, 10],
                    ][idx]
                    total = 0
                done = (
                    balls >= 30
                    or wickets >= 10
                    or (target is not None and runs >= target)
                )
                assert done == card.done
                if done:
                    break
            if side == 1:
                target = runs + 1
            else:
                assert target is not None
                assert card.result() == (
                    "chased"
                    if runs >= target
                    else "tie"
                    if runs == target - 1
                    else "defended"
                )
