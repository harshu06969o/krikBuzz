import asyncio
from datetime import datetime, timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError

from app.admin import provision
from app.config.settings import load_settings
from app.database.append import PERIOD, append
from app.database.seed import seed
from app.database.session import Resources, connect
from app.domain.cricket import Outcome
from app.modules.auth import Signup


async def fresh(resources: Resources) -> str:
    match = uuid4().hex
    async with resources.sessions.begin() as db:
        await seed(db, match)
    return match


async def test_routes(live: tuple[Resources, AsyncClient]) -> None:
    resources, client = live
    match = await fresh(resources)
    base = "/api/matches/" + match
    path = base + "/simulate"
    response = await client.get("/api/matches")
    assert any(m["id"] == match for m in response.json()["matches"])
    assert (await client.get("/api/matches/missing")).status_code == 404
    initial = (await client.get(base)).json()
    assert initial["lastSeq"] == 0 and len(initial["roster"]) == 22
    assert initial["score"]["runRate"] is None
    assert (await client.post(path)).status_code == 401
    creds = dict(email=f"{uuid4()}@example.test", password=token_urlsafe())
    fan = (await client.post("/api/auth/signup", json=dict(name="Sky", **creds))).json()
    headers = {"Authorization": "Bearer " + fan["token"]}
    assert (await client.post(path, headers=headers)).status_code == 403
    creds["email"] = f"{uuid4()}@example.test"
    data = Signup.model_validate(dict(name="Operator", **creds))
    async with resources.sessions() as db:
        await provision(db, data)
        await provision(db, data)
    admin = (await client.post("/api/auth/login", json=creds)).json()
    headers = {"Authorization": "Bearer " + admin["token"]}
    assert (
        await client.post(path, headers=headers, json={"runs": 6})
    ).status_code == 422
    assert (
        await client.post(
            path,
            headers=headers,
            content=b"null",
        )
    ).status_code == 415
    one = await client.post(path, headers=headers)
    two = await client.post(path, headers=headers, json={})
    assert [one.json()["seq"], two.json()["seq"]] == [1, 2]
    result = await client.get(base)
    assert "email" not in result.text and "password" not in result.text
    assert result.json()["recentBalls"] == [one.json(), two.json()]
    assert result.json()["score"] == two.json()["scoreAfter"]
    assert (await client.get(base + "/balls?since=1")).json() == {"balls": [two.json()]}
    assert (await client.get(base + "/balls?since=2")).json() == {"balls": []}
    for value in ("-1", "1.0", "3", "0&since=2", "9007199254740992"):
        assert (await client.get(base + "/balls?since=" + value)).status_code == 422


async def test_race_restart(live: tuple[Resources, AsyncClient]) -> None:
    resources, _ = live
    sessions = resources.sessions
    match = await fresh(resources)
    async with sessions() as db:
        due: datetime = (
            await db.execute(
                text("SELECT next_due_at FROM matches WHERE id=:m"), dict(m=match)
            )
        ).scalar_one()

    def clock() -> datetime:
        return due

    ticks = await asyncio.gather(
        *(append(sessions, match, scheduled=True, clock=clock) for _ in range(4))
    )
    assert ticks.count(1) == 1 and ticks.count(None) == 3
    due += timedelta(seconds=1)
    admins = await asyncio.gather(
        *(append(sessions, match, scheduled=False, clock=clock) for _ in range(4))
    )
    assert set(admins) == {2, 3, 4, 5}
    async with connect(load_settings()) as restarted:
        assert (
            await append(restarted.sessions, match, scheduled=True, clock=clock) is None
        )
        due += PERIOD - timedelta(seconds=1)
        assert await append(restarted.sessions, match, scheduled=True, clock=clock) == 6
        async with restarted.sessions.begin() as db:
            await seed(db, match)
            assert (
                await db.scalar(
                    text("SELECT head FROM matches WHERE id=:m"), dict(m=match)
                )
                == 6
            )


async def test_rollback(live: tuple[Resources, AsyncClient]) -> None:
    resources, _ = live
    match = await fresh(resources)
    engine = resources.sessions.kw["bind"].sync_engine

    # Force a real database failure on the last statement after writing the job.
    def fault(
        conn: object, cur: object, sql: str, args: object, ctx: object, many: bool
    ) -> tuple[str, object]:
        return ("SELECT 1/0", ()) if "INSERT INTO outbox" in sql else (sql, args)

    event.listen(engine, "before_cursor_execute", fault, retval=True)
    try:
        with pytest.raises(DBAPIError):
            await append(resources.sessions, match, scheduled=True)
    finally:
        event.remove(engine, "before_cursor_execute", fault)
    async with resources.sessions() as db:
        args = dict(m=match)
        assert (
            await db.execute(
                text("""
            SELECT head,last_tick_at,i.snapshot,o.status
            FROM matches m JOIN innings i ON i.game_id=m.current_game
            JOIN over_states o ON o.game_id=m.current_game AND o.innings=i.number
            WHERE m.id=:m AND i.number=1 AND o.over_no=1
        """),
                args,
            )
        ).one() == (0, None, None, "open")
        assert not await db.scalar(
            text("SELECT count(*) FROM deliveries WHERE match_id=:m"), args
        )
        assert not await db.scalar(
            text("SELECT count(*) FROM commentary_jobs WHERE match_id=:m"), args
        )
    assert await append(resources.sessions, match, scheduled=True) == 1
    with pytest.raises(DBAPIError):
        async with resources.sessions.begin() as db:
            await db.execute(text("DELETE FROM deliveries WHERE match_id=:m"), args)


async def test_early_end(live: tuple[Resources, AsyncClient]) -> None:
    resources, client = live
    match = await fresh(resources)
    for outcome in [Outcome.BOWLED] * 10 + [Outcome.WIDE]:
        await append(resources.sessions, match, scheduled=False, fixture=outcome)
    data = (await client.get("/api/matches/" + match)).json()
    assert data["lastSeq"] == 11 and data["innings"] == 1
    final = data["gameHistory"][0]
    assert final["result"] == "chased"
    assert final["scorecards"][1]["wides"] == 1
    async with resources.sessions() as db:
        states = (
            await db.scalars(
                text("""
            SELECT status FROM over_states WHERE game_id=:g
            ORDER BY innings,over_no
        """),
                dict(g=final["gameId"]),
            )
        ).all()
        assert states == [
            "complete",
            "void",
            *(["cancelled"] * 3),
            "void",
            *(["cancelled"] * 4),
        ]


async def test_independent_replay(live: tuple[Resources, AsyncClient]) -> None:
    resources, client = live
    match = await fresh(resources)
    base = "/api/matches/" + match
    pattern = ["0", "4", "1", "6", "2", "wide", "noBall", "1"] * 5
    for value in pattern * 8:
        await append(resources.sessions, match, scheduled=False, fixture=Outcome(value))
    balls = (await client.get(base + "/balls")).json()["balls"]
    assert len(balls) == 320
    history = (await client.get(base + "/games")).json()["games"]
    assert len(history) == 4
    for game in history:
        assert game["result"] == "tie"
        for card in game["scorecards"]:
            runs = legal = wides = nb = 0
            for b in balls:
                if b["gameId"] != game["gameId"] or b["innings"] != card["innings"]:
                    continue
                runs += b["batRuns"] + b["extras"]
                legal += int(b["extraType"] is None)
                wides += int(b["extraType"] == "wide")
                nb += int(b["extraType"] == "noBall")
                score = b["scoreAfter"]
                assert (score["runs"], score["legalBalls"], score["wickets"]) == (
                    runs,
                    legal,
                    0,
                )
                assert score["runRate"] == round(runs * 6 / legal, 2)
            assert (runs, legal, wides, nb) == (
                card["runs"],
                30,
                card["wides"],
                card["noBalls"],
            )
    assert [b["seq"] for b in balls] == list(range(1, 321))
    assert (await client.get(base)).json()["lastSeq"] == 320
