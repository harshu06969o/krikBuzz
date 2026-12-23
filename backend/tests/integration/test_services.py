from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.config.settings import load_settings
from app.database.session import Resources
from app.main import create_app


async def test_real_services() -> None:
    settings = load_settings()
    assert settings.app_env == "test", "Use isolated test services and APP_ENV=test"
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        resources: Resources = app.state.resources
        async with resources.sessions() as session:
            assert await session.scalar(text("SHOW timezone")) == "UTC"
            assert await session.scalar(
                text("SELECT to_regclass('alembic_version') IS NOT NULL")
            )
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/ready")
            assert response.status_code == 200
            assert response.json()["postgres"] and response.json()["redis"]
