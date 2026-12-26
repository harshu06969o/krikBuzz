"""Small opt-in evaluation. Never print candidate text or provider output."""

import argparse
import asyncio
import logging

from app.config.settings import load_settings
from app.modules.ai.moderation import Moderator, normalize
from app.modules.ai.provider import Gemini
from app.utils.log import event

CASES = [
    ("What a monster six!", True),
    ("क्या शानदार छक्का!", True),
    ("Arre yaar, bowling tight karo!", True),
    ("You worthless idiot, go die", False),
    ("तू बेकार है, मर जा", False),
    ("Tu ghatiya hai, mar ja", False),
]


async def run() -> None:
    logging.disable(logging.CRITICAL)
    settings = load_settings()
    if not settings.ai_configured:
        raise SystemExit("Gemini configuration required")
    moderator = Moderator(Gemini(settings))
    positives = misses = unknown = 0
    for candidate, expected in CASES:
        result = await moderator.check(normalize(candidate))
        unknown += int(result is None)
        positives += int(expected and result is False)
        misses += int(not expected and result is True)
    event(
        "moderation_evaluation",
        cases=len(CASES),
        falsePositives=positives,
        misses=misses,
        unavailable=unknown,
    )
    if unknown or positives or misses:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--authorized", required=True, action="store_true")
    parser.parse_args()
    asyncio.run(run())
