import asyncio
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.config.settings import Settings, load_settings
from app.database.session import connect, engine_for
from app.middleware.http import http_error, invalid, observe
from app.modules.ai.moderation import Moderator
from app.modules.ai.provider import Gemini
from app.modules.ask import router as ask_router
from app.modules.auth import hasher
from app.modules.auth import router as auth_router
from app.modules.chat import router as chat_router
from app.modules.matches import router as match_router
from app.modules.predictions import router as picks_router
from app.modules.push import router as push_router
from app.modules.status import router as status_router
from app.realtime import relay
from app.realtime.hub import Hub, listen
from app.realtime.hub import router as stream_router
from app.realtime.probe import router as probe_router
from app.utils.log import event
from app.workers import editorial, push
from app.workers.settlement import run as settle
from app.workers.simulator import supervise


def create_app(
    settings: Settings, *, worker: bool = False, batch_editorial: bool = False
) -> FastAPI:
    role = "worker" if worker else "api"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            async with connect(settings) as app.state.resources:
                if not worker:
                    app.state.hash_slots = asyncio.Semaphore(2)
                    app.state.dummy_hash = await asyncio.to_thread(
                        hasher.hash, secrets.token_bytes(32)
                    )
                event(
                    "started",
                    role=role,
                    ai="configured" if settings.ai_configured else "unavailable",
                )
                if worker:
                    if not settings.ai_configured:
                        event(
                            "ai_unavailable",
                            missing="GEMINI_API_KEY or GEMINI_MODEL",
                        )
                    async with asyncio.TaskGroup() as group:
                        pool = app.state.resources.sessions
                        writers = [
                            group.create_task(editorial.metrics(pool)),
                            group.create_task(relay.publish(pool, settings)),
                        ]
                        if settings.push_enabled:
                            writers.append(group.create_task(push.run(pool, settings)))
                        if settings.ai_configured and batch_editorial:
                            event("editorial_batch", size=8, intervalSeconds=10)
                            writers.append(
                                group.create_task(
                                    editorial.consume_batches(pool, Gemini(settings))
                                )
                            )
                        elif settings.ai_configured:
                            writers.extend(
                                group.create_task(
                                    editorial.consume(pool, Gemini(settings))
                                )
                                for _ in range(3)
                            )
                        scores = group.create_task(settle(app.state.resources.sessions))
                        task = group.create_task(
                            supervise(app.state.resources.sessions)
                        )
                        try:
                            yield
                        finally:
                            task.cancel()
                            scores.cancel()
                            for writer in writers:
                                writer.cancel()
                else:
                    hub = app.state.hub = Hub(app.state.resources.sessions)
                    engine = engine_for(settings)
                    listeners = [
                        asyncio.create_task(job)
                        for job in (
                            listen(engine, hub.wake),
                            relay.subscribe(hub, settings),
                            relay.monitor(hub, settings.node_id),
                        )
                    ]
                    try:
                        yield
                    finally:
                        for listener in listeners:
                            listener.cancel()
                        await asyncio.gather(*listeners, return_exceptions=True)
                        await hub.close()
                        await engine.dispose()
        finally:
            event("stopped", role=role)

    app = FastAPI(
        redirect_slashes=False,
        title="Krikbuzz Live",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(status_router)
    app.state.node = settings.node_id
    app.state.origin = settings.public_origin
    app.state.trust_gateway = settings.trust_gateway
    if not worker:
        app.state.push_key = (
            settings.vapid_public_key if settings.push_enabled else None
        )
        app.include_router(push_router)
        app.state.parser = Gemini(settings)
        app.state.ask_slots = asyncio.Semaphore(3)
        app.include_router(ask_router)
        app.state.moderator = Moderator(Gemini(settings))
        app.include_router(chat_router)
        app.include_router(auth_router)
        app.include_router(match_router)
        app.include_router(picks_router)
        app.include_router(probe_router)
        app.include_router(stream_router)
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[settings.public_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["Retry-After", "X-Request-Id"],
        )
    app.middleware("http")(observe)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, invalid)
    return app


def api() -> FastAPI:
    return create_app(load_settings())
