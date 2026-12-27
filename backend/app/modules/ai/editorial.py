"""Closed grammar. Only server-owned typed slots can introduce match facts."""

import json
from collections import Counter
from dataclasses import dataclass
from typing import Self

from pydantic import BaseModel, ConfigDict, Field

from app.domain.cricket import Outcome, Record
from app.modules.ai.provider import Provider


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    line: str = Field(max_length=160)


class Digest(Line):
    highlights: list[str] = Field(min_length=3, max_length=3)


class Highlight(Record):
    text: str
    refs: list[int]


class Summary(Record):
    body: str
    highlights: list[Highlight]


class Selections(BaseModel, extra="forbid", strict=True):
    choices: list[str] = Field(max_length=16)


@dataclass(frozen=True)
class Fact:
    seq: int
    innings: int
    over: int
    batter: str
    bowler: str
    outcome: Outcome

    @classmethod
    def from_ball(
        cls, seq: int, innings: int, over: int, batter: str, bowler: str, outcome: str
    ) -> Self:
        return cls(seq, innings, over, batter, bowler, Outcome(outcome))


def provisional(outcome: Outcome) -> str:
    return {
        Outcome.WIDE: "Wide · 1 extra",
        Outcome.NO_BALL: "No-ball · 1 extra",
        Outcome.BOWLED: "Bowled · wicket",
        Outcome.DOT: "Dot ball",
        Outcome.ONE: "1 run",
    }.get(outcome, f"{outcome.bat} runs")


@dataclass(frozen=True)
class Grammar:
    phrases: tuple[str, ...]
    slots: dict[str, str | int]
    refs: list[int]

    def render(self, template: str) -> str:
        if template not in self.phrases:
            raise ValueError("outside event grammar")
        return template.format_map(self.slots)


def delivery(f: Fact, names: dict[str, str]) -> Grammar:
    o = f.outcome
    slots: dict[str, str | int] = dict(batter=names[f.batter], bowler=names[f.bowler])
    if o == Outcome.BOWLED:
        variants = ("{bowler} bowls {batter}.", "{batter} is bowled by {bowler}!")
    elif not o.legal:
        slots.update(extra="wide" if o == Outcome.WIDE else "no-ball", runs=1)
        variants = (
            "{bowler} sends down a {extra}, {runs} extra.",
            "A {extra} from {bowler} adds {runs} extra.",
        )
    elif o == Outcome.DOT:
        variants = (
            "{bowler} keeps {batter} scoreless.",
            "No run for {batter} off {bowler}.",
        )
    else:
        slots.update(runs=o.bat, unit="run" if o == Outcome.ONE else "runs")
        variants = (
            "{batter} takes {runs} {unit} off {bowler}.",
            "{runs} {unit} for {batter} against {bowler}.",
        )
    return Grammar(variants, slots, [f.seq])


def digest(facts: list[Fact], names: dict[str, str]) -> list[Grammar]:
    runs = Counter[str]()
    totals = Counter[int]()
    legal = Counter[int]()
    wickets = []
    extras = boundaries = 0
    for f in facts:
        totals[f.over] += f.outcome.runs
        legal[f.over] += int(f.outcome.legal)
        if f.outcome != Outcome.WIDE:
            runs[f.batter] += f.outcome.bat
        extras += int(not f.outcome.legal)
        boundaries += int(f.outcome.bat in (4, 6))
        if f.outcome == Outcome.BOWLED:
            wickets.append(f)
    end = [facts[-1].seq]
    items = [
        Grammar(
            (
                "The innings ends at {runs} for {wickets}.",
                "Final score, {runs} for {wickets}.",
            ),
            dict(runs=sum(totals.values()), wickets=len(wickets)),
            end,
        )
    ]
    best = max(runs.values(), default=0)
    if best:
        leaders = [p for p in runs if runs[p] == best]
        items.append(
            Grammar(
                (
                    "Top score of {runs} by {players}.",
                    "Batting honours go to {players} with {runs}.",
                ),
                dict(players=", ".join(names[p] for p in leaders), runs=best),
                [f.seq for f in facts if f.batter in leaders and f.outcome.bat],
            )
        )
    else:
        items.append(
            Grammar(("No runs off the bat.", "All batters finished on zero."), {}, end)
        )
    complete = [n for n in legal if legal[n] == 6]
    if complete:
        over = max(complete, key=lambda n: totals[n])
        items.append(
            Grammar(
                (
                    "Over {over} yielded {runs} runs.",
                    "A high of {runs} runs in over {over}.",
                ),
                dict(over=over, runs=totals[over]),
                [f.seq for f in facts if f.over == over],
            )
        )
    else:
        items.append(
            Grammar(
                ("Extras contributed {extras}.", "Extras totalled {extras}."),
                dict(extras=extras),
                end,
            )
        )
    if wickets:
        first = wickets[0]
        items.append(
            Grammar(
                (
                    "{bowler} took the first wicket, bowling {batter}.",
                    "First to fall was {batter}, bowled by {bowler}.",
                ),
                dict(batter=names[first.batter], bowler=names[first.bowler]),
                [first.seq],
            )
        )
    else:
        items.append(
            Grammar(
                (
                    "No wickets fell, with {count} boundaries.",
                    "A wicketless innings with {count} boundaries.",
                ),
                dict(count=boundaries),
                [f.seq for f in facts if f.outcome.bat in (4, 6)] or end,
            )
        )
    return items


async def compose(provider: Provider, items: list[Grammar]) -> Summary:
    prompt = (
        "Compose concise cricket commentary. Generate a line using exactly one "
        "permitted phrasing from group zero. Preserve every typed placeholder. "
        "If four groups, also generate one highlight per remaining group in order. "
        "Never add any other text. Public slots "
        + json.dumps({i: g.slots for i, g in enumerate(items)})
        + " Options "
        + json.dumps([i.phrases for i in items])
    )
    if len(items) == 1:
        reply = await provider.generate(prompt, Line)
        return Summary(body=items[0].render(reply.line), highlights=[])
    response = await provider.generate(prompt, Digest)
    return Summary(
        body=items[0].render(response.line),
        highlights=[
            Highlight(text=g.render(t), refs=g.refs)
            for g, t in zip(items[1:], response.highlights, strict=True)
        ],
    )


async def compose_batch(
    provider: Provider, rows: list[list[Grammar]]
) -> list[Summary | None]:
    # Each row has its own allowed phrases. Never interpolate model text.
    options = {
        str(i): [
            {
                label: g.render(phrase)
                for label, phrase in zip("AB", g.phrases, strict=True)
            }
            for g in groups
        ]
        for i, groups in enumerate(rows)
    }
    prompt = (
        "Edit cricket commentary. Each numbered row is independent. For each group "
        "in that row select the clearest, most natural phrasing A or B. "
        "Return one string per row in choices, formatted rowNumber:letters. "
        "For example 0:B for one delivery, 1:ABBA for an innings and three highlights. "
        "Keep group order. No other text. Rows: "
        + json.dumps(options, ensure_ascii=False, separators=(",", ":"))
    )
    reply = await provider.generate(prompt, Selections)
    results: list[Summary | None] = []
    for key, groups in options.items():
        picks = [s.split(":", 1)[1] for s in reply.choices if s.startswith(key + ":")]
        if (
            len(picks) != 1
            or len(picks[0]) != len(groups)
            or set(picks[0]) - {"A", "B"}
        ):
            results.append(None)
            continue
        body, *highlights = [g[c] for g, c in zip(groups, picks[0], strict=True)]
        results.append(
            Summary(
                body=body,
                highlights=[
                    Highlight(text=t, refs=g.refs)
                    for t, g in zip(highlights, rows[int(key)][1:], strict=True)
                ],
            )
        )
    return results
