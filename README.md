# Krikbuzz Live

Step 01 provides a connection screen and service probes. Identity, match data and simulation start in later steps. See [the brief](Krikbuzz.md), [working instructions](AGENTS.md), [progress](docs/progress.md), [decisions](docs/decisions.md) and [wire examples](docs/api.md).

## Clean checkout

Use [Node.js](https://nodejs.org/en/about/previous-releases) 26.15.1 with npm and Docker Compose v2.24+ running Linux containers. On Windows, run Docker Desktop with its WSL 2 backend and use PowerShell or a Docker-integrated WSL distro. In PowerShell, use `npm.cmd` if local policy blocks `npm.ps1`. Run from the repository root. No local env file, database, provider key or paid service is required.

| Action                                                                  | Command                                                  |
| ----------------------------------------------------------------------- | -------------------------------------------------------- |
| Build from the lockfile, start services, migrate and wait for readiness | `docker compose up --build -d --wait --wait-timeout 120` |
| Verify in a separate disposable project, even with the app running      | `npm run verify`                                         |
| Stop the development stack and preserve volumes                         | `docker compose down`                                    |

Open [Krikbuzz Live](http://127.0.0.1:3000). Run `node ops/smoke.ts` for health, readiness, a deep link and one socket frame against that running stack. Check `docker compose ps -a` and `docker compose logs --tail=50` on failure. A successful migration job exits with code 0. Repeat it with `docker compose run --rm migrate`. Avoid sharing logs without review.

Docker builds one nonroot runtime for the API, worker and migration job. The worker currently exposes private health endpoints only. SIGINT and SIGTERM stop acceptance, drain requests and close clients with an eight-second process deadline. The local override publishes only loopback ports 3000, 55432 and 56379. Never deploy the default development stack publicly.

## Source development

Use one OS for each checkout's node_modules. Run `npm ci` and copy `.env.example` to `.env` once if absent. Start only the dependencies with `docker compose up -d --wait postgres redis`. Run `npm run migrate` then `npm run dev:api` and `npm run dev:web` in separate terminals. Open [Vite](http://127.0.0.1:5173). Both /api and /ws proxy to the API. Stop the two terminals with Ctrl+C and use the shutdown command above.

`npm run format` writes formatting. Verification runs a clean install in the checks image, then `npm run check` for formatting, ESLint, strict TypeScript, the production build and Vitest. Tests require isolated, test-only PostgreSQL and Redis. The verifier removes only its random project's volumes. CI also boots the runtime image and runs the smoke command. Use [the staging recipe](docs/staging.md) only with authorized infrastructure.

### Native Linux or WSL verification without Docker

Use a checkout in the Linux filesystem, Linux Node 26.15.1, Bash, PostgreSQL 16 server and client tools including pg_config, and Redis 7 server and CLI. As a regular user, run `npm ci && bash ops/verify-wsl.sh`. The script starts temporary loopback services on free ports, runs the same check suite, stops them and removes only their temporary data. This path does not build Docker images.

## Configuration

| Variable                     | Use                                                                                           |
| ---------------------------- | --------------------------------------------------------------------------------------------- |
| NODE_ENV                     | Explicit development, test or production. Only development gets the defaults in .env.example. |
| PORT                         | API or worker TCP port from 1 through 65535. Worker has its own container.                    |
| PUBLIC_ORIGIN                | Exact browser origin without trailing slash. Production requires HTTPS.                       |
| DATABASE_URL                 | PostgreSQL connection URI with database name. Required by migrations.                         |
| REDIS_URL                    | redis or rediss URI. Both data services require passwords in production.                      |
| GEMINI_MODEL, GEMINI_API_KEY | Optional for boot. Both required by the manual preflight.                                     |

Production injects variables at runtime. Keep secrets in ignored .env files or an external secret store. Never prefix secrets with VITE_. The browser reads same-origin endpoints only.

## Manual AI check

With approved model access and billing terms, set the two Gemini variables privately after `npm ci`, then run `npm run ai:preflight`. It sends at most one synthetic request through the official SDK, with no retries, 256 output tokens, a 12-second request timeout and 15-second watchdog. It validates [structured output](https://ai.google.dev/gemini-api/docs/structured-output) against exactly `{"runs":4}`. A missing setting, timeout, refused request, or invalid response exits nonzero. A real request may incur charges. CI never sends one.

Output separates the configured name from the returned model version, includes token usage and selected numeric quota headers when supplied, and uses null for missing evidence. Confirm [project limits in AI Studio](https://aistudio.google.com/rate-limit?timeRange=last-28-days), eligibility and billing independently. See [the call budget](docs/decisions.md).
