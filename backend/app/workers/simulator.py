"""Poll persisted due times. Each contender must pass the locked due check."""

import asyncio

from sqlalchemy import text

from app.database.append import Factory, append
from app.utils.log import event


async def poll(sessions: Factory) -> None:
    async with sessions() as db:
        matches = (
            await db.scalars(
                text("""
            SELECT id FROM matches WHERE next_due_at<=statement_timestamp()
            ORDER BY next_due_at LIMIT 32
        """)
            )
        ).all()
    for match in matches:
        try:
            async with asyncio.timeout(2):
                await append(sessions, match, scheduled=True)
        except Exception as exc:
            event("tick_failed", kind=type(exc).__name__)


async def supervise(sessions: Factory) -> None:
    while True:
        try:
            await poll(sessions)
        except Exception as exc:
            event("poll_failed", kind=type(exc).__name__)
            await asyncio.sleep(0.4)
        await asyncio.sleep(0.1)
