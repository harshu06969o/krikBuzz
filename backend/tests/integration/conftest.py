from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.config.settings import load_settings
from app.database.session import Resources
from app.main import create_app


@pytest.fixture
async def live() -> AsyncIterator[tuple[Resources, AsyncClient]]:
    settings = load_settings()
    assert settings.app_env == "test"
    app = create_app(settings)
    transport = ASGITransport(app=app, client=(uuid4().hex, 9000))
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        yield app.state.resources, client
