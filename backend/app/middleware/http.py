from collections.abc import Awaitable, Callable
from http import HTTPStatus
from time import perf_counter
from uuid import uuid4

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.utils.log import event


def failure(request: Request, status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "requestId": request.state.request_id,
            }
        },
        status_code=status,
    )


async def http_error(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, HTTPException)
    status = HTTPStatus(exc.status_code)
    response = failure(request, status, status.name, status.phrase)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


async def invalid(request: Request, exc: Exception) -> Response:
    return failure(request, 422, "INVALID_REQUEST", "Request validation failed")


async def observe(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = perf_counter()
    request.state.request_id = str(uuid4())
    try:
        response = await call_next(request)
    except Exception:
        response = failure(request, 500, "INTERNAL_ERROR", "Request failed")
    elapsed = round((perf_counter() - start) * 1000, 2)
    response.headers.update(
        {
            "X-Request-Id": request.state.request_id,
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
            "Server-Timing": f"app;dur={elapsed}",
        }
    )
    event(
        "response",
        requestId=request.state.request_id,
        status=response.status_code,
        durationMs=elapsed,
    )
    return response
