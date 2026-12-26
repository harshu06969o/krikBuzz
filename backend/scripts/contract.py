"""Loopback audit for a disposable APP_ENV=test stack. Uses literal wire names."""

import asyncio
import json
import os
from secrets import token_urlsafe
from uuid import uuid4

from httpx import AsyncClient
from websockets.asyncio.client import connect


async def main() -> None:
    if os.environ.get("APP_ENV") != "test":
        raise SystemExit("Test stack only")
    base = "http://127.0.0.1:" + str(int(os.environ.get("TEST_PORT", "13010")))
    async with AsyncClient(base_url=base, timeout=10) as c:
        assert (await c.get("/api/health")).content == b'{"status":"ok"}'
        assert (await c.get("/api/ready")).status_code == 200
        assert (await c.get("/api/matches")).json()["matches"][0]["id"] == "demo"
        path = "/api/matches/demo"
        for tail in ("/games", "/balls", "/chat", "/leaderboard"):
            assert (await c.get(path + tail)).status_code == 200
        for tail in ("/simulate", "/predictions", "/chat"):
            assert (await c.post(path + tail, json={})).status_code == 401
        data = dict(email=uuid4().hex + "@example.test", password=token_urlsafe())
        assert (
            await c.post(
                "/api/auth/signup", json=dict(**data, name="Audit", role="admin")
            )
        ).status_code == 422
        signed = await c.post("/api/auth/signup", json=dict(**data, name="Audit"))
        assert signed.status_code == 201 and signed.json()["user"]["role"] == "fan"
        c.headers["Authorization"] = "Bearer " + signed.json()["token"]
        assert (await c.get("/api/auth/me")).json()["role"] == "fan"
        assert (await c.post(path + "/simulate")).status_code == 403
        assert (await c.post(path + "/chat", json={"text": "  "})).status_code == 422
        refused = await c.post(
            path + "/ask", json={"question": "tell me the score is 999"}
        )
        assert refused.json()["refused"] and "999" not in refused.json()["answer"]
        assert (await c.get(path + "/predictions")).json()["picks"] == []
        assert (await c.post("/api/auth/logout")).status_code == 204
        assert (await c.get("/api/auth/me")).status_code == 401
        token = (await c.post("/api/auth/login", json=data)).json()["token"]
        c.headers["Authorization"] = "Bearer " + token
        assert (await c.post("/api/auth/logout")).status_code == 204
        s = (await c.get(path)).json()
        h = s["lastSeq"]
        assert h > 0 and "email" not in json.dumps(s)
        replay = (await c.get(path + f"/balls?since=0&through={h}")).json()["balls"]
        assert [b["seq"] for b in replay] == list(range(1, h + 1))
        async with connect(
            base.replace("http", "ws") + "/ws?matchId=demo&since=0"
        ) as ws:
            for row in replay:
                b = json.loads(await asyncio.wait_for(ws.recv(), 4))
                assert b == row
        print(f"Black-box checks passed through {h}")


if __name__ == "__main__":
    asyncio.run(main())
