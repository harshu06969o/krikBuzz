import asyncio

from alembic import context
from sqlalchemy import Connection, text

from app.config.settings import load_settings
from app.database.session import Base, engine_for


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        # Serialize competing release jobs until this transaction commits.
        connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtext('krikbuzz:migrate'))")
        )
        context.run_migrations()


async def run() -> None:
    engine = engine_for(load_settings())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


asyncio.run(run())
