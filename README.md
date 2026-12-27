# Krikbuzz Live

[Original brief](Krikbuzz.md) · [Python edition](Krikbuzz-Python.md) · [Progress](backend/docs/progress.md) · [Decisions](backend/docs/decisions.md) · [API](backend/docs/api.md)

Watch a five-over match without an account. Check the scorecard, replay deliveries, ask questions in English or Hinglish and make a pick for the next over. Chat requires successful moderation. The [Python edition](Krikbuzz-Python.md) defines the current stack. No public instance is verified.

[Three-minute demo](backend/docs/demo.md) · [Release checklist](backend/docs/submission.md) · [Deployment and rollback](backend/docs/deployment.md) · [Test report](backend/docs/benchmarks.md)

<img src="backend/docs/screens/390.png" width="240" alt="Mobile live match with score and delivery rail">

```mermaid
flowchart LR
  UI[React + TypeScript] <-->|HTTPS and WSS| Caddy
  Caddy <--> A[FastAPI A]
  Caddy <--> B[FastAPI B]
  A & B <--> DB[(PostgreSQL)]
  A & B <--> R[(Redis)]
  W[Worker] <--> DB
  W --> R
  A & B & W -.-> AI[Gemini]
  W -.-> Push[Web Push]
```

Local benchmark at afb6d0e showed 3,600 of 3,600 deliveries received with a worst delay of 60.5 ms. To reproduce against the local stack after npm ci, run `node scripts/audit.mjs` in frontend with synchronized clocks. Allow 180 seconds plus setup and replay. Inspect audit.log and [both runs](backend/docs/benchmarks.md). [Sequence, data and AI design](backend/docs/architecture.md).

For separate hosting follow [Render and Vercel production setup](backend/docs/render-vercel.md). Use dedicated local credentials for the commands below. Compose reads backend/.env and will use any configured external database or Gemini credentials.

## Local stack

Use Docker Desktop with Linux containers or Docker Compose v2.24+, Python 3.12 and uv 0.13.9. From the repo root in PowerShell or Bash run

```sh
uv run --no-project --python 3.12 backend/scripts/init_env.py
docker compose --env-file backend/.env up --build -d --wait --wait-timeout 180
```

The initializer only creates missing ignored env files with random local passwords. Use fresh development credentials and leave URL overrides blank in Compose. Open http://127.0.0.1:3000 or request /api/health and /api/ready. Only Caddy publishes loopback ports. The migration job upgrades and seeds before the API and worker start. Stop with `docker compose --env-file backend/.env down` to retain named volumes. Never deploy development settings publicly.

Create an admin privately with `docker compose --env-file backend/.env exec backend python -m app.admin` in an interactive terminal. Use a fresh address, a display name and a unique 12–128 character password. Repeating with the same admin leaves the password unchanged. An existing fan address is refused. No default accounts. Send tokens only via Authorization, keep them in memory and log in again after reloading.

## Local verification

For source development use Node 24 with npm and Python 3.12. Set APP_ENV=test and supply DATABASE_URL and REDIS_URL pointing at **isolated disposable** PostgreSQL 16 and Redis 7 with passwords. Do not run tests against development or production data. Use npm.cmd on Windows when needed.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python -m app.database.seed
uv run ruff format --check app tests scripts
uv run ruff check app tests scripts
uv run mypy app tests scripts
uv run pytest -q
uv run python -m scripts.export_api
cd ../frontend
npm ci
npm run contracts
npm run lint
npm run typecheck
npm test
npm run build
```

For the gateway suite with Compose running, use `npx playwright install chromium` then `npm run e2e` in frontend. CI also checks generated types for drift.

For native development use separate local services, APP_ENV=development and PUBLIC_ORIGIN=http://127.0.0.1:5173. Migrate and seed as above. In separate backend terminals run `uv run uvicorn app.main:api --factory --no-access-log --no-proxy-headers --ws websockets --ws-max-size 1024 --ws-max-queue 4 --ws-ping-interval 15 --ws-ping-timeout 10` and `uv run python -m app.workers`. Run `npm run dev` in frontend. Keep TRUST_GATEWAY false for direct access. Compose enables it only on a private backend behind Caddy, which overwrites X-Real-IP. Uvicorn ignores forwarded headers.

With separately authorized provider access only, configure GEMINI_MODEL and GEMINI_API_KEY privately and run `uv run python -m app.modules.ai.preflight` in backend. Keep secrets out of frontend, logs and Git. See [capacity assumptions](backend/docs/decisions.md).

## Scoring

Two five-over innings, eleven per side. Only legal balls count toward 30. Bowled scores zero. Wides and no-balls add one, no-balls count as faced and grant a free hit through illegals. Odd bat runs and completed overs swap ends. Five bowlers rotate. Ten wickets, 30 legal balls or reaching the target end an innings. Ties stand and a fresh game starts immediately. A null run rate means no legal balls yet.

Pick only the offered unstarted over. The first delivery including a wide closes it. The last over of innings one opens the chase pick. Only six legal balls settle. Totals include extras. Score 10 for the right bucket (0–5, 6–10, 11+), 3 for a neighbouring bucket and 0 otherwise. Unfinished and unreachable picks are void. Highest points, then exact picks, then stable user ID determine rank per game.

## Fan chat

Use 1–280 normalized characters. Five attempts per account and match per rolling ten seconds. Approved messages alone appear in chat. If moderation is unavailable, posts fail closed. With approved Gemini access and billing only, run `uv run python -m scripts.moderation_smoke --authorized` in backend to evaluate six English, Hindi and Hinglish cases. Counts are reported separately for false positives, misses and unavailable verdicts. See [local evidence](backend/docs/benchmarks.md).
