"""Run privately with a terminal. Never promote an existing fan by email."""

import asyncio
import sys
import warnings
from getpass import GetPassWarning, getpass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import load_settings
from app.database.session import connect
from app.modules.auth import Signup, hasher, register


async def provision(db: AsyncSession, data: Signup) -> None:
    encoded = await asyncio.to_thread(hasher.hash, data.password.get_secret_value())
    async with db.begin():
        if await register(db, data, encoded, admin=True):
            return
        if (
            await db.scalar(
                text("SELECT role FROM users WHERE email=:email"),
                dict(email=data.email),
            )
            != "admin"
        ):
            raise ValueError("Account already in use")


async def run(data: Signup) -> None:
    async with connect(load_settings()) as resources, resources.sessions() as db:
        await provision(db, data)


def main() -> None:
    if not sys.stdin.isatty() or len(sys.argv) != 1:
        raise SystemExit("Run interactively without arguments")
    warnings.simplefilter("error", GetPassWarning)
    try:
        email = input("Email: ")
        name = input("Display name: ")
        secret = getpass("Password: ")
        if secret != getpass("Repeat password: "):
            raise ValueError
        data = Signup.model_validate(dict(email=email, name=name, password=secret))
        asyncio.run(run(data))
    except Exception:
        raise SystemExit(
            "Cannot provision admin. Check input, account and database."
        ) from None
    print("Admin present. Existing credentials unchanged.")


if __name__ == "__main__":
    main()
