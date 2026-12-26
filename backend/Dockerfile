FROM ghcr.io/astral-sh/uv:0.13.9@sha256:d3b601f0c7b118bc1753febf7c41cc80981df678445e0254284eecf84db79a7d AS uv
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project --link-mode=copy

FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
WORKDIR /srv
ENV PATH="/srv/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --system --create-home krikbuzz
COPY --from=build /srv/.venv .venv
COPY alembic.ini ./
COPY app app
USER krikbuzz
CMD ["uvicorn", "app.main:api", "--factory", "--host", "0.0.0.0", "--port", "8000", "--ws", "websockets", "--ws-max-size", "1024", "--ws-max-queue", "4", "--ws-ping-interval", "15", "--ws-ping-timeout", "10", "--no-access-log", "--no-proxy-headers", "--timeout-graceful-shutdown", "8"]
