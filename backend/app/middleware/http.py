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


async def guard(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    origins = request.headers.getlist("origin")
    if origins and origins != [request.app.state.origin]:
        return failure(request, 403, "FORBIDDEN", "Origin denied")
    if any(
        k.lower() in {"token", "access_token", "authorization"}
        for k in request.query_params
    ):
        return failure(request, 400, "BAD_REQUEST", "Use Authorization header")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            return failure(request, 413, "TOO_LARGE", "Request too large")
        body.extend(chunk)
    # Starlette replays the cached body to FastAPI after bounded streaming.
    request._body = bytes(body)
    if (
        body
        and request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/json"
    ):
        return failure(request, 415, "UNSUPPORTED_MEDIA_TYPE", "Expected JSON")
    return await call_next(request)


async def observe(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    start = perf_counter()
    request.state.request_id = str(uuid4())
    try:
        response = await guard(request, call_next)
    except Exception:
        response = failure(request, 500, "INTERNAL_ERROR", "Request failed")
    elapsed = round((perf_counter() - start) * 1000, 2)
    response.headers.update(
        {
            "X-Request-Id": request.state.request_id,
            "Cache-Control": "no-store",
            "X-Node-Id": request.app.state.node,
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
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
