import asyncio
from typing import Protocol

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

from app.config.settings import Settings
from app.utils.log import event


class Provider(Protocol):
    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T: ...


class Gemini:
    def __init__(self, settings: Settings):
        self.settings = settings

    async def generate[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        try:
            return await self._request(prompt, schema)
        except Exception as exc:
            event(
                "ai_failure",
                schema=schema.__name__,
                kind=type(exc).__name__,
                http=exc.code if isinstance(exc, APIError) else None,
            )
            raise

    async def _request[T: BaseModel](self, prompt: str, schema: type[T]) -> T:
        cfg = self.settings
        if not cfg.ai_configured or not cfg.gemini_api_key:
            raise RuntimeError("Gemini unavailable")
        options = types.HttpOptions(
            timeout=cfg.ai_timeout_seconds * 1000,
            retry_options=types.HttpRetryOptions(attempts=cfg.ai_attempts),
        )
        async with asyncio.timeout(cfg.ai_timeout_seconds):
            with genai.Client(
                api_key=cfg.gemini_api_key.get_secret_value().strip(),
                http_options=options,
            ) as client:
                async with client.aio as ai:
                    result = await ai.models.generate_content(
                        model=cfg.gemini_model.strip().removeprefix("models/"),
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_json_schema=schema.model_json_schema(),
                            max_output_tokens=512,
                        ),
                    )
                    usage = result.usage_metadata
                    event(
                        "ai_usage",
                        schema=schema.__name__,
                        inputTokens=usage.prompt_token_count if usage else None,
                        outputTokens=usage.candidates_token_count if usage else None,
                        totalTokens=usage.total_token_count if usage else None,
                    )
                    return schema.model_validate_json(result.text or "")
