"""One deterministic innings. No clock, storage, transport or random draws."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

OVERS = 5
BALLS = 6 * OVERS
Result = Literal["tie", "chased", "defended"]


class Outcome(StrEnum):
    DOT = "0"
    ONE = "1"
    TWO = "2"
    THREE = "3"
    FOUR = "4"
    SIX = "6"
    BOWLED = "bowled"
    WIDE = "wide"
    NO_BALL = "noBall"

    @property
    def legal(self) -> bool:
        return self not in (Outcome.WIDE, Outcome.NO_BALL)

    @property
    def bat(self) -> int:
        return int(self) if self.isdigit() else 0

    @property
    def runs(self) -> int:
        return self.bat + int(not self.legal)


class Record(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


class Batter(Record):
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    bowled_by: str | None = None


class Bowler(Record):
    runs: int = 0
    legal_balls: int = 0
    wickets: int = 0


class Fall(Record):
    player_id: str
    runs: int
    legal_balls: int


class Score(Record):
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float | None
    required_rate: float | None


class Pick(Record):
    innings: int
    over: int


class Card(Record):
    innings: int
    target: int | None
    batting: dict[str, Batter]
    bowling: dict[str, Bowler]
    striker: str
    non_striker: str
    bowler: str
    runs: int = 0
    legal_balls: int = 0
    wides: int = 0
    no_balls: int = 0
    wickets: int = 0
    falls: list[Fall] = []
    free_hit: bool = False
    illegal_streak: int = 0
    over_started: bool = False

    @property
    def over(self) -> int:
        return self.legal_balls // 6 + 1

    @property
    def done(self) -> bool:
        return (
            self.legal_balls == BALLS
            or self.wickets == 10
            or (self.target is not None and self.runs >= self.target)
        )

    def result(self) -> Result | None:
        if not self.done or self.target is None:
            return None
        if self.runs >= self.target:
            return "chased"
        return "tie" if self.runs == self.target - 1 else "defended"

    def eligible(self) -> Pick | None:
        if self.done:
            return Pick(innings=2, over=1) if self.innings == 1 else None
        offered = self.over + int(self.over_started)
        if offered <= OVERS:
            return Pick(innings=self.innings, over=offered)
        return Pick(innings=2, over=1) if self.innings == 1 else None

    def score(self) -> Score:
        n = self.legal_balls
        return Score(
            runs=self.runs,
            wickets=self.wickets,
            legal_balls=n,
            overs=f"{n // 6}.{n % 6}",
            run_rate=round(6 * self.runs / n, 2) if n else None,
            required_rate=round(6 * (self.target - self.runs) / (BALLS - n), 2)
            if self.target is not None and not self.done
            else None,
        )


def opening(target: int | None = None) -> Card:
    # Player IDs are stable side-position keys in the immutable demo roster.
    side = 1 if target is None else 2
    return Card(
        innings=side,
        target=target,
        batting={f"{side}-{i}": Batter() for i in range(1, 12)},
        bowling={f"{3 - side}-{i}": Bowler() for i in range(7, 12)},
        striker=f"{side}-1",
        non_striker=f"{side}-2",
        bowler=f"{3 - side}-7",
    )


def reduce_ball(before: Card, outcome: Outcome) -> Card:
    if before.done or (before.free_hit and outcome == Outcome.BOWLED):
        raise ValueError("Unreachable delivery")
    card = before.model_copy(deep=True)
    bat = card.batting[card.striker]
    bowl = card.bowling[card.bowler]
    bat.balls += int(outcome != Outcome.WIDE)
    bat.runs += outcome.bat
    bat.fours += int(outcome == Outcome.FOUR)
    bat.sixes += int(outcome == Outcome.SIX)
    card.runs += outcome.runs
    bowl.runs += outcome.runs
    card.over_started = True
    if not outcome.legal:
        card.wides += int(outcome == Outcome.WIDE)
        card.no_balls += int(outcome == Outcome.NO_BALL)
        card.illegal_streak += 1
        card.free_hit = card.free_hit or outcome == Outcome.NO_BALL
        return card

    card.illegal_streak = 0
    card.free_hit = False
    card.legal_balls += 1
    bowl.legal_balls += 1
    if outcome == Outcome.BOWLED:
        card.wickets += 1
        bowl.wickets += 1
        bat.bowled_by = card.bowler
        card.falls.append(
            Fall(player_id=card.striker, runs=card.runs, legal_balls=card.legal_balls)
        )
        if not card.done:
            card.striker = f"{card.innings}-{card.wickets + 2}"
    elif outcome.bat % 2:
        card.striker, card.non_striker = card.non_striker, card.striker
    if card.legal_balls % 6 == 0:
        card.over_started = False
        if not card.done:
            card.striker, card.non_striker = card.non_striker, card.striker
            card.bowler = f"{3 - card.innings}-{6 + card.over}"
    return card
