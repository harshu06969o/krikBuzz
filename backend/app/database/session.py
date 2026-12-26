import asyncio
from collections.abc import AsyncIterator, Awaitable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config.settings import Settings


class Base(DeclarativeBase):
    """Shared Alembic metadata. Store aware timestamps in UTC."""


def engine_for(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.db,
        pool_pre_ping=True,
        pool_size=settings.pool_size,
        max_overflow=0,
        pool_timeout=settings.dependency_timeout,
        hide_parameters=True,
        connect_args={
            "timeout": settings.dependency_timeout,
            "server_settings": {"timezone": "UTC"},
        },
    )


@dataclass(frozen=True)
class Resources:
    sessions: async_sessionmaker[AsyncSession]
    redis: Redis
    timeout: float

    async def simulator_age(self) -> int | None:
        async with self.sessions() as db:
            age = await db.scalar(
                text("""
                SELECT extract(epoch FROM clock_timestamp()-last_tick_at)*1000
                FROM matches WHERE id='demo'
            """)
            )
            return max(0, int(age)) if age is not None else None

    async def postgres_ping(self) -> bool:
        async with self.sessions() as session:
            return bool(await session.scalar(text("SELECT 1")) == 1)

    async def probe(self) -> tuple[bool, bool]:
        async def available(check: Awaitable[object]) -> bool:
            try:
                async with asyncio.timeout(self.timeout):
                    return bool(await check)
            except Exception:
                return False

        pg, cache = await asyncio.gather(
            available(self.postgres_ping()), available(self.redis.ping())
        )
        return pg, cache


@asynccontextmanager
async def connect(settings: Settings) -> AsyncIterator[Resources]:
    async with AsyncExitStack() as stack:
        engine = engine_for(settings)
        stack.push_async_callback(engine.dispose)
        timeout = settings.dependency_timeout
        redis = Redis.from_url(
            settings.cache,
            socket_connect_timeout=timeout,
            socket_timeout=timeout,
            health_check_interval=30,
            max_connections=settings.pool_size,
        )
        stack.push_async_callback(redis.aclose)
        yield Resources(
            async_sessionmaker(engine, expire_on_commit=False), redis, timeout
        )


async def session_for(request: Request) -> AsyncIterator[AsyncSession]:
    """One task per session. Service writes use an explicit session.begin() block."""
    resources: Resources = request.app.state.resources
    async with resources.sessions() as session:
        yield session
