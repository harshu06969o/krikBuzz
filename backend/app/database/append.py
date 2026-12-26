"""The only match writer. A committed match head names a complete prefix."""

from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.database.seed import new_game
from app.domain.cricket import Card, Outcome, opening, reduce_ball
from app.domain.selection import choose

PERIOD = timedelta(seconds=2.5)
MAX_SEQ = 2**53 - 1
Factory = async_sessionmaker[AsyncSession]


class UnknownMatch(Exception):
    pass


def cursor(value: int) -> int:
    if type(value) is not int or not 0 <= value <= MAX_SEQ:
        raise ValueError("Unsafe cursor")
    return value


async def append(
    sessions: Factory,
    match: str,
    *,
    scheduled: bool,
    clock: Callable[[], datetime] | None = None,
    fixture: Outcome | None = None,
) -> int | None:
    async with sessions.begin() as db:
        row = (
            await db.execute(
                text("""
            SELECT head,current_game,next_due_at FROM matches WHERE id=:match
            FOR UPDATE
        """),
                dict(match=match),
            )
        ).one_or_none()
        if row is None:
            raise UnknownMatch
        now: datetime = (
            clock() if clock else await db.scalar(text("SELECT clock_timestamp()"))
        )
        if scheduled and row.next_due_at > now:
            return None

        seq = cursor(row.head + 1)
        game = row.current_game
        current = (
            await db.execute(
                text("""
            SELECT g.seed,i.snapshot FROM games g JOIN innings i
            ON i.game_id=g.id AND i.number=g.innings WHERE g.id=:game
        """),
                dict(game=game),
            )
        ).one()
        before = (
            Card.model_validate(current.snapshot) if current.snapshot else opening()
        )
        outcome = fixture if fixture is not None else choose(before, current.seed, seq)
        after = reduce_ball(before, outcome)
        boundary = outcome.legal and after.legal_balls % 6 == 0
        args = dict(
            match=match,
            game=game,
            seq=seq,
            inn=before.innings,
            over=before.over,
            striker=before.striker,
            partner=before.non_striker,
            bowler=before.bowler,
            outcome=outcome.value,
            number=before.legal_balls % 6 + 1 if outcome.legal else None,
            score=after.score().model_dump_json(),
            now=now,
            snapshot=after.model_dump_json(),
            end=now if after.done else None,
            legal=int(outcome.legal),
            runs=outcome.runs,
            status="complete" if boundary else "void" if after.done else "started",
        )
        await db.execute(
            text("""
            INSERT INTO deliveries(match_id,seq,game_id,innings,over_no,striker,
                non_striker,bowler,outcome,legal_ball_number,score_after,created_at)
            VALUES (:match,:seq,:game,:inn,:over,:striker,:partner,:bowler,:outcome,
                :number,CAST(:score AS jsonb),:now)
        """),
            args,
        )
        await db.execute(
            text("""
            UPDATE innings SET snapshot=CAST(:snapshot AS jsonb),finished_at=:end
            WHERE game_id=:game AND number=:inn
        """),
            args,
        )
        await db.execute(
            text("""
            UPDATE over_states SET status=:status,legal=legal+:legal,runs=runs+:runs
            WHERE game_id=:game AND innings=:inn AND over_no=:over
        """),
            args,
        )
        if after.done:
            await db.execute(
                text("""
                INSERT INTO commentary_jobs(match_id,seq,kind)
                VALUES (:match,:seq,'summary')
            """),
                args,
            )
            await db.execute(
                text("""
                UPDATE over_states SET status='cancelled'
                WHERE game_id=:game AND innings=:inn AND status='open'
            """),
                args,
            )
            await db.execute(
                text("""
                UPDATE predictions SET cancelled=true WHERE game_id=:game
                AND innings=:inn AND (over_no>:over OR (over_no=:over AND NOT :full))
            """),
                {**args, "full": boundary},
            )
            if before.innings == 1:
                await db.execute(
                    text("""
                    UPDATE innings SET snapshot=CAST(:chase AS jsonb)
                    WHERE game_id=:game AND number=2
                """),
                    dict(game=game, chase=opening(after.runs + 1).model_dump_json()),
                )
                await db.execute(
                    text("UPDATE games SET innings=2 WHERE id=:game"), args
                )
            else:
                await db.execute(
                    text("""
                    UPDATE games SET result=:result,finished_at=:now WHERE id=:game
                """),
                    {**args, "result": after.result()},
                )
                game = uuid4()
                await new_game(db, match, game, cursor(seq + 1))

        # Keep phase on short poll delays. Never burst through downtime.
        due = row.next_due_at
        if scheduled:
            due += PERIOD
            if due <= now:
                due = now + PERIOD
        await db.execute(
            text("""
            UPDATE matches SET head=:seq,current_game=:next_game,next_due_at=:due,
                last_tick_at=CASE WHEN :scheduled THEN :now ELSE last_tick_at END
            WHERE id=:match
        """),
            {**args, "next_game": game, "due": due, "scheduled": scheduled},
        )
        await db.execute(
            text("""
            INSERT INTO commentary_jobs(match_id,seq) VALUES (:match,:seq)
        """),
            args,
        )
        await db.execute(
            text("""
            INSERT INTO outbox(match_id,kind,ball_seq) VALUES (:match,'ball',:seq)
        """),
            args,
        )
        return seq
