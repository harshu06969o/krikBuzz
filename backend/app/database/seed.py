"""Seed only missing matches. Existing game pointers, clocks and players survive."""

import asyncio
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import load_settings
from app.database.session import connect

SIDES = (
    ("Mumbai Kites", "Avi Neel Rishi Veer Jai Shaan Dhruv Kunal Aman Yash Ishaan"),
    ("Jaipur Comets", "Adil Dev Zain Arjun Mohit Prem Kabir Raj Om Ravi Nikhil"),
)


async def new_game(db: AsyncSession, match: str, game: UUID, first: int) -> None:
    args = dict(match=match, game=game, first=first)
    await db.execute(
        text("INSERT INTO games(id,match_id,first_seq) VALUES (:game,:match,:first)"),
        args,
    )
    await db.execute(
        text("INSERT INTO innings(game_id,number) VALUES (:game,1),(:game,2)"), args
    )
    await db.execute(
        text("""
        INSERT INTO over_states(game_id,innings,over_no)
        SELECT game_id, number, n FROM innings CROSS JOIN generate_series(1,5) n
        WHERE game_id=:game
    """),
        args,
    )


async def seed(db: AsyncSession, match: str = "demo") -> None:
    game = uuid4()
    created = await db.scalar(
        text("""
        INSERT INTO matches(id,current_game) VALUES (:match,:game)
        ON CONFLICT DO NOTHING RETURNING id
    """),
        dict(match=match, game=game),
    )
    if not created:
        return
    await db.execute(
        text("""
        INSERT INTO rosters(match_id,player_id,side,position,team,name)
        VALUES (:match,:player,:side,:position,:team,:name)
    """),
        [
            dict(
                match=match,
                player=f"{side}-{position}",
                side=side,
                position=position,
                team=team,
                name=name,
            )
            for side, (team, names) in enumerate(SIDES, 1)
            for position, name in enumerate(names.split(), 1)
        ],
    )
    await new_game(db, match, game, 1)


async def main() -> None:
    async with connect(load_settings()) as resources, resources.sessions.begin() as db:
        await seed(db)


if __name__ == "__main__":
    asyncio.run(main())
