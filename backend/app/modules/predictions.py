from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field, StrictInt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.cricket import Card, Record, opening
from app.domain.points import Bucket
from app.modules.auth import Viewer
from app.modules.matches import DB

router = APIRouter(prefix="/api/matches/{match}")


class Submission(Record):
    innings: StrictInt = Field(ge=1, le=2)
    over: StrictInt = Field(ge=1, le=5)
    bucket: Bucket
    game_id: UUID | None = None


@router.post("/predictions", status_code=201)
async def predict(
    match: str, data: Submission, request: Request, user: Viewer, db: DB
) -> Response:
    async with db.begin():
        game = await db.scalar(
            text("""
            SELECT current_game FROM matches WHERE id=:m FOR UPDATE
        """),
            dict(m=match),
        )
        if not game:
            raise HTTPException(404)
        args = dict(g=game, i=data.innings, n=data.over, u=user.id, b=data.bucket)
        row = (
            await db.execute(
                text("""
            SELECT i.snapshot,o.status FROM games g JOIN innings i
            ON i.game_id=g.id AND i.number=g.innings
            JOIN over_states o ON o.game_id=g.id AND o.innings=:i AND o.over_no=:n
            WHERE g.id=:g
        """),
                args,
            )
        ).one()
        target = (
            Card.model_validate(row.snapshot) if row.snapshot else opening()
        ).eligible()
        if (
            target
            and (data.innings, data.over) == (target.innings, target.over)
            and row.status == "open"
            and data.game_id in (None, game)
        ):
            stamp = await db.scalar(
                text("""
                INSERT INTO predictions
                    (game_id,innings,over_no,user_id,bucket,created_at)
                VALUES (:g,:i,:n,:u,:b,clock_timestamp())
                ON CONFLICT DO NOTHING RETURNING created_at
            """),
                args,
            )
            if stamp:
                return JSONResponse(
                    {
                        "prediction": {
                            **data.model_dump(mode="json", by_alias=True),
                            "gameId": str(game),
                        },
                        "serverTime": stamp.isoformat(),
                    },
                    201,
                )
        return JSONResponse(
            {
                "error": {
                    "code": "PICK_CONFLICT",
                    "message": "Already picked or window changed",
                    "requestId": request.state.request_id,
                },
                "gameId": str(game),
                "eligiblePrediction": target.model_dump() if target else None,
            },
            409,
        )


async def board(
    db: AsyncSession, match: str, game: UUID | None, user: UUID | None
) -> dict[str, object]:
    row = (
        await db.execute(
            text("""
        SELECT g.id,g.result,coalesce(v.version,0) AS version FROM matches m
        JOIN games g ON g.match_id=m.id
          AND g.id=coalesce(CAST(:g AS uuid),m.current_game)
        LEFT JOIN rank_versions v ON v.game_id=g.id WHERE m.id=:m
    """),
            dict(m=match, g=game),
        )
    ).first()
    if not row:
        raise HTTPException(404)
    args = dict(g=row.id, u=user)
    rows = (
        (
            await db.execute(
                text("""
        WITH totals AS (
            SELECT user_id,sum(points)::int AS points,
                count(*) FILTER(WHERE points=10)::int AS correct
            FROM predictions WHERE game_id=:g AND points IS NOT NULL GROUP BY user_id
        ), ranked AS (
            SELECT row_number() OVER(
                ORDER BY points DESC,correct DESC,user_id)::int AS rank,
                   user_id AS "userId",name,points,correct
            FROM totals JOIN users ON id=user_id
        ) SELECT * FROM ranked WHERE rank<=50 OR "userId"=:u ORDER BY rank
    """),
                args,
            )
        )
        .mappings()
        .all()
    )
    result: dict[str, object] = dict(
        gameId=row.id,
        version=row.version,
        result=row.result,
        leaderboard=[dict(r) for r in rows[:50]],
    )
    if user:
        result["viewer"] = next((dict(r) for r in rows if r["userId"] == user), None)
        result["picks"] = [
            dict(p)
            for p in (
                await db.execute(
                    text("""
            SELECT innings,over_no AS over,bucket,points,cancelled,
                   created_at AS "createdAt"
            FROM predictions WHERE game_id=:g AND user_id=:u ORDER BY innings,over_no
        """),
                    args,
                )
            ).mappings()
        ]
    return result


async def ranks(
    db: AsyncSession, match: str, game: UUID | None, user: UUID | None
) -> dict[str, object]:
    await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    result = await board(db, match, game, user)
    prev = await db.scalar(
        text("""
        SELECT id FROM games WHERE match_id=:m AND first_seq<
        (SELECT first_seq FROM games WHERE id=:g) ORDER BY first_seq DESC LIMIT 1
    """),
        dict(m=match, g=result["gameId"]),
    )
    result["previous"] = await board(db, match, prev, user) if prev else None
    return result


@router.get("/leaderboard")
async def leaderboard(
    match: str, db: DB, gameId: UUID | None = None
) -> dict[str, object]:
    return await ranks(db, match, gameId, None)


@router.get("/predictions")
async def personal(
    match: str, user: Viewer, db: DB, gameId: UUID | None = None
) -> dict[str, object]:
    return await ranks(db, match, gameId, user.id)
