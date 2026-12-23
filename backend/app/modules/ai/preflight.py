import asyncio
import logging
from typing import Literal

from pydantic import BaseModel

from app.config.settings import load_settings
from app.modules.ai.provider import Gemini, Provider
from app.utils.log import event


class Probe(BaseModel, extra="forbid"):
    sport: Literal["cricket"]


async def check(provider: Provider) -> None:
    await provider.generate("Identify the sport played with a cricket bat.", Probe)


async def main() -> int:
    logging.disable(logging.CRITICAL)
    settings = load_settings()
    if not settings.ai_configured:
        event("ai_unavailable", missing="GEMINI_API_KEY or GEMINI_MODEL")
        return 2
    try:
        await check(Gemini(settings))
    except Exception:
        event("ai_preflight_failed")
        return 1
    event("ai_structured_output_verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
