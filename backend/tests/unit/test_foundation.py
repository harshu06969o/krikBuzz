import json
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config.settings import Settings
from app.database.session import Resources
from app.free import combined
from app.main import create_app
from app.modules.ai.preflight import main


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: object) -> Settings:
    monkeypatch.chdir(str(tmp_path))
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:test-secret@localhost/test")
    monkeypatch.setenv("REDIS_URL", "redis://:test-secret@localhost")
    return Settings()


def test_frontend_preflight(settings: Settings) -> None:
    settings.public_origin = "https://cricket.example"
    with TestClient(create_app(settings)) as client:
        headers = {
            "Origin": settings.public_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        }
        response = client.options("/api/auth/login", headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == settings.public_origin
        headers["Origin"] = "https://denied.example"
        assert client.options("/api/auth/login", headers=headers).status_code == 403


def test_health_and_headers(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/health", headers={"Origin": settings.public_origin})
        assert response.status_code == 200
        assert response.content == b'{"status":"ok"}'
        assert UUID(response.headers["x-request-id"])
        assert response.headers["server-timing"].startswith("app;dur=")
        assert response.headers["access-control-allow-origin"] == settings.public_origin
        assert response.headers["cache-control"] == "no-store"
        exposed = response.headers["access-control-expose-headers"].lower()
        assert "retry-after" in exposed and "x-request-id" in exposed
        assert (
            "access-control-allow-origin"
            not in client.get(
                "/api/health", headers={"Origin": "https://denied.example"}
            ).headers
        )


@pytest.mark.parametrize(
    ("pg", "redis"), [(True, True), (True, False), (False, True), (False, False)]
)
def test_readiness(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, pg: bool, redis: bool
) -> None:
    monkeypatch.setattr(Resources, "simulator_age", AsyncMock(return_value=100))
    monkeypatch.setattr(Resources, "probe", AsyncMock(return_value=(pg, redis)))
    with TestClient(create_app(settings)) as client:
        result = client.get("/api/ready")
        if pg and redis:
            assert result.status_code == 200
            assert result.json() == dict(
                status="ready", postgres=True, redis=True, simulatorAgeMs=100
            )
        else:
            assert result.status_code == 503
            assert result.json()["error"]["code"] == "NOT_READY"
            assert result.headers["x-redis-ready"] == str(redis).lower()
            assert result.headers["x-postgres-ready"] == str(pg).lower()


def test_failure_redaction(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    app = create_app(settings)

    @app.get("/failure")
    async def fail() -> None:
        raise RuntimeError("private-marker")

    @app.get("/validate")
    async def validate(count: int) -> int:
        return count

    with TestClient(app) as client:
        for path, status in [
            ("/failure", 500),
            ("/validate?count=private-marker", 422),
            ("/api/absent", 404),
            ("/ws", 404),
        ]:
            result = client.get(path)
            assert result.status_code == status
            error = result.json()["error"]
            assert error["code"] and error["message"]
            assert error["requestId"] == result.headers["x-request-id"]
            assert "private-marker" not in result.text
    assert "private-marker" not in capsys.readouterr().out


def test_worker_lifecycle(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    with TestClient(create_app(settings, worker=True)) as worker:
        assert worker.get("/api/health").json() == {"status": "ok"}
        assert worker.get("/openapi.json").status_code == 404
    output = capsys.readouterr().out
    assert '"started"' in output and '"stopped"' in output and '"worker"' in output


def test_free_lifecycle(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    with TestClient(combined(settings)) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        with client.websocket_connect("/ws/health") as ws:
            assert ws.receive_json() == {"status": "ok"}
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(e["role"], e["event"]) for e in events if "role" in e] == [
        ("worker", "started"),
        ("api", "started"),
        ("api", "stopped"),
        ("worker", "stopped"),
    ]


def test_socket(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        with client.websocket_connect("/ws/health") as ws:
            assert ws.receive_json() == {"status": "ok"}
            assert ws.receive()["code"] == 1000


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("PUBLIC_ORIGIN", "https://example.org/invalid"),
        ("DATABASE_URL", "sqlite:///test"),
        ("REDIS_URL", "http://bad"),
        ("APP_ENV", "production"),
        ("AI_ATTEMPTS", "100"),
        ("POSTGRES_HOST", ""),
        ("DEPENDENCY_TIMEOUT", "-1"),
    ],
)
def test_invalid(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)
    if key == "POSTGRES_HOST":
        monkeypatch.delenv("DATABASE_URL")
    with pytest.raises(ValidationError) as exc:
        Settings()
    assert "test-secret" not in str(exc.value)


async def test_no_provider(settings: Settings) -> None:
    assert not settings.ai_configured
    assert await main() == 2
