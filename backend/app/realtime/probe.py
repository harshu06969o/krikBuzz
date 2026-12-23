from uuid import uuid4

from fastapi import APIRouter, WebSocket
from fastapi.responses import JSONResponse

from app.modules.status import Health

router = APIRouter()


@router.websocket("/ws/health")
async def probe(socket: WebSocket) -> None:
    request_id = str(uuid4())
    origin = socket.headers.get("origin")
    if socket.query_params or (
        origin is not None and origin != socket.app.state.origin
    ):
        await socket.send_denial_response(
            JSONResponse(
                {
                    "error": {
                        "code": "UPGRADE_REJECTED",
                        "message": "Upgrade rejected",
                        "requestId": request_id,
                    }
                },
                status_code=400,
                headers={"X-Request-Id": request_id},
            )
        )
        return
    await socket.accept(headers=[(b"x-request-id", request_id.encode())])
    await socket.send_json(Health().model_dump())
    await socket.close()
