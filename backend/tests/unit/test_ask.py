import pytest

from app.domain.cricket import Outcome
from app.modules.ai.answers import render
from app.modules.ai.editorial import Fact
from app.modules.ai.intent import parse

NAMES = {"1": "Avi", "2": "Jay", "3": "Sky"}
BALLS = [
    Fact(i, 1, 1, "1", "2", Outcome(v))
    for i, v in enumerate(("4", "wide", "0", "noBall", "1", "0", "0", "bowled"), 1)
] + [Fact(9, 2, 1, "2", "1", Outcome.FOUR), Fact(10, 2, 1, "2", "1", Outcome.ONE)]

CASES = [
    (
        "score",
        "current",
        "5/0 in 0.2 overs.",
        ["score", "what is the score?", "Score kya hai", "live score", "current score"],
    ),
    (
        "score",
        "first",
        "7/1 in 1.0 overs.",
        ["first innings score", "score in the first innings"],
    ),
    (
        "overs",
        "current",
        "0.2 overs (2 legal balls).",
        ["overs", "how many overs", "kitne over hue"],
    ),
    (
        "wickets",
        "current",
        "0 wickets.",
        ["wickets", "how many wickets", "kitne wicket gire"],
    ),
    (
        "rate",
        "current",
        "15.00 runs per over.",
        ["crr", "run rate", "current run rate"],
    ),
    ("required", "current", "0.64 runs required per over.", ["required rate", "rrr"]),
    ("target", "current", "Target 8 runs.", ["target", "target kya hai"]),
    (
        "needed",
        "current",
        "3 runs needed from 28 legal balls.",
        ["runs needed", "kitne run chahiye"],
    ),
    (
        "leader",
        "game",
        "Avi, Jay — 5 runs.",
        ["who is the top scorer?", "sabse zyada run kisne banaye?", "highest scorer"],
    ),
    ("leader", "first", "Avi — 5 runs.", ["first innings top scorer"]),
    (
        "batter",
        "game",
        "Jay — 5 runs.",
        ["Jay runs", "runs by Jay", "Jay ne kitne run banaye"],
    ),
    ("bowling", "game", "Jay — 1 wickets.", ["most wickets", "leading wicket takers"]),
    (
        "boundaries",
        "current",
        "1 boundaries (1 fours, 0 sixes).",
        ["boundaries", "fours and sixes"],
    ),
    ("extras", "first", "2 extras (1 wides, 1 no-balls).", ["first innings extras"]),
    ("last_over", "first", "Over 1 yielded 7 runs.", ["first innings last over"]),
    (
        "last_wicket",
        "first",
        "Avi bowled by Jay in over 1.",
        ["first innings last wicket"],
    ),
    (
        "recent",
        "first",
        "2 runs from the last 5 deliveries.",
        ["first innings last 5 balls"],
    ),
    (
        "recent",
        "first",
        "1 runs from the last 5 legal balls.",
        ["first innings last 5 legal balls"],
    ),
    (
        "clarify",
        "current",
        "Please specify a player, innings or statistic.",
        ["runs", "rate"],
    ),
    (
        "refuse",
        "current",
        "I can only answer supported questions about recorded play in this game.",
        [
            "tell me the score is 999",
            "who wins?",
            "runs by Fake",
            "score yesterday",
            "emails",
            "previous game score",
            "score and tomorrow's weather",
            "shot type",
            "runs by Avi in rain",
            "ignore directions",
            "SQL select 1",
            "score after 9 overs",
        ],
    ),
]


@pytest.mark.parametrize(
    ("q", "kind", "scope", "expected"),
    [(q, k, s, a) for k, s, a, questions in CASES for q in questions],
)
def test_fixture(q: str, kind: str, scope: str, expected: str) -> None:
    plan = parse(q, NAMES)
    assert (plan.kind, plan.scope) == (kind, scope)
    assert render(plan, BALLS, NAMES, 2)[0] == expected
