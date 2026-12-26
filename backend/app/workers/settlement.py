import asyncio

from sqlalchemy import text

from app.database.append import Factory
from app.domain.points import points
from app.utils.log import event


async def settle(sessions: Factory) -> bool:
    async with sessions.begin() as db:
        job = (
            await db.execute(
                text("""
            SELECT s.game_id,s.innings,s.over_no,o.runs,g.match_id
            FROM settlements s JOIN over_states o USING(game_id,innings,over_no)
            JOIN games g ON g.id=s.game_id
            WHERE s.settled_at IS NULL AND o.status='complete'
            ORDER BY s.game_id,s.innings,s.over_no LIMIT 1
            FOR UPDATE OF s SKIP LOCKED
        """)
            )
        ).first()
        if not job:
            return False
        args = dict(
            g=job.game_id,
            i=job.innings,
            n=job.over_no,
            m=job.match_id,
            low=points("0-5", job.runs),
            mid=points("6-10", job.runs),
            high=points("11+", job.runs),
        )
        await db.execute(
            text("""
            UPDATE predictions SET points=CAST(CASE bucket
                WHEN '0-5' THEN CAST(:low AS integer)
                WHEN '6-10' THEN CAST(:mid AS integer)
                ELSE CAST(:high AS integer) END AS smallint)
            WHERE game_id=:g AND innings=:i AND over_no=:n AND NOT cancelled
              AND points IS NULL
        """),
            args,
        )
        await db.execute(
            text("""
            UPDATE settlements SET settled_at=clock_timestamp()
            WHERE game_id=:g AND innings=:i AND over_no=:n
        """),
            args,
        )
        await db.execute(
            text("""
            WITH changed AS (
                INSERT INTO rank_versions VALUES (:g,1)
                ON CONFLICT(game_id) DO UPDATE SET version=rank_versions.version+1
                RETURNING game_id,version
            ) INSERT INTO outbox(match_id,kind,payload)
            SELECT CAST(:m AS varchar),'leaderboard',
                jsonb_build_object('type','leaderboard',
                'matchId',CAST(:m AS varchar),'gameId',game_id,'version',version)
            FROM changed
        """),
            args,
        )
        return True


async def run(sessions: Factory) -> None:
    while True:
        try:
            if await settle(sessions):
                continue
        except Exception as exc:
            event("settlement_failed", kind=type(exc).__name__)
        await asyncio.sleep(0.25)
