import asyncio
import sys

from app.config.settings import load_settings
from app.modules.ai.intent import classify, parse
from app.modules.ai.provider import Gemini


async def smoke() -> None:
    cfg = load_settings()
    if not cfg.ai_configured or sys.argv[1:] != ["--authorized"]:
        raise SystemExit("Requires provider configuration and --authorized")
    names = {"1-1": "Avi"}
    for q in ["who is the top scorer?", "sabse zyada run kisne banaye?", "Avi runs"]:
        result, mode = await classify(Gemini(cfg), asyncio.Semaphore(1), q, names)
        if mode != "model" or result != parse(q, names):
            raise SystemExit("Model parse failed")
    print("Three live parses passed")


if __name__ == "__main__":
    asyncio.run(smoke())
