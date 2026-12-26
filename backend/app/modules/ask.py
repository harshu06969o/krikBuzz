import asyncio
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, field_validator
from redis.exceptions import RedisError
from sqlalchemy import text

from app.database.append import cursor
from app.database.session import Resources
from app.domain.cricket import Record
from app.modules.ai.answers import render, scope_number
from app.modules.ai.editorial import Fact
from app.modules.ai.intent import Intent, classify
from app.modules.auth import LIMIT, digest
from app.modules.matches import Seq

router = APIRouter()


class Question(Record):
    question: str = Field(min_length=1, max_length=180)

    @field_validator("question")
    @classmethod
    def valid(cls, q: str) -> str:
        if not q.strip() or not q.isprintable() or len(q.encode()) > 450:
            raise ValueError("Bad question")
        return q.strip()


class Answer(Record):
    answer: str
    intent: str
    scope: str
    game_id: UUID
    as_of_seq: Seq
    evidence: list[Seq]
    mode: str
    refused: bool


async def query(r: Resources, match: str, game: UUID, head: int) -> list[Fact]:
    async with r.sessions() as db:
        rows = await db.execute(
            text("""
            SELECT seq,innings,over_no,striker,bowler,outcome FROM deliveries
            WHERE match_id=:m AND game_id=:g AND seq<=:h ORDER BY seq
        """),
            dict(m=match, g=game, h=head),
        )
        return [Fact.from_ball(*row) for row in rows]


def answer(
    plan: Intent,
    mode: str,
    game: UUID,
    head: int,
    current: int,
    events: list[Fact],
    names: dict[str, str],
) -> Answer:
    body, evidence = render(plan, events, names, current)
    inn = scope_number(plan, current)
    return Answer(
        answer=body,
        intent=plan.kind,
        scope=f"Innings {inn}" if inn else "Game",
        game_id=game,
        as_of_seq=head,
        evidence=evidence,
        mode=mode,
        refused=plan.kind in ("clarify", "refuse"),
    )


@router.post("/api/matches/{match}/ask")
async def ask(match: str, data: Question, request: Request) -> Answer:
    r: Resources = request.app.state.resources
    ip = request.client.host if request.client else "unknown"
    if request.app.state.trust_gateway:
        ip = request.headers.get("x-real-ip") or ip
    try:
        async with asyncio.timeout(r.timeout):
            count = await r.redis.eval(LIMIT, 1, "ask:" + digest(ip).hex())
            if int(count) > 30:
                raise HTTPException(429, headers={"Retry-After": "60"})
    except (TimeoutError, RedisError):
        raise HTTPException(503) from None
    async with r.sessions() as db:
        state = (
            await db.execute(
                text("""
            SELECT m.head,g.id,g.innings FROM matches m JOIN games g
            ON g.id=m.current_game WHERE m.id=:m
        """),
                dict(m=match),
            )
        ).first()
        if not state:
            raise HTTPException(404)
        names = {
            p.player_id: p.name
            for p in await db.execute(
                text("SELECT player_id,name FROM rosters WHERE match_id=:m"),
                dict(m=match),
            )
        }
    head = cursor(state.head)
    plan, mode = await classify(
        request.app.state.parser, request.app.state.ask_slots, data.question, names
    )
    events = await query(r, match, state.id, head)
    return answer(plan, mode, state.id, head, state.innings, events, names)
