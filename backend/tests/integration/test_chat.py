import asyncio
import json
import socket
from secrets import token_urlsafe
from uuid import uuid4

import pytest
import uvicorn
from httpx import AsyncClient
from pydantic import BaseModel
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from app.config.settings import load_settings
from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.main import create_app
from app.modules.ai.moderation import Moderator, normalize
from app.workers.settlement import settle


class TestProvider:
    result = '{"verdict":"allow"}'
    calls = 0

    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        self.calls += 1
        if self.result == "offline":
            raise TimeoutError
        return schema.model_validate_json(self.result)


async def test_moderation() -> None:
    provider = TestProvider()
    moderator = Moderator(provider)
    for bad in ("  ", "\u200b", "a" * 281):
        with pytest.raises(ValueError):
            normalize(bad)
    assert normalize("  विराट   वाह! ") == "विराट वाह!"
    assert await moderator.check("fuck you") is False and not provider.calls
    for raw in (
        "{}",
        '{"verdict":"yes"}',
        '{"verdict":"allow","extra":1}',
        '{"verdict":"uncertain"}',
        "offline",
    ):
        provider.result = raw
        assert await moderator.check("Great shot") is None


async def test_wire_and_burst() -> None:
    settings = load_settings()
    assert settings.app_env == "test"
    app = create_app(settings)
    model = TestProvider()
    app.state.moderator = Moderator(model)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            access_log=False,
            proxy_headers=False,
            log_level="error",
            ws_max_size=1024,
        )
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(15), AsyncClient(base_url="http://" + host) as c:
                for _ in range(200):
                    if server.started:
                        break
                    await asyncio.sleep(0.02)
                assert server.started
                resources: Resources = app.state.resources
                match = uuid4().hex
                async with resources.sessions.begin() as db:
                    await seed(db, match)

                async def tick() -> None:
                    await append(
                        resources.sessions, match, scheduled=False, fixture=Outcome.ONE
                    )

                await tick()
                path = f"/api/matches/{match}/chat"
                url = f"ws://{host}/ws?matchId={match}"
                for suffix, status in (
                    ("&since=5", 409),
                    ("&since=-1", 400),
                    ("&token=x", 400),
                ):
                    with pytest.raises(InvalidStatus) as exc:
                        async with connect(url + suffix):
                            pytest.fail("accepted invalid socket")
                    assert exc.value.response.status_code == status
                identity = (
                    await c.post(
                        "/api/auth/signup",
                        json=dict(
                            name="Sky",
                            email=f"{uuid4()}@example.test",
                            password=token_urlsafe(),
                        ),
                    )
                ).json()
                c.headers["Authorization"] = "Bearer " + identity["token"]
                async with connect(url + "&since=0") as a, connect(url) as b:
                    await tick()
                    assert json.loads(await a.recv())["seq"] == 1
                    assert json.loads(await a.recv()) == json.loads(await b.recv())
                    model.result = '{"verdict":"block"}'
                    assert (
                        await c.post(path, json={"text": "insult"})
                    ).status_code == 422
                    model.result = "offline"
                    assert (
                        await c.post(path, json={"text": "hello"})
                    ).status_code == 503
                    model.result = '{"verdict":"allow"}'
                    data = dict(text="<b>hello</b>", clientMessageId=str(uuid4()))
                    first = await c.post(path, json=data)
                    assert first.status_code == 201
                    assert (await c.post(path, json=data)).json() == first.json()
                    assert (
                        json.loads(await a.recv())
                        == json.loads(await b.recv())
                        == first.json()
                    )
                    burst = await asyncio.gather(
                        *(c.post(path, json={"text": "nice"}) for _ in range(8))
                    )
                    assert sorted(x.status_code for x in burst) == [201] * 2 + [429] * 6
                    assert model.calls == 5
                    for _ in range(2):
                        assert json.loads(await a.recv()) == json.loads(await b.recv())
                    history = (await c.get(path)).json()["messages"]
                    assert [x["text"] for x in history] == [
                        "<b>hello</b>",
                        "nice",
                        "nice",
                    ]
                    await tick()
                    for peer in (a, b):
                        assert json.loads(await peer.recv())["seq"] == 3
                    for _ in range(3):
                        await tick()
                    while await settle(resources.sessions):
                        pass
                    for peer in (a, b):
                        for n in range(4, 7):
                            assert json.loads(await peer.recv())["seq"] == n
                        rank = json.loads(await peer.recv())
                        assert rank["type"] == "leaderboard" and rank["version"] == 1
                        assert "picks" not in rank
                    key = f"chat:{match}:" + identity["user"]["id"]
                    await resources.redis.pexpire(key, 1)
                    await asyncio.sleep(0.01)
                    assert (
                        await c.post(path, json={"text": "again"})
                    ).status_code == 201
        finally:
            server.should_exit = True
            await task
