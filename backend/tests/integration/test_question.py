from unittest.mock import patch
from uuid import uuid4

from httpx import AsyncClient
from pydantic import BaseModel

from app.database.append import append
from app.database.seed import seed
from app.database.session import Resources
from app.domain.cricket import Outcome
from app.modules.ai.provider import Gemini


async def test_rollover_while_parsing(live: tuple[Resources, AsyncClient]) -> None:
    r, c = live
    m = uuid4().hex
    async with r.sessions.begin() as db:
        await seed(db, m)
    for _ in range(10):
        await append(r.sessions, m, scheduled=False, fixture=Outcome.BOWLED)

    async def delayed[T: BaseModel](self: Gemini, prompt: str, schema: type[T]) -> T:
        await append(r.sessions, m, scheduled=False, fixture=Outcome.WIDE)
        return schema.model_validate(dict(kind="score", scope="current"))

    with patch.object(Gemini, "generate", delayed):
        response = (
            await c.post(f"/api/matches/{m}/ask", json={"question": "score"})
        ).json()
    assert response["asOfSeq"] == 10 and response["answer"] == "0/0 in 0.0 overs."
    assert response["gameId"] != (await c.get(f"/api/matches/{m}")).json()["gameId"]
