import asyncio
import json
import random
from dataclasses import dataclass
from uuid import UUID, uuid4

from google.genai.errors import APIError
from sqlalchemy import text

from app.database.append import Factory
from app.modules.ai.editorial import (
    Fact,
    Grammar,
    Summary,
    compose,
    compose_batch,
    delivery,
    digest,
)
from app.modules.ai.provider import Provider
from app.utils.log import event


@dataclass(frozen=True)
class Job:
    match: str
    seq: int
    kind: str
    token: UUID
    attempts: int
    game: UUID
    innings: int

    def keys(self) -> dict[str, object]:
        return dict(m=self.match, s=self.seq, k=self.kind, t=self.token)


OWNED = """WHERE match_id=:m AND seq=:s AND kind=:k AND lease_token=:t
    AND status='leased' AND available_at>clock_timestamp()"""


async def claim(pool: Factory, oldest: bool, match: str | None = None) -> Job | None:
    token = uuid4()
    async with pool.begin() as db:
        row = (
            await db.execute(
                text("""
          WITH candidate AS (
             SELECT j.match_id,j.seq,j.kind,d.game_id,d.innings
             FROM commentary_jobs j JOIN deliveries d USING(match_id,seq)
             WHERE j.finished_at IS NULL AND j.available_at<=statement_timestamp()
               AND (CAST(:m AS varchar) IS NULL OR j.match_id=:m)
             ORDER BY CASE WHEN :oldest THEN j.queued_at END ASC,
                      j.queued_at DESC,j.seq DESC LIMIT 1 FOR UPDATE OF j SKIP LOCKED
          )
          UPDATE commentary_jobs j SET lease_token=:token,status='leased',
            available_at=clock_timestamp()+interval '15 seconds',attempts=attempts+1
          FROM candidate c WHERE (j.match_id,j.seq,j.kind)=(c.match_id,c.seq,c.kind)
          RETURNING j.match_id,j.seq,j.kind,j.attempts,c.game_id,c.innings
        """),
                dict(token=token, oldest=oldest, m=match),
            )
        ).first()
        if row:
            return Job(
                row.match_id,
                row.seq,
                row.kind,
                token,
                row.attempts,
                row.game_id,
                row.innings,
            )
        return None


async def inputs(pool: Factory, j: Job) -> list[Grammar]:
    async with pool() as db:
        rows = await db.execute(
            text("""
          SELECT seq,innings,over_no,striker,bowler,outcome FROM deliveries
          WHERE match_id=:m AND game_id=:g AND innings=:i AND seq BETWEEN :start AND :s
          ORDER BY seq
        """),
            dict(
                m=j.match,
                g=j.game,
                i=j.innings,
                s=j.seq,
                start=j.seq if j.kind == "commentary" else 1,
            ),
        )
        facts = [Fact.from_ball(*r) for r in rows]
        names = {
            r.player_id: r.name
            for r in await db.execute(
                text("SELECT player_id,name FROM rosters WHERE match_id=:m"),
                dict(m=j.match),
            )
        }
    if j.kind == "summary":
        return digest(facts, names)
    return [delivery(facts[0], names)]


async def renew(pool: Factory, j: Job) -> None:
    while True:
        await asyncio.sleep(5)
        async with pool.begin() as db:
            if not await db.scalar(
                text(
                    """
                UPDATE commentary_jobs SET available_at=clock_timestamp()
                +interval '15 seconds'
            """
                    + OWNED
                    + " RETURNING true"
                ),
                j.keys(),
            ):
                return


async def finish(pool: Factory, j: Job, result: Summary) -> bool:
    async with pool.begin() as db:
        if not await db.scalar(
            text(
                """
            UPDATE commentary_jobs SET status='ready',line=:line,lease_token=NULL,
              finished_at=clock_timestamp()
        """
                + OWNED
                + " RETURNING true"
            ),
            {**j.keys(), "line": result.body},
        ):
            return False
        frame: dict[str, object] = dict(type=j.kind, matchId=j.match, ballSeq=j.seq)
        if j.kind == "summary":
            await db.execute(
                text("""
                INSERT INTO summaries(game_id,innings,body,highlights)
                VALUES(:game,:inn,:body,CAST(:highlights AS jsonb))
            """),
                dict(
                    game=j.game,
                    inn=j.innings,
                    body=result.body,
                    highlights=json.dumps(result.model_dump()["highlights"]),
                ),
            )
            frame.update(
                gameId=str(j.game), innings=j.innings, summary=result.model_dump()
            )
        else:
            frame.update(commentary=result.body, commentaryStatus="ready")
        await db.execute(
            text("""
            INSERT INTO outbox(match_id,kind,ball_seq,payload)
            VALUES(:m,:k,:s,CAST(:payload AS jsonb))
        """),
            {**j.keys(), "payload": json.dumps(frame)},
        )
        return True


async def retry(pool: Factory, j: Job, exc: Exception) -> None:
    delay = random.uniform(0.5, 1) * min(300, 2 ** min(j.attempts, 9))
    async with pool.begin() as db:
        await db.execute(
            text(
                """
            UPDATE commentary_jobs SET lease_token=NULL,status='pending',
                rejected=rejected+:rejected,available_at=clock_timestamp()
                    +make_interval(secs=>:delay)
        """
                + OWNED
            ),
            {
                **j.keys(),
                "rejected": int(isinstance(exc, ValueError)),
                "delay": delay,
            },
        )
    event("editorial_retry", kind=type(exc).__name__)


def cooldown(exc: Exception) -> int:
    if isinstance(exc, APIError):
        if exc.code in (400, 401, 403, 404):
            return 300
        if exc.code == 429:
            return 60
    return 10


async def process_batch(pool: Factory, jobs: list[Job], provider: Provider) -> int:
    heartbeats = [asyncio.create_task(renew(pool, job)) for job in jobs]
    try:
        valid: list[Job] = []
        rows = []
        for job in jobs:
            try:
                rows.append(await inputs(pool, job))
                valid.append(job)
            except Exception as exc:
                await retry(pool, job, exc)
        if not valid:
            return 10
        try:
            async with asyncio.timeout(25):
                results = await compose_batch(provider, rows)
        except Exception as exc:
            for job in valid:
                await retry(pool, job, exc)
            delay = cooldown(exc)
            event("editorial_pause", seconds=delay, kind=type(exc).__name__)
            return delay
        completed = 0
        for job, result in zip(valid, results, strict=True):
            if result is None:
                await retry(pool, job, ValueError("invalid selection"))
            elif await finish(pool, job, result):
                completed += 1
        event("editorial_completed", claimed=len(valid), completed=completed)
        return 10
    finally:
        for task in heartbeats:
            task.cancel()
        await asyncio.gather(*heartbeats, return_exceptions=True)


async def consume_batches(pool: Factory, provider: Provider) -> None:
    # One shared pacing loop for the free web service, including backlog retries.
    while True:
        try:
            jobs = []
            for i in range(8):
                job = await claim(pool, oldest=i >= 6)
                if job is None:
                    break
                jobs.append(job)
            if jobs:
                delay = await process_batch(pool, jobs, provider)
                await asyncio.sleep(delay)
                continue
        except Exception as exc:
            event("editorial_failed", kind=type(exc).__name__)
            await asyncio.sleep(10)
            continue
        await asyncio.sleep(0.4)


async def process(pool: Factory, j: Job, provider: Provider) -> bool:
    heartbeat = asyncio.create_task(renew(pool, j))
    try:
        async with asyncio.timeout(25):
            result = await compose(provider, await inputs(pool, j))
        return await finish(pool, j, result)
    except Exception as exc:
        await retry(pool, j, exc)
        return False
    finally:
        heartbeat.cancel()
        await asyncio.gather(heartbeat, return_exceptions=True)


async def consume(pool: Factory, provider: Provider) -> None:
    n = 0
    while True:
        try:
            job = await claim(pool, n % 4 == 3)
            if job:
                n += 1
                await process(pool, job, provider)
                continue
        except Exception as exc:
            event("editorial_failed", kind=type(exc).__name__)
        await asyncio.sleep(0.4)


async def metrics(pool: Factory) -> None:
    while True:
        try:
            async with pool() as db:
                rows = await db.execute(
                    text("""
                    SELECT kind,count(*) AS total,count(finished_at) AS generated,
                        sum(rejected) AS rejected,extract(epoch FROM now()-
                        min(queued_at)
                          FILTER(WHERE finished_at IS NULL))::float AS oldest,
                        avg(extract(epoch FROM finished_at-queued_at))::float AS latency
                    FROM commentary_jobs GROUP BY kind
                """)
                )
                for row in rows:
                    event("editorial_metrics", **dict(row._mapping))
        except Exception:
            event("metrics_unavailable")
        await asyncio.sleep(60)
