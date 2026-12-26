from collections import Counter

from app.domain.cricket import Outcome
from app.modules.ai.editorial import Fact
from app.modules.ai.intent import Intent


def scope_number(plan: Intent, current: int) -> int:
    return {"current": current, "first": 1, "second": 2, "game": 0}[plan.scope]


def units(n: int, noun: str) -> str:
    plurals = {"boundary": "boundaries", "six": "sixes", "delivery": "deliveries"}
    label = noun if n == 1 else plurals.get(noun, noun + "s")
    return f"{n} {label}"


def leaders(totals: Counter[str], names: dict[str, str], unit: str) -> str:
    top = max(totals.values(), default=0)
    if not top:
        return f"No {unit} recorded yet."
    tied = ", ".join(names[k] for k in sorted(totals) if totals[k] == top)
    return f"{tied} — {units(top, unit[:-1])}."


def render(
    plan: Intent, events: list[Fact], names: dict[str, str], current: int
) -> tuple[str, list[int]]:
    kind = plan.kind
    inn = scope_number(plan, current)
    if kind == "clarify":
        return "Please specify a player, innings or statistic.", []
    if kind == "refuse":
        return (
            "I can only answer supported questions about recorded play in this game.",
            [],
        )
    if inn > current:
        return "That innings has not started.", []
    rows = [f for f in events if not inn or f.innings == inn]
    refs = [f.seq for f in rows[-1:]]
    runs = sum(f.outcome.runs for f in rows)
    balls = sum(f.outcome.legal for f in rows)
    wickets = [f for f in rows if f.outcome == Outcome.BOWLED]
    target = 1 + sum(f.outcome.runs for f in events if f.innings == 1)
    totals = Counter[str]()
    for f in rows:
        if f.outcome != Outcome.WIDE:
            totals[f.batter] += f.outcome.bat
    if kind == "score":
        return f"{runs}/{len(wickets)} in {balls // 6}.{balls % 6} overs.", refs
    if kind == "overs":
        return f"{balls // 6}.{balls % 6} overs ({balls} legal balls).", refs
    if kind == "wickets":
        return f"{units(len(wickets), 'wicket')}.", [f.seq for f in wickets]
    if kind == "rate":
        return (
            f"{runs * 6 / balls:.2f} runs per over." if balls else "No legal balls yet."
        ), refs
    if kind in ("target", "required", "needed"):
        if inn != 2:
            return "A target applies only to the chase.", []
        refs = [f.seq for f in events if f.innings == 1][-1:] + refs
        needed = max(0, target - runs)
        if kind == "target":
            return f"Target {target} runs.", refs
        if kind == "needed":
            return (
                f"{units(needed, 'run')} needed from "
                f"{units(30 - balls, 'legal ball')}.",
                refs,
            )
        if balls == 30 or not needed or len(wickets) == 10:
            return "Chase complete.", refs
        return f"{needed * 6 / (30 - balls):.2f} runs required per over.", refs
    if kind == "leader":
        top = max(totals.values(), default=0)
        return leaders(totals, names, "runs"), [
            f.seq for f in rows if totals[f.batter] == top and f.outcome.bat
        ][-8:]
    if kind == "bowling":
        return leaders(Counter(f.bowler for f in wickets), names, "wickets"), [
            f.seq for f in wickets
        ]
    if kind == "batter" and plan.player:
        who = plan.player
        if who not in totals:
            return f"{names[who]} has faced no counted balls.", []
        return f"{names[who]} — {units(totals[who], 'run')}.", [
            f.seq for f in rows if f.batter == who
        ][-8:]
    if kind == "boundaries":
        boundaries = [f for f in rows if f.outcome.bat in (4, 6)]
        fours = sum(f.outcome.bat == 4 for f in boundaries)
        return (
            f"{units(len(boundaries), 'boundary')} ({units(fours, 'four')}, "
            f"{units(len(boundaries) - fours, 'six')})."
        ), [f.seq for f in boundaries[-8:]]
    if kind == "extras":
        extras = [f for f in rows if not f.outcome.legal]
        wd = sum(f.outcome == Outcome.WIDE for f in extras)
        return (
            f"{units(len(extras), 'extra')} ({units(wd, 'wide')}, "
            f"{units(len(extras) - wd, 'no-ball')}).",
            [f.seq for f in extras[-8:]],
        )
    if kind == "last_wicket":
        if not wickets:
            return "No wicket yet.", []
        w = wickets[-1]
        return f"{names[w.batter]} bowled by {names[w.bowler]} in over {w.over}.", [
            w.seq
        ]
    if kind == "last_over":
        n = balls // 6
        if not n:
            return "No completed over yet.", []
        selected = [f for f in rows if f.over == n]
        return f"Over {n} yielded {sum(f.outcome.runs for f in selected)} runs.", [
            f.seq for f in selected
        ]
    if kind == "recent" and plan.count:
        selected = [f for f in rows if not plan.legal or f.outcome.legal][-plan.count :]
        unit = "legal balls" if plan.legal else "deliveries"
        if not selected:
            return f"No {unit} yet.", []
        return (
            f"{units(sum(f.outcome.runs for f in selected), 'run')} from the last "
            f"{units(len(selected), 'legal ball' if plan.legal else 'delivery')}."
        ), [f.seq for f in selected]
    raise ValueError("Invalid intent")
