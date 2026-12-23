from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.config.settings import Settings, load_settings
from app.database.session import connect
from app.middleware.http import http_error, invalid, observe
from app.modules.status import router as status_router
from app.realtime.probe import router as probe_router
from app.utils.log import event


def create_app(settings: Settings, *, worker: bool = False) -> FastAPI:
    role = "worker" if worker else "api"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            async with connect(settings) as app.state.resources:
                event(
                    "started",
                    role=role,
                    ai="configured" if settings.ai_configured else "unavailable",
                )
                yield
        finally:
            event("stopped", role=role)

    app = FastAPI(
        title="Krikbuzz Live",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(status_router)
    if not worker:
        app.state.origin = settings.public_origin
        app.include_router(probe_router)
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[settings.public_origin],
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )
    app.middleware("http")(observe)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, invalid)
    return app


def api() -> FastAPI:
    return create_app(load_settings())
