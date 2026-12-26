import asyncio
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.database.session import Resources
from app.middleware.http import failure

router = APIRouter(prefix="/api")


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class Readiness(BaseModel):
    status: Literal["ready"] = "ready"
    postgres: bool
    redis: bool
    simulatorAgeMs: int | None = None


@router.get("/health")
async def health() -> Health:
    return Health()


@router.get("/ready", response_model=Readiness)
async def ready(request: Request) -> Readiness | Response:
    resources: Resources = request.app.state.resources
    postgres, redis = await resources.probe()
    age = None
    if postgres:
        try:
            async with asyncio.timeout(resources.timeout):
                age = await resources.simulator_age()
        except Exception:
            postgres = False
    if not postgres or not redis or age is None or age > 7500:
        response = failure(request, 503, "NOT_READY", "Dependencies unavailable")
        response.headers.update(
            {
                "X-Postgres-Ready": str(postgres).lower(),
                "X-Redis-Ready": str(redis).lower(),
            }
        )
        return response
    return Readiness(postgres=postgres, redis=redis, simulatorAgeMs=age)
