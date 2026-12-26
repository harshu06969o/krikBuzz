import asyncio
import math
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import Field, field_validator
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.append import MAX_SEQ, cursor
from app.database.session import Resources
from app.domain.cricket import Record
from app.modules.ai.moderation import Moderator, normalize
from app.modules.auth import Viewer
from app.modules.matches import DB, Seq, head_for

router = APIRouter(prefix="/api/matches/{match}/chat")

WINDOW = """
local now=redis.call('TIME')
local us=now[1]*1000000+now[2]
redis.call('ZREMRANGEBYSCORE',KEYS[1],'-inf',us-10000000)
if redis.call('ZCARD',KEYS[1])>=5 then
    local first=redis.call('ZRANGE',KEYS[1],0,0,'WITHSCORES')
    return 10000000-us+tonumber(first[2])
end
redis.call('ZADD',KEYS[1],us,ARGV[1])
redis.call('PEXPIRE',KEYS[1],10000)
return 0
"""


class Candidate(Record):
    text: str = Field(max_length=1000)
    client_message_id: UUID = Field(default_factory=uuid4)

    @field_validator("text")
    @classmethod
    def clean(cls, value: str) -> str:
        return normalize(value)


class Message(Record):
    type: Literal["chat"] = "chat"
    id: Seq
    match_id: str
    user_id: UUID
    name: str
    text: str
    created_at: datetime


class History(Record):
    messages: list[Message]
    has_more: bool


async def limit(r: Resources, match: str, user: UUID) -> None:
    try:
        async with asyncio.timeout(r.timeout):
            wait = int(
                await r.redis.eval(WINDOW, 1, f"chat:{match}:{user}", uuid4().hex)
            )
    except (RedisError, TimeoutError):
        raise HTTPException(503, headers={"Retry-After": "2"}) from None
    if wait:
        raise HTTPException(429, headers={"Retry-After": str(math.ceil(wait / 1e6))})


@router.get("")
async def history(
    match: str, db: DB, since: int = Query(0, ge=0, le=MAX_SEQ)
) -> History:
    await head_for(db, match)
    rows = (
        (
            await db.execute(
                text("""
        SELECT c.id,match_id,user_id,name,body AS text,c.created_at
        FROM chat c JOIN users u ON u.id=c.user_id
        WHERE match_id=:m AND c.id>:since ORDER BY c.id LIMIT 101
    """),
                dict(m=match, since=since),
            )
        )
        .mappings()
        .all()
    )
    return History(
        messages=[Message.model_validate(r) for r in rows[:100]],
        has_more=len(rows) > 100,
    )


async def existing(
    db: AsyncSession, match: str, user: UUID, data: Candidate
) -> Message | None:
    row = (
        (
            await db.execute(
                text("""
        SELECT c.id,match_id,user_id,name,body AS text,c.created_at
        FROM chat c JOIN users u ON c.user_id=u.id
        WHERE match_id=:m AND user_id=:u AND client_id=:k
    """),
                dict(m=match, u=user, k=data.client_message_id),
            )
        )
        .mappings()
        .first()
    )
    if row and row["text"] != data.text:
        raise HTTPException(409)
    return Message.model_validate(row) if row else None


@router.post("", status_code=201)
async def post(
    match: str, data: Candidate, user: Viewer, request: Request, db: DB
) -> Message:
    async with db.begin():
        await head_for(db, match)
        if old := await existing(db, match, user.id, data):
            return old
    await limit(request.app.state.resources, match, user.id)
    moderator: Moderator = request.app.state.moderator
    allowed = await moderator.check(data.text)
    if allowed is None:
        raise HTTPException(503, headers={"Retry-After": "3"})
    if not allowed:
        raise HTTPException(422)
    async with db.begin():
        # Serialize identity allocation with commit order, never across model I/O.
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:m,42))"), dict(m=match)
        )
        if old := await existing(db, match, user.id, data):
            return old
        row = (
            await db.execute(
                text("""
            INSERT INTO chat(match_id,user_id,body,client_id)
            VALUES (:m,:u,:body,:key) RETURNING id,created_at
        """),
                dict(m=match, u=user.id, body=data.text, key=data.client_message_id),
            )
        ).one()
        message = Message(
            id=cursor(row.id),
            match_id=match,
            user_id=user.id,
            name=user.name,
            text=data.text,
            created_at=row.created_at,
        )
        await db.execute(
            text("""
            INSERT INTO outbox(match_id,kind,payload)
            VALUES (:m,'chat',CAST(:p AS jsonb))
        """),
            dict(m=match, p=message.model_dump_json(by_alias=True)),
        )
        return message
