"""At most one network attempt per device and wicket. A crash may lose a push."""

import asyncio
import json
from typing import Any

import requests
from pywebpush import WebPushException, webpush
from sqlalchemy import text

from app.config.settings import Settings
from app.database.append import Factory
from app.modules.push import supported
from app.utils.log import event


class Direct(requests.Session):
    def send(
        self, request: requests.PreparedRequest, **kwargs: Any
    ) -> requests.Response:
        if not supported(request.url or ""):
            raise ValueError("Push destination rejected")
        kwargs["allow_redirects"] = False
        return super().send(request, **kwargs)


def deliver(cfg: Settings, endpoint: str, key: str, auth: str, seq: int) -> int:
    assert cfg.vapid_private_key
    try:
        with Direct() as session:
            session.trust_env = False
            webpush(
                subscription_info=dict(
                    endpoint=endpoint, keys=dict(p256dh=key, auth=auth)
                ),
                data=json.dumps(dict(type="wicket", seq=seq)),
                vapid_private_key=cfg.vapid_private_key.get_secret_value(),
                vapid_claims={"sub": cfg.vapid_contact},
                ttl=60,
                timeout=5,
                requests_session=session,
            )
        return 201
    except WebPushException as exc:
        return exc.status_code or 500


async def dispatch(pool: Factory, cfg: Settings) -> bool:
    async with pool.begin() as db:
        row = (
            await db.execute(
                text("""
            SELECT j.endpoint,s.p256dh,s.auth,j.seq,j.match_id FROM push_jobs j
            JOIN push_subscriptions s USING(endpoint)
            WHERE j.attempted_at IS NULL AND j.expires_at>now()
            ORDER BY j.expires_at LIMIT 1 FOR UPDATE OF j SKIP LOCKED
        """)
            )
        ).first()
        if not row:
            await db.execute(text("DELETE FROM push_jobs WHERE expires_at<now()"))
            return False
        await db.execute(
            text("""
            UPDATE push_jobs SET attempted_at=now()
            WHERE match_id=:m AND seq=:s AND endpoint=:e
        """),
            dict(m=row.match_id, s=row.seq, e=row.endpoint),
        )
    code = await asyncio.to_thread(
        deliver, cfg, row.endpoint, row.p256dh, row.auth, row.seq
    )
    if code in (404, 410):
        async with pool.begin() as db:
            await db.execute(
                text("""
                DELETE FROM push_subscriptions WHERE endpoint=:e AND auth=:a
            """),
                dict(e=row.endpoint, a=row.auth),
            )
    event("push_attempt", status=code)
    return True


async def run(pool: Factory, cfg: Settings) -> None:
    while True:
        try:
            if await dispatch(pool, cfg):
                continue
        except Exception:
            event("push_failed")
        await asyncio.sleep(1)
