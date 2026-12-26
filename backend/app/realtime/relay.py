"""Redis carries disposable wakeups. PostgreSQL owns both public cursors."""

import asyncio
from collections import deque
from time import monotonic

from redis.asyncio import Redis
from sqlalchemy import text

from app.config.settings import Settings
from app.database.append import Factory
from app.realtime.hub import Hub
from app.utils.log import event


def client(s: Settings) -> Redis:
    return Redis.from_url(
        s.cache,
        decode_responses=True,
        max_connections=2,
        socket_timeout=s.dependency_timeout,
        socket_connect_timeout=s.dependency_timeout,
    )


async def publish(pool: Factory, s: Settings) -> None:
    async with client(s) as redis:
        while True:
            try:
                async with pool.begin() as db:
                    rows = (
                        await db.execute(
                            text("""
                        SELECT id,match_id FROM outbox WHERE published_at IS NULL
                        ORDER BY created_at,id LIMIT 64 FOR UPDATE SKIP LOCKED
                    """)
                        )
                    ).all()
                    if rows:
                        async with (
                            asyncio.timeout(2),
                            redis.pipeline(transaction=False) as pipe,
                        ):
                            for key, m in rows:
                                pipe.publish(f"krik:{s.app_env}:wake:{m}", str(key))
                            await pipe.execute()
                        await db.execute(
                            text("""
                            UPDATE outbox SET published_at=now()
                            WHERE id=ANY(CAST(:ids AS uuid[]))
                        """),
                            dict(ids=[r.id for r in rows]),
                        )
                await asyncio.sleep(0.08 if not rows else 0.01)
            except Exception as exc:
                event("relay_retry", kind=type(exc).__name__)
                await asyncio.sleep(1)


async def subscribe(hub: Hub, s: Settings) -> None:
    recent: deque[str] = deque(maxlen=1024)
    prefix = f"krik:{s.app_env}:wake:"
    while True:
        try:
            async with client(s) as redis, redis.pubsub() as pub:
                await pub.psubscribe(prefix + "*")
                for channel in hub.channels.values():
                    channel.signal.set()
                async for msg in pub.listen():
                    if msg["type"] == "pmessage" and msg["data"] not in recent:
                        recent.append(msg["data"])
                        hub.wake(msg["channel"][len(prefix) :])
        except Exception:
            event("subscriber_retry")
            await asyncio.sleep(1)


async def monitor(hub: Hub, node: str) -> None:
    while True:
        start = monotonic()
        await asyncio.sleep(15)
        channels = list(hub.channels.values())
        event(
            "node_metrics",
            node=node,
            loopDelayMs=round((monotonic() - start - 15) * 1000, 2),
            sockets=sum(len(c.fans) for c in channels),
            matches=len(channels),
            seqLag=max((c.lag for c in channels), default=0),
        )
