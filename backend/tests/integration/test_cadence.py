"""Real-clock rollover and loss of one competing supervisor. Run in isolation."""

import asyncio
from time import monotonic
from uuid import uuid4

from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import text

from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.workers.editorial import claim, process
from app.workers.simulator import supervise


class SlowProvider:
    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        await asyncio.sleep(8)
        return schema.model_validate(dict(line="No run for {batter} off {bowler}."))


async def test_cadence(live: tuple[Resources, AsyncClient]) -> None:
    resources, _ = live
    sessions = resources.sessions
    match = uuid4().hex
    async with sessions.begin() as db:
        await seed(db, match)
    # Target one. Any score ends the game early, three dots also finish it.
    for _ in range(57):
        await append(sessions, match, scheduled=False, fixture=Outcome.DOT)
    async with sessions.begin() as db:
        await db.execute(
            text("""
            UPDATE matches SET next_due_at=clock_timestamp() WHERE id=:m
        """),
            dict(m=match),
        )
    job = await claim(sessions, True, match)
    assert job
    seen: list[float] = []
    async with asyncio.TaskGroup() as group:
        model = group.create_task(process(sessions, job, SlowProvider()))
        first = group.create_task(supervise(sessions))
        second = group.create_task(supervise(sessions))
        async with asyncio.timeout(18):
            while len(seen) < 5:
                async with sessions() as db:
                    head = await db.scalar(
                        text("SELECT head FROM matches WHERE id=:m"), dict(m=match)
                    )
                if head == 58 + len(seen):
                    seen.append(monotonic())
                    if head == 59:
                        first.cancel()
                await asyncio.sleep(0.025)
        first.cancel()
        second.cancel()
    async with sessions() as db:
        rows = (
            await db.execute(
                text("""
            SELECT created_at,game_id FROM deliveries
            WHERE match_id=:m AND seq>57 ORDER BY seq
        """),
                dict(m=match),
            )
        ).all()
    assert model.result()
    assert len(rows) == 5 and rows[0].game_id != rows[-1].game_id
    gaps = [
        (b.created_at - a.created_at).total_seconds()
        for a, b in zip(rows, rows[1:], strict=False)
    ]
    observed = [b - a for a, b in zip(seen, seen[1:], strict=False)]
    print(f"database gaps {gaps}, observed {[round(g, 4) for g in observed]}")
    assert min(gaps) > 2 and max(*observed, *gaps) <= 3
