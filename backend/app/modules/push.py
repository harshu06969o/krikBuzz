import re

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field, field_validator
from sqlalchemy import text

from app.domain.cricket import Record
from app.modules.auth import Viewer
from app.modules.matches import DB

router = APIRouter(prefix="/api/matches/demo/push")


def supported(endpoint: str) -> bool:
    return bool(
        re.fullmatch(
            r"https://(?:fcm\.googleapis\.com/(?:fcm/send|wp/[a-zA-Z0-9_-]+)/"
            r"|updates\.push\.services\.mozilla\.com/wpush/v[12]/"
            r"|web\.push\.apple\.com/)[a-zA-Z0-9_:=.-]{16,1800}",
            endpoint,
        )
    )


class Device(Record):
    endpoint: str = Field(max_length=2048)

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        if not supported(value):
            raise ValueError("Unsupported push service")
        return value


class Registration(Device):
    p256dh: str = Field(pattern=r"^B[A-Za-z0-9_-]{86}$")
    auth: str = Field(pattern=r"^[A-Za-z0-9_-]{22}$")


@router.get("")
async def config(request: Request) -> dict[str, str | None]:
    return {"publicKey": request.app.state.push_key}


@router.post("")
async def register(
    request: Request, data: Registration, user: Viewer, db: DB
) -> dict[str, bool]:
    if not request.app.state.push_key:
        raise HTTPException(503)
    async with db.begin():
        if not await db.scalar(
            text("""
          INSERT INTO push_subscriptions(endpoint,user_id,match_id,p256dh,auth)
          VALUES (:endpoint,:uid,'demo',:p256dh,:auth)
          ON CONFLICT(endpoint) DO UPDATE SET auth=excluded.auth,p256dh=excluded.p256dh
          WHERE push_subscriptions.user_id=excluded.user_id RETURNING true
        """),
            dict(**data.model_dump(), uid=user.id),
        ):
            raise HTTPException(409)
    return {"subscribed": True}


@router.post("/unsubscribe")
async def unsubscribe(data: Device, user: Viewer, db: DB) -> dict[str, bool]:
    async with db.begin():
        await db.execute(
            text("""
            DELETE FROM push_subscriptions WHERE endpoint=:endpoint AND user_id=:uid
        """),
            dict(endpoint=data.endpoint, uid=user.id),
        )
    return {"subscribed": False}
