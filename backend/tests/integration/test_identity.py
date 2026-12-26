import asyncio
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.admin import provision
from app.database.seed import seed
from app.database.session import Resources
from app.modules.auth import Signup, digest

AUTH = "/api/auth/"


async def test_identity(
    live: tuple[Resources, AsyncClient], capsys: pytest.CaptureFixture[str]
) -> None:
    resources, client = live
    credentials = dict(email=f"{uuid4().hex}@example.test", password=token_urlsafe())
    account = dict(**credentials, name="Sky")
    signup = AUTH + "signup"
    for changes in (
        dict(role="admin"),
        dict(name=" "),
        dict(email="x@"),
        dict(name=123),
        dict(password="short"),
        dict(password=123),
        dict(name="x\x00"),
    ):
        assert (
            await client.post(signup, json={**account, **changes})
        ).status_code == 422
    assert (
        await client.post(signup, json=account, headers={"Origin": "null"})
    ).status_code == 403
    assert (await client.post(signup, content="x" * 8193)).status_code == 413
    results = await asyncio.gather(
        client.post(signup, json=account),
        client.post(
            signup, json={**account, "email": " " + credentials["email"].upper()}
        ),
    )
    assert sorted(r.status_code for r in results) == [201, 409]
    data = next(r.json() for r in results if r.status_code == 201)
    assert (
        data["user"]["role"] == "fan" and data["user"]["email"] == credentials["email"]
    )
    token = data["token"]
    headers = {"Authorization": "Bearer " + token}
    async with resources.sessions() as db:
        with pytest.raises(ValueError):
            await provision(db, Signup.model_validate(account))
        row = (
            await db.execute(
                text("""
            SELECT password_hash,token_hash FROM users JOIN sessions
            ON sessions.user_id=users.id WHERE email=:email
        """),
                dict(email=credentials["email"]),
            )
        ).one()
        assert row.password_hash.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
        assert row.token_hash == digest(token) and len(token) == 43
    me = AUTH + "me"
    assert (await client.get(me, headers=headers)).json() == data["user"]
    for value in (
        "",
        "Basic " + token,
        "Bearer " + ("b" if token[0] == "a" else "a") + token[1:],
    ):
        assert (
            await client.get(me, headers={"Authorization": value})
        ).status_code == 401
    assert (await client.get(me + "?token=oops")).status_code == 400
    assert (await client.post(AUTH + "logout", headers=headers)).status_code == 204
    assert (await client.get(me, headers=headers)).status_code == 401
    for change in (
        dict(password=token_urlsafe()),
        dict(email=f"{uuid4()}@example.test"),
    ):
        bad = await client.post(AUTH + "login", json={**credentials, **change})
        assert (
            bad.status_code == 401 and bad.json()["error"]["message"] == "Unauthorized"
        )
    another = (await client.post(AUTH + "login", json=credentials)).json()["token"]
    async with resources.sessions.begin() as db:
        await db.execute(
            text("""
            UPDATE sessions SET created_at=now()-interval '2 days',
            expires_at=now()-interval '1 day' WHERE token_hash=:hash
        """),
            dict(hash=digest(another)),
        )
    assert (
        await client.get(me, headers={"Authorization": "Bearer " + another})
    ).status_code == 401
    output = capsys.readouterr().out
    assert all(s not in output for s in (token, another, *credentials.values()))


async def test_shared_limit(live: tuple[Resources, AsyncClient]) -> None:
    resources, client = live
    email = f"{uuid4()}@example.test"
    key = "auth:" + digest("account:" + email).hex()
    await resources.redis.set(key, 10, ex=60)
    for action in ("signup", "login"):
        data = dict(email=email, password=token_urlsafe())
        if action == "signup":
            data["name"] = "Sky"
        result = await client.post(
            AUTH + action, json=data, headers={"X-Forwarded-For": "other"}
        )
        assert result.status_code == 429 and result.headers["Retry-After"] == "60"


async def test_seed(live: tuple[Resources, AsyncClient]) -> None:
    resources, _ = live
    query = text("SELECT current_game,head,next_due_at FROM matches WHERE id='demo'")
    async with resources.sessions.begin() as db:
        await seed(db)
        before = (await db.execute(query)).one()
        await seed(db)
        assert before == (await db.execute(query)).one()
        assert (
            await db.scalar(text("SELECT count(*) FROM rosters WHERE match_id='demo'"))
            == 22
        )
