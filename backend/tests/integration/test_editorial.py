import json
from uuid import uuid4

import pytest
from httpx import AsyncClient
from pydantic import BaseModel
from sqlalchemy import text

from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.modules.ai.editorial import Fact, delivery, digest
from app.workers.editorial import claim, process, process_batch


class Replies:
    fault = ""

    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        if self.fault == "429":
            raise RuntimeError("429")
        choices = json.loads(prompt[prompt.index("[") :])
        data = dict(line=self.fault or choices[0][-1])
        if len(choices) > 1:
            data["highlights"] = [c[-1] for c in choices[1:]]
        return schema.model_validate(data)


class BatchReplies:
    calls = 0

    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        self.calls += 1
        rows = json.loads(prompt.split("Rows: ")[1])
        picks = [key + ":" + "B" * len(groups) for key, groups in rows.items()]
        picks[0] = "0:invented six"
        return schema.model_validate({"choices": picks[::-1]})


async def test_batch_isolation(live: tuple[Resources, AsyncClient]) -> None:
    r, client = live
    match = uuid4().hex
    async with r.sessions.begin() as db:
        await seed(db, match)
    for _ in range(30):
        await append(r.sessions, match, scheduled=False, fixture=Outcome.DOT)
    jobs = []
    while job := await claim(r.sessions, True, match):
        jobs.append(job)
    assert len(jobs) == 31
    provider = BatchReplies()
    group = jobs[:6] + jobs[-2:]
    assert await process_batch(r.sessions, group, provider) == 10
    assert provider.calls == 1
    path = "/api/matches/" + match
    balls = (await client.get(path + "/balls")).json()["balls"]
    assert balls[0]["commentaryStatus"] == "pending"
    assert sum(b["commentaryStatus"] == "ready" for b in balls) == 6
    assert len((await client.get(path)).json()["reports"]["1"]["highlights"]) == 3
    assert not await process(r.sessions, group[1], Replies())


def test_rejections() -> None:
    fact = Fact(1, 1, 1, "a", "b", Outcome.WIDE)
    names = {"a": "Ali", "b": "Dev"}
    g = delivery(fact, names)
    for sample in (
        "Four at cover",
        "{bowler} bowls {batter}.",
        "50!",
        "No-ball",
        "The crowd roars.",
        "{bowler} sends down a wide, 2 extras.",
    ):
        with pytest.raises(ValueError, match="outside event grammar"):
            g.render(sample)
    assert g.render(g.phrases[0]) == "Dev sends down a wide, 1 extra."
    assert len(digest([fact], names)) == 4


async def test_leases(live: tuple[Resources, AsyncClient]) -> None:
    r, c = live
    m = uuid4().hex
    pool = r.sessions
    async with pool.begin() as db:
        await seed(db, m)
    for _ in range(30):
        await append(pool, m, scheduled=False, fixture=Outcome.ONE)
    provider = Replies()
    old = await claim(pool, True, m)
    assert old

    async def expire() -> None:
        # Expire explicitly even if the test VM corrects its wall clock backwards.
        async with pool.begin() as db:
            await db.execute(
                text("""
                UPDATE commentary_jobs SET available_at='-infinity'::timestamptz
                WHERE match_id=:m AND finished_at IS NULL
            """),
                dict(m=m),
            )

    await expire()
    new = await claim(pool, True, m)
    assert new and old.seq == new.seq
    assert not await process(pool, old, provider)
    assert await process(pool, new, provider)
    assert not await process(pool, new, provider)
    for fault in ("429", "Six over cover"):
        provider.fault = fault
        job = await claim(pool, False, m)
        assert job and not await process(pool, job, provider)
        await expire()
    provider.fault = ""
    while job := await claim(pool, False, m):
        assert await process(pool, job, provider)
    path = "/api/matches/" + m
    balls = (await c.get(path + "/balls")).json()["balls"]
    assert len(balls) == 30 and all(b["commentaryStatus"] == "ready" for b in balls)
    report = (await c.get(path)).json()["reports"]["1"]
    assert len(report["highlights"]) == 3
    assert "wicketless" in report["highlights"][-1]["text"]
    async with pool() as db:
        assert (
            await db.scalar(
                text("""
            SELECT count(*) FROM outbox WHERE match_id=:m AND kind='commentary'
        """),
                dict(m=m),
            )
            == 30
        )
