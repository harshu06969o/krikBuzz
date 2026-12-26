"""Private identity endpoints and request-scoped Bearer authentication."""

import asyncio
import hashlib
import re
import secrets
import unicodedata
from typing import Annotated, Literal
from uuid import UUID

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import Resources, session_for

router = APIRouter(prefix="/api/auth")
DB = Annotated[AsyncSession, Depends(session_for)]
hasher = PasswordHasher(memory_cost=65536, time_cost=3, parallelism=1, type=Type.ID)
LIMIT = """
local n = redis.call('INCR',KEYS[1])
if n == 1 then redis.call('EXPIRE',KEYS[1],60) end
return n
"""


class Credentials(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)
    email: str = Field(max_length=254)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        email = value.strip().lower()
        local, _, domain = email.partition("@")
        if (
            not re.fullmatch(r"[a-z0-9._%+\-]{1,64}", local)
            or local.startswith(".")
            or local.endswith(".")
            or ".." in local
            or "." not in domain
            or any(
                not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in domain.split(".")
            )
        ):
            raise ValueError("Invalid email")
        return email

    @field_validator("password")
    @classmethod
    def bounded(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value()
        if not 12 <= len(raw) <= 128 or not raw.strip() or "\0" in raw:
            raise ValueError("Invalid password")
        raw.encode()
        return value


class Signup(Credentials):
    name: str = Field(max_length=60)

    @field_validator("name")
    @classmethod
    def display(cls, value: str) -> str:
        if not value.strip() or any(
            unicodedata.category(c).startswith("C") for c in value
        ):
            raise ValueError("Invalid name")
        return value.strip()


class User(BaseModel):
    id: UUID
    name: str
    email: str
    role: Literal["fan", "admin"]


class Identity(BaseModel):
    token: str
    user: User


def digest(value: str) -> bytes:
    return hashlib.sha256(value.encode()).digest()


async def throttle(request: Request, email: str) -> None:
    resources: Resources = request.app.state.resources
    ip = request.client.host if request.client else "unknown"
    if request.app.state.trust_gateway:
        ip = request.headers.get("x-real-ip") or ip
    try:
        async with asyncio.timeout(resources.timeout):
            for key, limit in ((f"ip:{ip}", 40), (f"account:{email}", 10)):
                count = await resources.redis.eval(
                    LIMIT, 1, "auth:" + digest(key).hex()
                )
                if int(count) > limit:
                    raise HTTPException(429, headers={"Retry-After": "60"})
    except (RedisError, TimeoutError):
        raise HTTPException(503) from None


async def issue(db: AsyncSession, user: User) -> Identity:
    token = secrets.token_urlsafe(32)
    await db.execute(
        text("""
        INSERT INTO sessions(token_hash,user_id,expires_at)
        VALUES (:token,:uid,now()+interval '12 hours')
    """),
        dict(token=digest(token), uid=user.id),
    )
    return Identity(token=token, user=user)


async def register(
    db: AsyncSession, data: Signup, encoded: str, *, admin: bool = False
) -> User | None:
    row = (
        (
            await db.execute(
                text("""
        INSERT INTO users(email,name,password_hash,role)
        VALUES (:email,:name,:encoded,:role) ON CONFLICT(email) DO NOTHING
        RETURNING id,name,email,role
    """),
                dict(
                    email=data.email,
                    name=data.name,
                    encoded=encoded,
                    role="admin" if admin else "fan",
                ),
            )
        )
        .mappings()
        .first()
    )
    return User.model_validate(row) if row else None


@router.post("/signup", status_code=201)
async def signup(data: Signup, request: Request, db: DB) -> Identity:
    await throttle(request, data.email)
    async with request.app.state.hash_slots:
        encoded = await asyncio.to_thread(hasher.hash, data.password.get_secret_value())
    async with db.begin():
        user = await register(db, data, encoded)
        if not user:
            raise HTTPException(409)
        return await issue(db, user)


@router.post("/login")
async def login(data: Credentials, request: Request, db: DB) -> Identity:
    await throttle(request, data.email)
    async with db.begin():
        row = (
            (
                await db.execute(
                    text("""
            SELECT id,name,email,role,password_hash FROM users WHERE email=:email
        """),
                    dict(email=data.email),
                )
            )
            .mappings()
            .first()
        )
    encoded = row["password_hash"] if row else request.app.state.dummy_hash
    async with request.app.state.hash_slots:
        try:
            await asyncio.to_thread(
                hasher.verify, encoded, data.password.get_secret_value()
            )
        except VerifyMismatchError:
            raise HTTPException(401) from None
    if not row:
        raise HTTPException(401)
    async with db.begin():
        return await issue(db, User.model_validate(row))


async def authenticate(
    request: Request,
    db: DB,
    auth: Annotated[
        HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
    ],
) -> User:
    if (
        not auth
        or len(request.headers.getlist("authorization")) != 1
        or not re.fullmatch(r"[A-Za-z0-9_-]{43}", auth.credentials)
    ):
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    request.state.session_hash = digest(auth.credentials)
    async with db.begin():
        row = (
            (
                await db.execute(
                    text("""
            SELECT u.id,u.name,u.email,u.role FROM users u
            JOIN sessions s ON s.user_id=u.id
            WHERE s.token_hash=:token AND s.revoked_at IS NULL
            AND s.expires_at>clock_timestamp()
        """),
                    dict(token=request.state.session_hash),
                )
            )
            .mappings()
            .first()
        )
    if not row:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    return User.model_validate(row)


Viewer = Annotated[User, Depends(authenticate)]


async def admin_only(user: Viewer) -> None:
    if user.role != "admin":
        raise HTTPException(403)


@router.get("/me")
async def me(user: Viewer) -> User:
    return user


@router.post("/logout", status_code=204)
async def logout(request: Request, user: Viewer, db: DB) -> Response:
    async with db.begin():
        await db.execute(
            text("""
            UPDATE sessions SET revoked_at=now() WHERE token_hash=:token
        """),
            dict(token=request.state.session_hash),
        )
    return Response(status_code=204)
