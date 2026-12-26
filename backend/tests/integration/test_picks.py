import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event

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
    assert (await c.post(path,json={**data,"over":3})).status_code==201
    for _ in range(19):
        await append(r.sessions, match, scheduled=False, fixture=Outcome.BOWLED)
    prev = (await c.get(path)).json()["previous"]
    assert prev["picks"][2]["cancelled"] and prev["viewer"]["points"] == 10
