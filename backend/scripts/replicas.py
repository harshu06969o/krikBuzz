"""Read-only delivery fault probe, except disposable sign-up and limiter checks."""

import asyncio
import json
import os
from secrets import token_urlsafe
from time import monotonic
from uuid import uuid4

from httpx import AsyncClient
from redis.asyncio import Redis
from websockets.asyncio.client import ClientConnection, connect


async def next_ball(ws: ClientConnection) -> str | bytes:
    while True:
        x = await ws.recv()
        if json.loads(x)["type"] == "ball":
            return x


async def main() -> None:
    if os.environ.get("APP_ENV") != "test":
        raise SystemExit("Test only")
    base = "http://127.0.0.1:"
    a, b = base + "13011", base + "13012"
    async with AsyncClient(timeout=6) as client:
        path = "/api/matches/demo"
        head = (await client.get(a + path)).json()["lastSeq"]
        identity = (
            await client.post(
                a + "/api/auth/signup",
                json=dict(
                    name="Replica",
                    email=uuid4().hex + "@example.test",
                    password=token_urlsafe(),
                ),
            )
        ).json()
        headers = {"Authorization": "Bearer " + identity["token"]}
        codes = []
        for origin in [a, b] * 3:
            response = await client.post(
                origin + path + "/chat", headers=headers, json={"text": "kill yourself"}
            )
            codes.append(response.status_code)
        assert codes == [422] * 5 + [429]
        await client.post(b + "/api/auth/logout", headers=headers)
        print("Shared limiter", codes, flush=True)
        url = f"/ws?matchId=demo&since={head}"
        async with (
            connect(a.replace("http", "ws") + url) as left,
            connect(b.replace("http", "ws") + url) as right,
        ):
            async with Redis.from_url(os.environ["REDIS_URL"]) as redis:
                for _ in range(3):
                    await redis.publish("krik:test:wake:demo", "same")
            observed = []
            for n in range(1, 11):
                async with asyncio.timeout(15):
                    x, y = await asyncio.gather(next_ball(left), next_ball(right))
                    assert json.loads(x) == json.loads(y)
                    assert json.loads(x)["seq"] == head + n
                    observed.append(monotonic())
            gaps = [b - a for a, b in zip(observed, observed[1:], strict=False)]
            print(
                "Two sockets, ten equal contiguous deliveries. Max reader gap",
                max(gaps),
            )


if __name__ == "__main__":
    asyncio.run(main())
