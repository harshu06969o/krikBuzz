import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event, text

from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.domain.points import BUCKETS, bucket, points
from app.workers.settlement import settle


def test_points() -> None:
    assert [bucket(t) for t in (0, 5, 6, 10, 11)] == [
        "0-5",
        "0-5",
        "6-10",
        "6-10",
        "11+",
    ]
    assert [[points(p, t) for t in (5, 6, 11)] for p in BUCKETS] == [
        [10, 3, 0],
        [3, 10, 3],
        [0, 3, 10],
    ]


async def test_window(live: tuple[Resources, AsyncClient]) -> None:
    r, c = live
    match = uuid4().hex
    async with r.sessions.begin() as db:
        await seed(db, match)
    token = (
        await c.post(
            "/api/auth/signup",
            json=dict(
                name="Sky", email=f"{uuid4()}@example.test", password=token_urlsafe()
            ),
        )
    ).json()["token"]
    c.headers["Authorization"] = "Bearer " + token
    path = f"/api/matches/{match}/predictions"
    data = dict(innings=1, over=1, bucket="6-10")
    for bad in (dict(innings=True), dict(over=1.0), dict(bucket="6"), dict(userId="x")):
        assert (await c.post(path, json={**data, **bad})).status_code == 422
    results = await asyncio.gather(*(c.post(path, json=data) for _ in range(25)))
    assert sorted(res.status_code for res in results) == [201] + [409] * 24
    await append(r.sessions, match, scheduled=False, fixture=Outcome.WIDE)
    assert (await c.post(path, json=data)).json()["eligiblePrediction"]["over"] == 2
    for value in "411000":
        await append(r.sessions, match, scheduled=False, fixture=Outcome(value))
    assert (await c.post(path, json={**data, "over": 2})).status_code == 201
    engine = r.sessions.kw["bind"].sync_engine

    def fail(*args: object) -> None:
        if "INSERT INTO outbox" in str(args[2]):
            raise RuntimeError("crash")

    event.listen(engine, "before_cursor_execute", fail)
    try:
        with pytest.raises(RuntimeError):
            await settle(r.sessions)
    finally:
        event.remove(engine, "before_cursor_execute", fail)
    while await settle(r.sessions):
        pass
    assert not await settle(r.sessions)
    result = (await c.get(path)).json()
    assert result["viewer"]["points"] == 10 and result["version"] == 1
    await append(r.sessions, match, scheduled=False, fixture=Outcome.BOWLED)
    assert (await c.post(path, json={**data, "over": 3})).status_code == 201
    for _ in range(19):
        await append(r.sessions, match, scheduled=False, fixture=Outcome.BOWLED)
    prev = (await c.get(path)).json()["previous"]
    assert prev["picks"][2]["cancelled"] and prev["viewer"]["points"] == 10


@pytest.mark.parametrize("pick_first", [False, True])
async def test_first_ball_lock_order(
    live: tuple[Resources, AsyncClient], pick_first: bool
) -> None:
    r, c = live
    match = uuid4().hex
    async with r.sessions.begin() as db:
        await seed(db, match)
    token = (
        await c.post(
            "/api/auth/signup",
            json=dict(
                name="Fan", email=f"{uuid4()}@example.test", password=token_urlsafe()
            ),
        )
    ).json()["token"]
    path = f"/api/matches/{match}/predictions"

    async def pick() -> int:
        return (
            await c.post(
                path,
                headers={"Authorization": "Bearer " + token},
                json=dict(innings=1, over=1, bucket="0-5"),
            )
        ).status_code

    async def wide() -> int:
        return (
            await append(r.sessions, match, scheduled=False, fixture=Outcome.WIDE)
        ) or 0

    # Hold the row until PostgreSQL has queued both real contenders in order.
    first, second = (pick, wide) if pick_first else (wide, pick)
    async with asyncio.timeout(5), r.sessions.begin() as db:
        await db.execute(
            text("SELECT id FROM matches WHERE id=:m FOR UPDATE"), dict(m=match)
        )
        tasks = []
        for n, call in enumerate((first, second), 1):
            tasks.append(asyncio.create_task(call()))
            for _ in range(100):
                count = await db.scalar(
                    text("""
                    SELECT count(*) FROM pg_stat_activity
                    WHERE datname=current_database() AND wait_event_type='Lock'
                    AND query LIKE '%FROM matches%FOR UPDATE%'
                """)
                )
                if count == n:
                    break
                await db.execute(text("SELECT pg_stat_clear_snapshot()"))
                await asyncio.sleep(0.005)
            assert count == n
    assert await asyncio.gather(*tasks) == ([201, 1] if pick_first else [1, 409])
