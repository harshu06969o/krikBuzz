# Progress ledger

## 2026-12-21 · Step 01 only

The original workspace contained Krikbuzz.md and no Git repository. Initialized main using `git init -b main`. During the run the original brief and scaffold disappeared from the workspace and a Python edition arrived. Restored the original brief from the verified test copy (Git blob 99628e7f781f68dacf9b02cb905e46d7f809deb1). Kept concurrent Python work separate. No remote changes.

- Added root workspace manifests, lockfile, TypeScript, Prettier, ESLint, environment example, ignore rules, Dockerfile, Compose files and .github/workflows/ci.yml.
- Added apps/web, apps/api and apps/worker for the connection UI, health, readiness, socket probe, request IDs, logging, static files and draining. Added packages/contracts, packages/db and packages/domain for status, configuration, real service clients, ordered SQL and a reserved domain boundary.
- Added tests, ops, README.md, AGENTS.md, [API examples](api.md), [decisions](decisions.md) and [staging](staging.md). No match schema, identity, streaming feed or simulated score. Readiness reports simulator age as null pending step 03.

### Evidence

| Check                                                                                                                                                                                                                         | Result                                                                                                                                                                                                                                                                                     |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Windows Node 26.15.1 with `npm.cmd ci --no-fund` and `npm.cmd run build`                                                                                                                                                      | Passed. Vite warned about React Query client directives. npm reported a transitive node-domexception deprecation.                                                                                                                                                                          |
| Ubuntu 24.04 WSL 2, Linux Node 26.15.1, local PostgreSQL 16.2 and Redis 7.0.15, `npm ci && bash ops/verify-wsl.sh`                                                                                                            | Real isolated services, formatting, lint, strict typecheck, production build and 32 tests passed. Includes compiled API and worker boot, exact health JSON, dependency failure, missing config, migration locking, redaction, static routing, Vite HTTP and WS proxy, SIGTERM and cleanup. |
| Runtime-only WSL copy with `npm ci --omit=dev`, `node dist/packages/db/src/migrate.js` twice and `node dist/apps/api/src/main.js`                                                                                             | Production mode with temporary local credentials. Applied zero application migrations both times as expected.                                                                                                                                                                              |
| `node ops/smoke.ts http://127.0.0.1:15082`, `node ops/smoke.ts http://127.0.0.1:15173`, `NODE_EXTRA_CA_CERTS="$tmp/cert.pem" node ops/smoke.ts https://127.0.0.1:18443`                                                       | Direct, Vite and local Caddy 2.6.2 with a temporary trusted test certificate passed health, readiness, deep link, WS/WSS frame and close. Temporary services stopped.                                                                                                                      |
| Local Chrome via Playwright at 390 × 844                                                                                                                                                                                      | Inspected connected and error screens. Interrupted readiness requests then clicked Try again. Recovered through both Vite and built SPA.                                                                                                                                                   |
| `docker-compose config -q`, `docker-compose -f ops/checks.yaml config -q`, `STAGE_DOMAIN=stage.invalid STAGE_PG_PASSWORD=test-only STAGE_REDIS_PASSWORD=test-only docker-compose -f compose.yaml -f ops/stage.yaml config -q` | Standalone Compose 2.24.6 accepted all three. No Docker engine available. Docker image boot, Compose verification and GitHub-hosted CI remain unverified.                                                                                                                                  |
| `npm.cmd run ai:preflight`                                                                                                                                                                                                    | Expected nonzero exit for missing Gemini key and model. Zero provider attempts. See [call projection and unknowns](decisions.md).                                                                                                                                                          |

No approved public host or provider access. Public TLS/WSS, billing and real model output remain blocked. No purchase or deployment. See [README](../../README.md) for the clean-start, verification and shutdown commands.

### Release matrix

| Gate                                     | State after step 01                                                                                   |
| ---------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| M1 admin controls                        | Pending                                                                                               |
| M2 cricket and persistent sequence       | Pending                                                                                               |
| M3 replay and 50-client latency          | Pending                                                                                               |
| M4 prediction settlement                 | Pending                                                                                               |
| M5 moderated chat                        | Pending                                                                                               |
| M6 grounded AI paths                     | Pending provider access and implementation                                                            |
| M7 engineering, mobile and accessibility | Partial. Local foundation verified. Docker execution, full UI and accessibility evidence outstanding. |
| G1                                       | Original brief has no explicit G1 mapping. Confirm before scoring.                                    |
| G2 innings highlights                    | Pending                                                                                               |
| Other bonuses                            | Two replicas, offline scorecard, voice and push pending. No points assumed.                           |

Next is step 02 only when requested. Reconcile the two briefs and existing files first. Preserve the HTTP contract and local evidence.

## 2026-12-26 · Step 02

Restored Krikbuzz.md (original blob above), reconciled AGENTS.md, README, .github/workflows/ci.yml and backend/docs with 77e15cb. Updated docker-compose.yml, frontend/Caddyfile, generated openapi.json and src/services/api.d.ts. Added backend/app/database/migrations/versions/v001_live.*, seed.py, modules/auth.py, admin.py, request guards, config, app and worker wiring, backend/pyproject.toml and backend/tests/integration.

Windows Node 24.15.0, uv 0.13.9, Python 3.12, fresh loopback WSL Ubuntu PostgreSQL 16.2 and Redis 7.0.15. Baseline `uv sync --locked`, `uv run pytest tests/unit -q`, `uv run alembic upgrade head`, `uv run pytest tests/integration -q`, frontend `npm.cmd ci --no-audit --no-fund` and `npm.cmd run build` passed 16 + 1 tests and Vite build. First migration attempt rolled back on a reserved index name. Renamed it. Repeated upgrade and ran `uv run python -m app.database.seed` twice. `uv run ruff format app tests`, `uv run ruff check --fix app tests`, `uv run mypy app tests scripts`, `uv run pytest -q --tb=short` passed 20 tests including normalized signup race, account conflict, hash and session lifecycle, rate limiting and seed stability. `uv run python -m scripts.export_api` and frontend `npm.cmd run contracts` regenerated types. Auth assumptions in decisions. M1 partial pending protected simulation. M2 schema only, remaining matrix as above. Next step 03 requested. Docker daemon, public staging and provider unavailable.

## Step 03 · 2026-12-26

Added app/domain cricket and selection, database/append.py, modules/matches.py, workers/simulator.py, lifespan and readiness wiring, generated frontend types and readiness parser, unit and integration fixtures. On the same isolated services ran `uv run pytest -q tests/integration/test_matches.py tests/unit --tb=short` (24 passed before adding long replay), `uv run pytest tests/integration/test_services.py -q` and `uv run pytest -q -s tests/integration/test_cadence.py --tb=short`. First timing fixture assumed a chase could only finish on ball 60. Corrected to detect actual rollover and retained the three-second ceiling. M1 protected simulation verified, M2 cadence and race verified. No staging authorization. Next step 04.

## Step 04

Added migration 002, app/realtime/hub.py, API lifespan, Docker ping and frame limits, frontend/scripts/fanout.mjs and pinned ws. PostgreSQL NOTIFY accelerates the shared 150 ms repair poll. Queue overload closes with 1013. Long baseline deferred per user. M3 implementation ready for measurement. Next 05.

## Step 05

Added v003_picks, domain/points, modules/predictions, workers/settlement, worker wiring and test_picks. Lock matches before checking the card and over. Full overs enqueue once. Version, points, marker and public refresh commit together. First test verified one winner of 25, crash rollback and ten points. Corrected the void fixture to pick over three because over two completed. Next 06.

## Step 06 and closeout · 2026-12-26

Added v004_chat, modules/chat.py, modules/ai/moderation.py, provider usage metrics, scripts/moderation_smoke.py, tests/integration/test_chat.py and additional pick race tests. Updated main, socket probe, frontend/src/features/{fans,connection}, generated schemas, tests/chat.test.tsx, Node harness, docs and README. Same local test environment as steps 02–03. No model settings available. No provider requests or deployment. No public default admin.

Ran `uv run alembic upgrade head` after each revision, `uv run ruff format app tests scripts`, `uv run ruff check --fix app tests scripts`, `uv run mypy app tests scripts`, `uv run pytest -q tests/integration/test_matches.py::test_independent_replay --tb=short --disable-warnings --show-capture=no` (passed) and `uv run pytest -q tests/integration/test_chat.py tests/integration/test_picks.py --tb=short --disable-warnings --show-capture=no` (6 passed). `uv run python -m scripts.export_api`, frontend `npm.cmd run contracts`, `npm.cmd run typecheck`, `npm.cmd test` (4 passed), `node_modules/.bin/eslint src/features/fans scripts/fanout.mjs` and `node_modules/.bin/prettier --check src/features/fans scripts/fanout.mjs` passed. Step 02 frontend lint, typecheck, Vitest and build passed. Standalone WSL docker-compose --env-file backend/.env config -q passed. Docker daemon unavailable. Final full build, long checks and browser pair deferred at user request. See [benchmarks](benchmarks.md).

| Gate | Status |
|---|---|
| M1 | Authenticated admin only, negative checks passed |
| M2 | Persistent cricket, rollover and cadence passed locally |
| M3 | Two peers verified, 50-client baseline pending |
| M4 | Picks and settlement races verified, browser pair pending |
| M5 | Throttle, chat, retry and rendering tested. Real moderation unverified |
| M6 | Provider interface only, remaining AI paths pending |
| M7 | Partial. Full mobile, accessibility, deployment and load pending |
| G1 | No confirmed mapping |
| G2 | Highlights pending |
| Bonuses | Two replicas, offline, voice and push pending |

Next is step 07 after model access. No push or infrastructure change.

## Step 07

Added revision 005, database/append, modules/ai/editorial, workers/editorial, main and matches hydration. Fresh isolated WSL PostgreSQL 16.2 and Redis 7, Windows Python 3.12. Ran uv run alembic upgrade head, uv run python -m app.database.seed and uv run pytest -q tests/integration/test_editorial.py --tb=short --show-capture=no. Two passed with test-only provider including stale lease, replay, outage and wicketless innings. No live credentials or quota. G2 and M6 remain partial. Next 08.

## Step 08

Added app/modules/ask.py, ai/intent and answers, tests/unit/test_ask, integration rollover check, scripts/ask_smoke.py and wire types. Ran uv run pytest tests/unit/test_ask.py -q --tb=short --disable-warnings. All 52 exact fixtures passed on the deterministic path, including 38 answers and 14 refusals or clarification requests. Zero false refusals or unsupported answers in this set. No live parsing evidence. Next 09.

## Steps 09–10

Updated frontend/src/App.tsx, features/{connection,match,fans}, styles, assets/ground.svg, index, scripts/screens.mjs and tests/journeys.spec.ts. Live uses one tab socket and contiguous catch-up before applying each scorecard. Sign in again after reload. Node 24 Windows, Caddy loopback 13010, real Python API, worker, PostgreSQL and Redis. npm.cmd run build, node scripts/screens.mjs and playwright test journeys --workers=1 passed after fixing an ambiguous locator, premature focus and 200% text overflow at 320. Two contexts checked signup, picks, ranks, Ask, reconnect and logout. Chat showed the unavailable path with no credentials. Screens in screens/. Ran uv run pytest -qs tests/integration/test_cadence.py tests/integration/test_question.py --tb=short --disable-warnings --show-capture=no. Both passed including rollover while answering. Next 11.

## Step 11

Added realtime/relay.py, node metrics and IDs, worker publishing, Compose second API and Caddy round robin. Standalone docker-compose --env-file backend/.env config -q, uv run ruff check app, uv run mypy app passed. Windows Caddy 2.11.9 at 127.0.0.1:13010 proxied two independent Uvicorn processes on 13011/13012 with shared isolated services. With A stopped, gateway returned HTTP 200 from B. After A restarted readiness alternated A/B. Worker restarted against the same match. No external host authorized. Next 12.

## Step 12

Added frontend manifest, four raster icons, scripts/shell.mjs and worker.js, public IndexedDB snapshot, voice input, read-aloud and account Alerts. Added migration 006, push API and background adapter, settings and pinned dependencies, annotations and push tests. uv run alembic upgrade head, uv run ruff check app tests scripts, uv run mypy app tests scripts and uv run pytest tests/integration/test_push.py -q passed including six synthetic endpoint and expiry checks. Browser permission and actual delivery need a supported device and configured VAPID. Next 13.

## Step 13

Added scripts/contract.py, replicas.py, frontend/scripts/smoke.mjs, tests/unit/test_reference.py, evidence/*.json. Fixed intermediate theme contrast and narrow-screen table overflow, improved answer units and covered up to two consecutive overs including extras. Windows environment in benchmarks. Native PostgreSQL 16.16 temporary cluster on loopback 55496, Redis 7.0.15 on loopback 56439. Used uv run alembic upgrade head and uv run python -m app.database.seed twice then uv run pytest -q --tb=short --show-capture=no --disable-warnings (98 passed including 100 generated games). uv run python -m scripts.contract checked literal API responses and replay through 275. uv run python -m scripts.replicas checked shared limiting and Redis recovery. Frontend BASE_URL=http://127.0.0.1:13010 node scripts/audit.mjs (second run OUTPUT=native-audit.log), npm.cmd run build, npm.cmd run lint, npm.cmd test (4 passed), playwright test --workers=1 (8 passed after fixes), npm.cmd audit --audit-level=high (zero). See both measurements and clock diagnosis in benchmarks. Next 14.

## Step 14

Added ops/release.sh, restore-check.sh, monitor.mjs and deployment.md. Updated Compose tags and Caddy caching, normalized script and stub formatting. Ran bash -n ops/release.sh, bash -n ops/restore-check.sh, node --check ops/monitor.mjs, standalone docker-compose --env-file backend/.env config -q and caddy validate --adapter caddyfile --config frontend/Caddyfile. Local TLS smoke via NODE_EXTRA_CA_CERTS pointing at a temporary test certificate, BASE_URL=https://127.0.0.1:13443 TWO_NODES=1 node scripts/smoke.mjs passed. Restored disposable PostgreSQL 16 custom dump (pg_dump --inserts -Fc, pg_restore --no-owner --no-acl -f, isolated transactional import) into a fresh native cluster, verified demo head and delivery count both 253 and revision 006_push. No Docker engine for container lifecycle or scripted restore, authorized hosting, device, provider or push credentials for external checks. No unattended public monitor. Next 15.

## Step 15 · 2026-12-26

Updated README.md, backend/docs/{architecture,api,benchmarks,decisions,demo,submission,progress}.md, frontend/scripts/audit.mjs and .gitattributes. The ZIP identifies the benchmark revision without Git metadata. No official clarification, external publication, real provider call, submission or tag.

Windows 11, Node 24.15.0, Python 3.12, uv 0.13.9, disposable native PostgreSQL 16.16 and WSL Redis 7.0.15. At ef2b201 used git archive --output=test.zip HEAD and Expand-Archive to a new temp directory. With APP_ENV=test and private local URLs, ran uv sync --locked, uv run alembic upgrade head, uv run python -m app.database.seed twice, uv run pytest -q tests/integration/test_services.py --tb=short --show-capture=no (real app startup, scheduled append, readiness passed), uv run ruff format --check app tests scripts stubs, uv run ruff check app tests scripts stubs, uv run mypy app tests scripts, uv run python -m scripts.export_api. In extracted frontend ran npm.cmd ci --prefer-offline --no-audit --no-fund, npm.cmd run contracts and npm.cmd run build. Generated contract diff empty. Main checkout npm.cmd run lint, npm.cmd run build and npm.cmd test passed. After archive-stamp change ran eslint scripts/audit.mjs, prettier --check scripts/audit.mjs and node --check scripts/audit.mjs.

Git history reviewed with git log, git fsck --no-dangling, tracked file and common key-pattern checks. Package via git archive --format=zip --output=Krikbuzz-Live.zip HEAD. See [release matrix](submission.md) for evidence. M1–M4 proven locally. M5, M6 and M7 partial. G1 mapping blocked. G2 partial. Replica and offline bonuses proven locally. Voice and push partial. Next is an authorized Docker rollout and external AI, device, load and duration checks per [deployment](deployment.md).

## 2026-12-27 · Render and Vercel configuration

### README and architecture review

Rebuilt README.md around the demo, paired screenshots, measured local fan-out, replay, AI guardrails, scoring, HTTP contract, local setup, deployment and verification. Corrected obsolete batching guidance in backend/docs/architecture.md and recorded this review in backend/docs/progress.md. Compared the README structures of FastAPI, Supabase, Excalidraw, Redis, Immich and Grafana. No runtime changes.

Windows PowerShell, Node 24, Python 3.12. Ran `git status --short --branch`, `git diff --check`, `uv run --no-project --with markdown-it-py python -` with an inline Markdown and evidence checker, and `node --input-type=module --check` on the extracted JS. The parsed README contained 103 link/image references, 13 tables and five balanced details sections. Local paths and heading targets resolved. Verified 3,600 unique client/seq pairs and maximum 60.5 ms in native-audit.json. Ran the example with `node --input-type=module` against the public Render origin and checked 2139–2141 against GET /api/matches/demo/balls?since=2138&through=2141 using `backend/.venv/Scripts/python.exe -`. The middle wide advanced the score while overs remained 2.3. HTTP checks returned 200 for the Vercel page, health, readiness, snapshot and push config. At seq 2045 all 36 recent lines were pending and the push key was null.

No Docker engine for fresh Compose boot. No paid requests, account writes, hosted load test or app suite rerun for this documentation change. M1/M4 proven locally, M2/M3 sampled publicly, M5–M7 partial, G1 local, G2 partial, offline local, voice and push pending device verification. Next verify provider coverage and the hosted 50-client target on authorized infrastructure.

Single-service AI follow-up. Updated backend/app/{config/settings,free,main,modules/ai/editorial,modules/ai/provider,workers/editorial}.py, backend/tests/{unit/test_gemini,integration/test_editorial}.py, backend/docs/{decisions,render-vercel,progress}.md and ops/monitor.mjs. One paced loop selects up to eight jobs with independent validation, bounded retry pacing and status-only diagnostics. Monitor reports recent ready count and last ready sequence. The hosted snapshot at head 636 still had 36 pending lines before these changes. No live provider calls, credential changes or external release.

Windows Python 3.12.16, uv 0.13.9, temporary WSL Ubuntu PostgreSQL 16.2 and Redis 7.0.15 on loopback ports 55487/56387. APP_ENV=test, isolated database batchcheck, Redis DB 2, no live AI credentials. From backend ran `uv run --locked alembic upgrade head`, `uv run --locked python -m app.database.seed`, `uv run --locked ruff format --check app tests scripts`, `uv run --locked ruff check app tests scripts`, `uv run --locked mypy app tests scripts`, `uv run --locked pytest -q --tb=short --show-capture=no`. First suite had one lease failure with a backwards database timestamp during the test. Set fixture expiry explicitly in the past without changing production leases or thresholds. Fresh database passed 105 tests, five dependency deprecation warnings. SDK loopback covered 200/403/404/429. Ran `.venv/Scripts/python.exe` with an inline combined-lifespan check on a second disposable database, migrations, repeated seed and synthetic model choices. Five of five deliveries received commentary and readiness passed. Test services stopped. Root `node --check ops/monitor.mjs` and `git diff --check` passed. Frontend unchanged. Docker and live Render logs unavailable.

M1/M4 locally proven, M2/M3 partial hosted evidence, M5–M7 partial, G1 local, G2 partial, offline local, voice and push pending device verification. Next authorized deployment, check provider codes, generated counts and commentary age, then verify live moderation, Ask, three highlights and sustained hosted delivery. Free sleep and unknown daily quota remain limitations.

Judging audit after the official brief. Updated backend/docs/{decisions,submission,progress}.md only. Windows Python 3.12 via PowerShell here-strings piped to `backend/.venv/Scripts/python.exe` using urllib.request and websockets. Public read-only checks against the Render origin in submission.md used GET /api/health, /api/ready, /api/matches, /api/matches/demo, /api/matches/demo/balls?since=0 and /api/matches/demo/push. WSS /ws?matchId=demo yielded seq 403–406, then /ws?matchId=demo&since=403 yielded 404–406 after a handshake timeout and retry. HTTP probes also required retries. All 458 replayed balls pending commentary. No push public key. No production writes, model calls or load run. Checked `git diff --check`. M1 and M4 local, M2 and M3 partial public evidence, M5–M7 partial. G1 confirmed as two-node Redis fan-out and proven locally, G2 partial, offline local, voice unverified and push disabled publicly. Next investigate editorial retries and provider access before testing public AI, duration, 50-client latency and device bonuses.

Blank screen follow-up in frontend/src/{main.tsx,services/endpoints.ts}, frontend/tests/endpoints.test.tsx and backend/docs/{render-vercel,progress}.md. The public Vercel bundle contained a bare Render origin and threw before React mounted. Render readiness returned HTTP 200 with the correct Vercel CORS origin. Accept bare origins and trailing slashes, show an alert for invalid configuration. On Windows Node 24 ran `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd test` (13 passed), `$env:VITE_API_BASE="https://krikbuzz-api-qhfe.onrender.com"; npm.cmd run build`, and `node --input-type=module` with Vite preview and Playwright Chromium on loopback. Brand rendered and requested /api/ready with no startup exception. Public browser navigation initially timed out. Next redeploy and verify the live score and WSS. Matrix unchanged.

Follow-up for Render Free added backend/app/free.py and updated backend/tests/unit/test_foundation.py and backend/docs/{decisions,render-vercel,progress}.md. Repeated the backend commands below in the same Windows environment. Fixed the new test's whitespace-sensitive log check by parsing JSON. All 75 unit tests, Ruff and mypy passed. Both lifespans and HTTP and WS health exercised together. No Docker or isolated database integration run. Frontend unchanged. Next deploy a single free service with `python -m app.free` and verify readiness and advancing deliveries. Sleep prevents continuous operation. Matrix below unchanged.

Updated README.md, backend/docs/{render-vercel,decisions,api,progress}.md, backend/app/main.py, backend/tests/unit/test_foundation.py, frontend/.env.example, frontend/vercel.json, frontend/src/services/{endpoints,http}.ts, frontend/src/features/match/live.ts, frontend/tests/endpoints.test.tsx and frontend/scripts/smoke.mjs. Split hosting uses direct HTTPS and WSS, one production frontend origin and a paid API pre-deploy step. Private env files remain ignored and unchanged.

Windows, Python 3.12.16, uv 0.13.9, Node 24.15.0. In backend ran `uv run --locked ruff format --check app tests scripts`, `uv run --locked ruff check app tests scripts`, `uv run --locked mypy app tests scripts` and `uv run --locked pytest -q tests/unit --tb=short --show-capture=no` with test settings, synthetic localhost URLs and provider disabled. Passed 74 tests with one Starlette TestClient deprecation warning. In frontend ran `npm.cmd run lint`, `npm.cmd run typecheck`, `npm.cmd test` (9 passed), `npm.cmd run build` with VITE_API_BASE=https://cricket.example/api (verified bundle) and again with /api. At root ran `node --check frontend/scripts/smoke.mjs` and `git diff --check`.

Docker unavailable, no isolated integration stack configured for this run. No public rollout, provider traffic, live smoke, E2E or load test. Next the operator deploys per [Render and Vercel](render-vercel.md) and runs smoke and 30-minute monitoring. [Matrix](submission.md) unchanged. M1–M4 proven locally, M5–M7 partial, G1 blocked, G2 partial, replica and offline bonuses local only, voice and push partial.
