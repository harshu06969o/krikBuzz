"""Consistent public scorecards and keyset replay bounded by a captured head."""

from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import Field
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.append import MAX_SEQ, Factory, UnknownMatch, append, cursor
from app.database.session import Resources, session_for
from app.domain.cricket import Card, Outcome, Pick, Record, Result, Score, opening
from app.modules.ai.editorial import Summary, provisional
from app.modules.auth import admin_only

router = APIRouter(prefix="/api/matches")
DB = Annotated[AsyncSession, Depends(session_for)]
Seq = Annotated[int, Field(strict=True, ge=0, le=MAX_SEQ)]


class Match(Record):
    id: str
    game_id: UUID
    last_seq: Seq
    teams: list[str]


class Matches(Record):
    matches: list[Match]


class Ball(Record):
    type: Literal["ball"] = "ball"
    seq: Seq
    match_id: str
    game_id: UUID
    innings: int
    over: int
    legal_ball_number: int | None
    legal: bool
    striker: str
    non_striker: str
    bowler: str
    bat_runs: int
    extras: int
    extra_type: Literal["wide", "noBall"] | None
    runs: int
    wicket: bool
    score_after: Score
    created_at: datetime
    commentary_status: str
    commentary: str


class Balls(Record):
    balls: list[Ball]


class Player(Record):
    player_id: str
    name: str
    team: str
    side: int
    position: int


class Game(Record):
    game_id: UUID
    first_seq: Seq
    result: Result
    finished_at: datetime
    scorecards: list[Card]
    summaries: dict[int, str]
    reports: dict[int, Summary]


class History(Record):
    games: list[Game]


class Snapshot(Record):
    id: str
    game_id: UUID
    last_seq: Seq
    innings: int
    score: Score
    scorecard: Card
    completed_innings: list[Card]
    recent_balls: list[Ball]
    target: int | None
    eligible_prediction: Pick | None
    server_time: datetime
    roster: list[Player]
    game_history: list[Game]
    reports: dict[int, Summary]


def ball(row: RowMapping) -> Ball:
    outcome = Outcome(row["outcome"])
    return Ball(
        seq=cursor(row["seq"]),
        match_id=row["match_id"],
        game_id=row["game_id"],
        innings=row["innings"],
        over=row["over_no"],
        legal_ball_number=row["legal_ball_number"],
        legal=outcome.legal,
        striker=row["striker"],
        non_striker=row["non_striker"],
        bowler=row["bowler"],
        bat_runs=outcome.bat,
        extras=int(not outcome.legal),
        extra_type="wide"
        if outcome == Outcome.WIDE
        else "noBall"
        if not outcome.legal
        else None,
        runs=outcome.runs,
        wicket=outcome == Outcome.BOWLED,
        score_after=Score.model_validate(row["score_after"]),
        created_at=row["created_at"],
        commentary_status="ready" if row["line"] else "pending",
        commentary=row["line"] or provisional(outcome),
    )


async def batch(db: AsyncSession, match: str, since: int, head: int) -> list[Ball]:
    rows = await db.execute(
        text("""
        SELECT d.*,j.line FROM deliveries d JOIN commentary_jobs j USING(match_id,seq)
        WHERE j.kind='commentary' AND d.match_id=:match 
          AND d.seq>:since AND d.seq<=:head
        ORDER BY d.seq LIMIT 256
    """),
        dict(match=match, since=since, head=head),
    )
    return [ball(row) for row in rows.mappings()]


async def stream(
    sessions: Factory, match: str, since: int, head: int
) -> AsyncIterator[bytes]:
    yield b'{"balls":['
    separator = b""
    while since < head:
        async with sessions() as db:
            page = await batch(db, match, since, head)
        if not page or page[0].seq != since + 1 or page[-1].seq != since + len(page):
            raise RuntimeError("Delivery gap")
        yield separator + b",".join(
            b.model_dump_json(by_alias=True).encode() for b in page
        )
        separator = b","
        since = page[-1].seq
    yield b"]}"


async def head_for(db: AsyncSession, match: str) -> int:
    head = await db.scalar(
        text("SELECT head FROM matches WHERE id=:match"), dict(match=match)
    )
    if head is None:
        raise HTTPException(404)
    return cursor(head)


@router.get("")
async def matches(db: DB) -> Matches:
    rows = await db.execute(
        text("""
        SELECT m.id,m.current_game,m.head,array_agg(r.team ORDER BY side) AS teams
        FROM matches m JOIN rosters r ON r.match_id=m.id AND position=1
        GROUP BY m.id ORDER BY m.id
    """)
    )
    return Matches(
        matches=[
            Match(
                id=r.id, game_id=r.current_game, last_seq=cursor(r.head), teams=r.teams
            )
            for r in rows
        ]
    )


async def history(db: AsyncSession, match: str, before: int, limit: int) -> list[Game]:
    rows = await db.execute(
        text("""
        SELECT g.id,g.first_seq,g.result,g.finished_at,a.snapshot AS first,
               b.snapshot AS second, s1.body AS summary1,s2.body AS summary2,
               s1.highlights AS h1,s2.highlights AS h2
        FROM games g JOIN innings a ON a.game_id=g.id AND a.number=1
        JOIN innings b ON b.game_id=g.id AND b.number=2
        LEFT JOIN summaries s1 ON s1.game_id=g.id AND s1.innings=1
        LEFT JOIN summaries s2 ON s2.game_id=g.id AND s2.innings=2
        WHERE g.match_id=:match AND g.first_seq<:before AND g.finished_at IS NOT NULL
        ORDER BY g.first_seq DESC LIMIT :limit
    """),
        dict(match=match, before=before, limit=limit),
    )
    return [
        Game(
            game_id=r.id,
            first_seq=cursor(r.first_seq),
            result=r.result,
            finished_at=r.finished_at,
            scorecards=[Card.model_validate(r.first), Card.model_validate(r.second)],
            reports={
                n: Summary.model_validate(dict(body=s, highlights=h))
                for n, (s, h) in enumerate(((r.summary1, r.h1), (r.summary2, r.h2)), 1)
                if s
            },
            summaries={
                n: s for n, s in enumerate((r.summary1, r.summary2), 1) if s is not None
            },
        )
        for r in rows
    ]


@router.get("/{match}/games")
async def games(
    match: str, db: DB, before: Annotated[int, Query(ge=1, le=MAX_SEQ)] = MAX_SEQ
) -> History:
    await head_for(db, match)
    return History(games=await history(db, match, before, 10))


@router.get("/{match}")
async def snapshot(match: str, db: DB) -> Snapshot:
    await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
    row = (
        await db.execute(
            text("""
        SELECT m.head,g.id,g.innings,i.snapshot,a.snapshot AS first,now() AS stamp
        FROM matches m JOIN games g ON m.current_game=g.id
        JOIN innings i ON i.game_id=g.id AND i.number=g.innings
        JOIN innings a ON a.game_id=g.id AND a.number=1 WHERE m.id=:match
    """),
            dict(match=match),
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404)
    head = cursor(row.head)
    card = Card.model_validate(row.snapshot) if row.snapshot else opening()
    players = await db.execute(
        text("""
        SELECT player_id,name,team,side,position FROM rosters
        WHERE match_id=:match ORDER BY side,position
    """),
        dict(match=match),
    )
    return Snapshot(
        id=match,
        game_id=row.id,
        last_seq=head,
        innings=card.innings,
        score=card.score(),
        scorecard=card,
        target=card.target,
        server_time=row.stamp,
        eligible_prediction=card.eligible(),
        completed_innings=[Card.model_validate(row.first)] if row.innings == 2 else [],
        recent_balls=await batch(db, match, max(0, head - 24), head),
        roster=[Player.model_validate(p) for p in players.mappings()],
        reports={
            r.innings: Summary.model_validate(
                dict(body=r.body, highlights=r.highlights)
            )
            for r in await db.execute(
                text("SELECT * FROM summaries WHERE game_id=:g"), dict(g=row.id)
            )
        },
        game_history=await history(db, match, MAX_SEQ, 1),
    )


@router.get("/{match}/balls", response_model=Balls)
async def balls(
    match: str,
    request: Request,
    through: Annotated[int | None, Query(ge=0, le=MAX_SEQ)] = None,
    since: Annotated[str, Query(pattern=r"^[0-9]{1,16}$")] = "0",
) -> StreamingResponse:
    resources: Resources = request.app.state.resources
    async with resources.sessions() as db:
        head = await head_for(db, match)
    if through is not None:
        head = min(through, head)
    start = int(since)
    if start > head or len(request.query_params.getlist("since")) > 1:
        raise HTTPException(422)
    return StreamingResponse(
        stream(resources.sessions, match, start, head), media_type="application/json"
    )


@router.post("/{match}/simulate", dependencies=[Depends(admin_only)])
async def simulate(match: str, request: Request) -> Ball:
    if await request.body():
        try:
            if await request.json() != {}:
                raise HTTPException(422)
        except ValueError:
            raise HTTPException(422) from None
    resources: Resources = request.app.state.resources
    try:
        seq = await append(resources.sessions, match, scheduled=False)
    except UnknownMatch:
        raise HTTPException(404) from None
    assert seq is not None
    async with resources.sessions() as db:
        return (await batch(db, match, seq - 1, seq))[0]
