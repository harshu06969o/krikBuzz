"""One poll per active match. Notifications only accelerate committed reads."""

import asyncio
import re
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from uuid import uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.database.append import MAX_SEQ, Factory
from app.modules.matches import batch
from app.utils.log import event

router = APIRouter()
Frame = tuple[int | None, str]
Queue = asyncio.Queue[Frame]


async def listen(engine: AsyncEngine, wake: Callable[[str], None]) -> None:
    while True:
        try:
            async with engine.connect() as db:
                conn = (await db.get_raw_connection()).driver_connection

                def received(_: object, pid: int, channel: str, match: str) -> None:
                    wake(match)

                assert conn is not None
                closed = asyncio.Event()
                conn.add_termination_listener(lambda _, done=closed: done.set())
                await conn.add_listener("krik_live", received)
                try:
                    await closed.wait()
                finally:
                    if not conn.is_closed():
                        await conn.remove_listener("krik_live", received)
        except Exception:
            event("listener_unavailable")
            await asyncio.sleep(2)


async def heads(db: AsyncSession, match: str) -> tuple[int, int] | None:
    row = (
        await db.execute(
            text("""
        SELECT head,coalesce((SELECT max(id) FROM public_updates WHERE match_id=:m),0)
        FROM matches WHERE id=:m
    """),
            dict(m=match),
        )
    ).first()
    return (row[0], row[1]) if row else None


@dataclass
class Channel:
    sessions: Factory
    match: str
    fans: set[Queue] = field(default_factory=set)
    init: asyncio.Lock = field(default_factory=asyncio.Lock)
    signal: asyncio.Event = field(default_factory=asyncio.Event)
    lag: int = 0
    seq: int = 0
    aux: int = 0
    task: asyncio.Task[None] | None = None

    def publish(self, frame: Frame) -> None:
        for queue in self.fans:
            if queue.full():
                queue.get_nowait()
                queue.put_nowait((-1, ""))
            else:
                queue.put_nowait(frame)

    async def poll(self) -> None:
        async with self.sessions() as db:
            high = await heads(db, self.match)
            if not high:
                return
            head, aux = high
            self.lag = head - self.seq
            if self.seq < head:
                for b in await batch(db, self.match, self.seq, head):
                    self.publish((b.seq, b.model_dump_json(by_alias=True)))
                    self.seq = b.seq
            if self.aux < aux and self.seq == head:
                rows = await db.execute(
                    text("""
                    SELECT id,CAST(frame AS text) FROM public_updates
                    WHERE match_id=:m AND id>:a AND id<=:h ORDER BY id LIMIT 128
                """),
                    dict(m=self.match, a=self.aux, h=aux),
                )
                for key, frame in rows:
                    self.publish((None, frame))
                    self.aux = key

    async def run(self) -> None:
        while True:
            self.signal.clear()
            try:
                await self.poll()
            except Exception:
                event("stream_repair_pending")
            with suppress(TimeoutError):
                await asyncio.wait_for(self.signal.wait(), 0.15)


class Hub:
    def __init__(self, sessions: Factory):
        self.sessions = sessions
        self.channels: dict[str, Channel] = {}

    def wake(self, match: str) -> None:
        if channel := self.channels.get(match):
            channel.signal.set()

    async def close(self) -> None:
        tasks = [c.task for c in self.channels.values() if c.task]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def deny(ws: WebSocket, status: int, code: str, **details: object) -> None:
    rid = str(uuid4())
    await ws.send_denial_response(
        JSONResponse(
            {
                "error": dict(
                    code=code,
                    message="Refresh snapshot and reconnect"
                    if status == 409
                    else "Upgrade rejected",
                    requestId=rid,
                    **details,
                )
            },
            status_code=status,
            headers={"X-Request-Id": rid},
        )
    )


async def write(ws: WebSocket, c: Channel, q: Queue, pos: int, head: int) -> None:
    async def send(frame: str) -> None:
        await asyncio.wait_for(ws.send_text(frame), 3)

    async def replay(end: int) -> None:
        nonlocal pos
        while pos < end:
            async with c.sessions() as db:
                page = await batch(db, c.match, pos, end)
            if not page:
                raise TimeoutError
            for b in page:
                if b.seq != pos + 1:
                    raise TimeoutError
                await send(b.model_dump_json(by_alias=True))
                pos = b.seq

    await replay(head)
    while True:
        seq, frame = await q.get()
        if seq is None:
            await send(frame)
        elif seq < 0:
            raise TimeoutError
        elif seq > pos:
            await replay(seq - 1)
            await send(frame)
            pos = seq


@router.websocket("/ws")
async def stream(ws: WebSocket) -> None:
    origins = ws.headers.getlist("origin")
    params = ws.query_params
    match = params.get("matchId", "")
    since = params.get("since")
    if (
        (origins and origins != [ws.app.state.origin])
        or len(ws.scope["query_string"]) > 256
        or len(params.multi_items()) != len(params)
        or set(params) - {"matchId", "since"}
        or not re.fullmatch("[a-zA-Z0-9_-]{1,64}", match)
        or (
            since is not None
            and (not re.fullmatch("[0-9]{1,16}", since) or int(since) > MAX_SEQ)
        )
    ):
        return await deny(ws, 400, "UPGRADE_REJECTED")
    hub: Hub = ws.app.state.hub
    channel = hub.channels.setdefault(match, Channel(hub.sessions, match))
    q: Queue = asyncio.Queue(128)
    channel.fans.add(q)
    try:
        async with channel.init, hub.sessions() as db:
            high = await heads(db, match)
            if high and channel.task is None:
                channel.seq, channel.aux = high
                channel.task = asyncio.create_task(channel.run())
        if high is None:
            return await deny(ws, 404, "NOT_FOUND")
        head, aux = high
        pos = head if since is None else int(since)
        if pos > head:
            return await deny(ws, 409, "FUTURE_CURSOR", lastSeq=head)
        await ws.accept(headers=[(b"x-node-id", ws.app.state.node.encode())])
        writer = asyncio.create_task(write(ws, channel, q, pos, head))
        reader = asyncio.create_task(ws.receive())
        try:
            await asyncio.wait([reader, writer], return_when=asyncio.FIRST_COMPLETED)
            if reader.done():
                msg = reader.result()
                if msg["type"] == "websocket.receive":
                    await ws.close(code=1008, reason="Read only")
            else:
                await writer
        finally:
            reader.cancel()
            writer.cancel()
            await asyncio.gather(reader, writer, return_exceptions=True)
    except WebSocketDisconnect:
        pass
    except Exception:
        with suppress(Exception):
            await asyncio.wait_for(
                ws.close(code=1013, reason="Resume from last seq"), 1
            )
    finally:
        channel.fans.discard(q)
        if not channel.fans:
            hub.channels.pop(match, None)
            if channel.task:
                channel.task.cancel()
                await asyncio.gather(channel.task, return_exceptions=True)


@router.websocket("/{path:path}")
async def unknown(ws: WebSocket) -> None:
    await deny(ws, 400, "UPGRADE_REJECTED")
