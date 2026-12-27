"""Single-instance demo for hosts without a release job or separate worker."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from app.config.settings import Settings, load_settings
from app.database.seed import main as seed
from app.main import create_app


def combined(settings: Settings) -> FastAPI:
    api = create_app(settings)
    worker = create_app(settings, worker=True, batch_editorial=True)
    api_lifespan = api.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with worker.router.lifespan_context(worker), api_lifespan(app):
            yield

    api.router.lifespan_context = lifespan
    return api


def main() -> None:
    settings = load_settings()
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(seed())
    uvicorn.run(
        combined(settings),
        host="0.0.0.0",
        port=8000,
        ws="websockets",
        ws_max_size=1024,
        ws_max_queue=4,
        ws_ping_interval=15,
        ws_ping_timeout=10,
        access_log=False,
        proxy_headers=False,
        timeout_graceful_shutdown=8,
    )


if __name__ == "__main__":
    main()
