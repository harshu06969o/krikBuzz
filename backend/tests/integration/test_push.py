from unittest.mock import patch
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.config.settings import load_settings
from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.modules.push import supported
from app.workers.push import dispatch


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/private",
        "https://127.0.0.1/secret",
        "https://fcm.googleapis.com.evil.test/fcm/send/abcdefghijklmnop",
        "https://fcm.googleapis.com/fcm/send/abcd?redirect=example",
        "https://evil.test@web.push.apple.com/abcdefghijklmnop",
    ],
)
def test_destinations(url: str) -> None:
    assert not supported(url)


async def test_expiry(live: tuple[Resources, AsyncClient]) -> None:
    r, c = live
    m = uuid4().hex
    endpoint = "https://web.push.apple.com/" + m
    assert supported(endpoint)
    who = (
        await c.post(
            "/api/auth/signup",
            json=dict(email=m + "@example.test", name="Fan", password=uuid4().hex),
        )
    ).json()["user"]["id"]
    async with r.sessions.begin() as db:
        await seed(db, m)
    await append(r.sessions, m, scheduled=False, fixture=Outcome.BOWLED)
    async with r.sessions.begin() as db:
        await db.execute(
            text("""
            INSERT INTO push_subscriptions(endpoint,user_id,match_id,p256dh,auth)
            VALUES (:e,:u,:m,'test','test')
        """),
            dict(e=endpoint, u=who, m=m),
        )
    await append(r.sessions, m, scheduled=False, fixture=Outcome.BOWLED)
    with patch("app.workers.push.deliver", return_value=410) as send:
        assert await dispatch(r.sessions, load_settings())
        assert not await dispatch(r.sessions, load_settings())
        send.assert_called_once()
        assert send.call_args.args[-1] == 2
    async with r.sessions() as db:
        assert not await db.scalar(
            text("SELECT 1 FROM push_subscriptions WHERE endpoint=:e"), dict(e=endpoint)
        )
