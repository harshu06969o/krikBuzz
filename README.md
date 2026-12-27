<p align="center">
  <img src="frontend/public/mark.svg" width="64" height="64" alt="">
</p>
<h1 align="center">Krikbuzz Live</h1>
<p align="center"><strong>Lose signal for an over. Come back to every ball.</strong></p>
<p align="center">
  <a href="https://krik-buzz-two.vercel.app/"><strong>Open the match centre</strong></a> ·
  <a href="https://krikbuzz-api-qhfe.onrender.com/api/matches/demo">Live JSON</a> ·
  <a href="backend/docs/demo.md">Three-minute demo</a> ·
  <a href="#quick-start">Run locally</a> ·
  <a href="backend/docs/api.md">API reference</a>
</p>

Krikbuzz Live is a mobile-first cricket match centre for a simulated five-over contest between the **Mumbai Kites** and the **Jaipur Comets**. Follow the chase, predict the next over or ask who’s leading. The same delivery history powers the scorecard, reconnect replay and evidence behind each statistical answer.

<table>
  <tr>
    <td width="24%" align="center" valign="middle"><a href="backend/docs/screens/390.png"><img src="backend/docs/screens/390.png" width="100%" alt="Phone view at 36 for 2 after four overs with the next over prediction open"></a></td>
    <td width="76%" align="center" valign="middle"><a href="backend/docs/screens/1440.png"><img src="backend/docs/screens/1440.png" width="100%" alt="Desktop view at 43 for 2 after 4.5 overs showing Veer's six and the first prediction of the chase"></a></td>
  </tr>
  <tr>
    <td align="center"><strong>4.0 overs · 36/2</strong></td>
    <td align="center"><strong>4.5 overs · 43/2</strong> · One single, three dots and a six from Veer</td>
  </tr>
</table>

**Try it without an account.** Open the match, go offline for three deliveries, then reconnect. **While you were away** totals the runs and wickets you missed and links to key balls. Open **Ask**, type “Sabse zyada run kisne banaye?” and choose **Show evidence** to inspect the scoring deliveries.

> [!NOTE]
> The [public demo](https://krik-buzz-two.vercel.app/) runs on one free Render instance. It can sleep when idle, pausing the match. On a cold start, wait for [readiness](https://krikbuzz-api-qhfe.onrender.com/api/ready) and retry. The latest public check returned a live score with provisional commentary. See [what’s verified](#whats-verified) for provider and device limits.

[Quick start](#quick-start) · [Performance](#performance) · [Architecture](#architecture) · [AI](#ai-and-evidence) · [Scoring](#scoring) · [API](#api-and-websocket) · [Development](#development) · [Deployment](#deployment) · [Docs](#documentation)

## Quick start

From a **fresh checkout**, use Docker Desktop in Linux container mode or Docker Engine with Compose v2.24+, and [uv](https://docs.astral.sh/uv/) (tested with 0.13.9). The initializer uses Python 3.12. Docker builds the frontend and backend. No Gemini key is needed to watch a match.

> [!IMPORTANT]
> The initializer preserves existing `.env` files. If you have already configured hosting, use a separate local checkout. Compose reads `backend/.env` and runs migrations and background jobs. Leave `DATABASE_URL`, `REDIS_URL` and provider keys empty for the bundled local services.

```sh
uv run --no-project --python 3.12 backend/scripts/init_env.py
docker compose --env-file backend/.env up --build -d --wait --wait-timeout 180
```

Open [localhost on port 3000](http://127.0.0.1:3000). The initializer creates local passwords, migrations prepare PostgreSQL, and the seed creates `demo`. Check [readiness](http://127.0.0.1:3000/api/ready), then refresh the [match snapshot](http://127.0.0.1:3000/api/matches/demo) after five seconds. **`lastSeq` should increase.**

| In the app | Try this | What to look for |
| --- | --- | --- |
| **Live** | Expand a delivery and filter by extras | A wide adds a run without using a legal ball |
| **Scorecard** | Switch to a previous game | Batting and bowling figures remain available after rollover |
| **Fans** | Sign up, pick the next over on Live, then return to Fans | Points update after six legal balls. Chat requires moderation |
| **Ask** | Ask “Who is the top scorer?” and then “Who will win?” | A supported statistic has a scope and sequence number. Unsupported requests are refused or clarified |

Check the running services with `docker compose --env-file backend/.env ps`. When you finish, `docker compose --env-file backend/.env down` stops the stack and keeps the named data volumes.

## Performance

**50 clients received all 72 deliveries across a game rollover.** The measured run used two local Uvicorn instances behind Caddy, 25 clients per instance, a separate worker and a 180-second observation window.

| Expected receptions | Received | Missing, duplicated or out of order | Median | p95 | p99 | Maximum |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3,600 | 3,600 | 0 | 19.5 ms | 37.5 ms | 48.5 ms | 60.5 ms |

These are **local loopback measurements** at revision `afb6d0e`, sequences 258–329. Estimated clock uncertainty was 11 ms. The longest server interval was 2.605 seconds. The public 50-client, sub-second target remains unverified.

<details>
<summary><strong>Reproduce the benchmark and inspect the failed run</strong></summary>

Start the isolated Compose stack, synchronize clocks and use Node 24. From the repository root, with `BASE_URL` unset, run the following commands.

```sh
cd frontend
npm ci
node scripts/audit.mjs
```

The [audit script](frontend/scripts/audit.mjs) defaults to 50 clients, 180 seconds and local port 3000. It writes `audit.log`. Allow extra time for connection setup and replay. Only load-test an authorized target.

The [first run](backend/docs/evidence/audit.json) failed with a 1,391.5 ms maximum delay and divergent Windows/WSL clocks. The [measured rerun](backend/docs/evidence/native-audit.json) used native PostgreSQL on the client clock. Both runs and their limitations are in the [benchmark report](backend/docs/benchmarks.md).

</details>

## Architecture

The diagram shows the **local Compose topology**. The [free deployment](backend/app/free.py) instead runs the API and worker in a single process on Render and serves the frontend from Vercel.

```mermaid
flowchart LR
    UI["React + TypeScript"] <-->|HTTP + WebSocket| Caddy
    Caddy <--> A["FastAPI A"]
    Caddy <--> B["FastAPI B"]
    A <--> DB[("PostgreSQL")]
    B <--> DB
    A <--> R[("Redis")]
    B <--> R
    W["Simulator and background jobs"] <--> DB
    W --> R
    W -.->|Commentary and summaries| AI["Gemini"]
    A -.->|Ask and moderation| AI
    B -.-> AI
    W -.-> Push["Web Push"]
```

### What happens when a fan misses three balls?

Suppose the phone last displayed **#403**. The match reaches **#406** before the network returns.

1. **Commit once.** The [writer](backend/app/database/append.py) locks the match row, rechecks the scheduled time and commits the delivery, score, cursor, pending jobs and outbox together. A rollback leaves no hole in the sequence.
2. **Resume from 403.** The [WebSocket hub](backend/app/realtime/hub.py) registers the connection before reading the current head. It sends 404, 405 and 406 in order before forwarding new balls. Only `type: "ball"` advances the cursor.
3. **Repair gaps.** PostgreSQL notifications and [Redis pub/sub](backend/app/realtime/relay.py) wake the hub. A shared poll per watched match checks for missed notifications. The [browser](frontend/src/features/match/live.ts) also fetches missing ranges over HTTP and builds the recap.
4. **Patch late commentary.** A commentary frame references `ballSeq`. It updates the existing delivery, so a slow model never has to hold up the next ball.

The permanent match ID is `demo`. A new contest changes `gameId`, resets the game’s leaderboard and continues the same increasing `seq`. Each socket has a bounded 128-frame queue. A slow reader can reconnect and replay from its last applied sequence.

**What breaks first at 100,000 fans?** A burst of reconnects could turn one shared live stream into thousands of history reads. Before adding more hubs, measure outbound bandwidth, memory per socket, queue saturation and database reads during a reconnect storm. The largest recorded run covers 50 clients. [Data model and sequence diagram](backend/docs/architecture.md)

## AI and evidence

**“Who is the top scorer?”** The server captures the game and `lastSeq` when the question arrives. If a six lands while the model is responding, the answer still refers to the same point in the match. The UI shows that sequence and links to supporting balls.

| Feature | Model responsibility | Server guarantee |
| --- | --- | --- |
| [Ask the match](backend/app/modules/ask.py) | Interpret supported English and Hinglish questions | [Validate the intent](backend/app/modules/ai/intent.py), [calculate from stored deliveries](backend/app/modules/ai/answers.py) and return evidence. Disagreement requests clarification |
| [Ball commentary](backend/app/modules/ai/editorial.py) | Choose a phrasing allowed for that delivery | The server supplies names and numbers. Provisional text stays labelled until a validated result arrives |
| [Innings report](backend/app/workers/editorial.py) | Select a summary and three highlight phrasings | Each highlight links to recorded events. A stale worker cannot finalize a reclaimed job |
| [Chat moderation](backend/app/modules/ai/moderation.py) | Classify candidate text after local screening | Only approved messages are saved and broadcast. Blocked text returns `422`, unavailable moderation returns `503` |

The single-service worker groups up to eight jobs per request, checks selections independently and pauses ten seconds between successful batches. Quota errors pause the loop for a minute. The standalone worker processes individual jobs. Supported exact questions can still use the local parser during provider outages. Other valid paraphrases may need rewording.

## Scoring

- **Match.** Eleven players per side, two innings of up to five overs. Ten wickets, 30 legal balls or reaching the chase target ends an innings. Ties stand. The simulator schedules a new delivery every 2.5 seconds while running.
- **Overs.** `4.5` means 29 legal balls. At 43/2, the run rate is `43 × 6 ÷ 29 = 8.90`. With no legal ball yet, the rate is null. Wides and no-balls add one extra. A no-ball counts as faced and carries a free hit through subsequent illegal deliveries.
- **Outcomes.** The [cricket engine](backend/app/domain/cricket.py) models 0, 1, 2, 3, 4 or 6 off the bat, bowled for zero, wides and no-balls. Odd runs and completed overs swap ends. Five bowlers rotate.
- **Predictions.** One pick per fan for the offered, unstarted over. The first delivery locks it, even a wide. The last over of innings one opens the first chase pick. Only complete overs settle. Extras count, and incomplete or unreachable picks are void.

| If the over yields 8 runs | Pick `0-5` | Pick `6-10` | Pick `11+` |
| --- | ---: | ---: | ---: |
| Points | 3 | 10 | 3 |

An exact bucket earns 10, a neighbouring bucket earns 3 and a pick two buckets away earns 0. Rank is ordered by points, exact picks, then stable user ID. [Prediction lock](backend/app/modules/predictions.py) · [Points function](backend/app/domain/points.py) · [Concurrency tests](backend/tests/integration/test_picks.py)

## Fan chat

Sign in to send 1–280 normalized characters. A Redis rolling window permits five attempts per account per match in ten seconds. Blocked and unavailable verdicts consume attempts. A sixth returns `429` with `Retry-After`. A stable optional `clientMessageId` lets the client retry the same message without posting twice. [Chat implementation](backend/app/modules/chat.py)

## API and WebSocket

Use the **Render host** for HTTP and WebSocket clients. The Vercel domain serves the browser app. Local Compose serves all three through port 3000.

| Target | HTTP origin | Socket |
| --- | --- | --- |
| Public | `https://krikbuzz-api-qhfe.onrender.com` | `wss://krikbuzz-api-qhfe.onrender.com/ws?matchId=demo` |
| Local | `http://127.0.0.1:3000` | `ws://127.0.0.1:3000/ws?matchId=demo` |

### Three deliveries, two legal balls

This [three-ball slice of the public match](https://krikbuzz-api-qhfe.onrender.com/api/matches/demo/balls?since=2138&through=2141) arrived over WebSocket and was cross-checked against HTTP history on 27 December 2026.

| Sequence | Delivery | Score | Overs |
| ---: | --- | ---: | ---: |
| 2139 | Six | 31/0 | 2.3 |
| 2140 | Wide | 32/0 | 2.3 |
| 2141 | Six | 38/0 | 2.4 |

The wide advances **`seq`** and the score, but leaves the over at **2.3**. A client that used the over as its replay cursor could skip that run.

<details>
<summary><strong>Replay the latest three deliveries with Node 24</strong></summary>

With the local stack running, save this as `replay.mjs` and run `node replay.mjs`. To try the hosted match, replace the origin with the public HTTP origin above. The script requests the latest three available deliveries and closes at the snapshot’s sequence. Your numbers will vary.

```js
const origin = 'http://127.0.0.1:3000'
const res = await fetch(origin + '/api/matches/demo')
if (!res.ok) throw new Error('Snapshot failed: ' + res.status)
const { lastSeq } = await res.json()
if (!lastSeq) throw new Error('Waiting for the first delivery. Try again shortly.')
let cursor = Math.max(0, lastSeq - 3)
const url = new URL('/ws?matchId=demo&since=' + cursor, origin)
url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
const socket = new WebSocket(url)
socket.onmessage = ({ data }) => {
  const ball = JSON.parse(data)
  if (ball.type !== 'ball') return
  if (ball.seq !== cursor + 1) {
    socket.close()
    throw new Error('Sequence gap after ' + cursor)
  }
  cursor = ball.seq
  console.log(cursor, ball.runs, ball.scoreAfter)
  if (cursor >= lastSeq) socket.close()
}
```

Omit `since` on the socket for live-only updates. Explicit `since=0` replays the full match history. HTTP history defaults to zero. A future cursor returns `409 FUTURE_CURSOR`. Fetch a fresh snapshot before resuming.

</details>

<details>
<summary><strong>HTTP routes, access levels and payloads</strong></summary>

In this table, `:id` is `demo`. Send JSON with `Content-Type: application/json`. Authenticated calls use `Authorization: Bearer <token>`. Never put tokens in a URL.

| Method and path | Access | Purpose or body |
| --- | --- | --- |
| `GET /api/health` | Public | Exactly `{"status":"ok"}` |
| `GET /api/ready` | Public | PostgreSQL, Redis and a simulator tick within 7,500 ms |
| `POST /api/auth/signup` | Public | `{email,password,name}` → token and fan |
| `POST /api/auth/login` | Public | `{email,password}` → token and user |
| `GET /api/auth/me`, `POST /api/auth/logout` | Signed in | Read or revoke the current session |
| `GET /api/matches`, `GET /api/matches/:id` | Public | Match list and snapshot with `lastSeq` and `eligiblePrediction` |
| `GET /api/matches/:id/balls?since=403` | Public | Every ball after 403, in order. Add `&through=406` to bound the range |
| `GET /api/matches/:id/games` | Public | Historical games and completed scorecards |
| `POST /api/matches/:id/predictions` | Signed in | `{innings,over,bucket}` plus optional `gameId` |
| `GET /api/matches/:id/predictions` | Signed in | Personal picks and rank |
| `GET /api/matches/:id/leaderboard` | Public | Standings for the current or selected game |
| `GET /api/matches/:id/chat` | Public | Approved messages after a chat ID |
| `POST /api/matches/:id/chat` | Signed in | `{text}` plus optional `clientMessageId` |
| `POST /api/matches/:id/ask` | Public, rate limited | `{"question":"Who is the top scorer?"}` |
| `POST /api/matches/:id/simulate` | Admin | `{}` appends one delivery |
| `GET /api/matches/demo/push` | Public | Browser signing key or null |
| `POST /api/matches/demo/push`, `POST /api/matches/demo/push/unsubscribe` | Signed in | Register or remove a device |

[Complete wire examples and errors](backend/docs/api.md) · [OpenAPI export](frontend/openapi.json) · [Generated TypeScript types](frontend/src/services/api.d.ts)

</details>

## Development

| Area | Tools | Start reading here |
| --- | --- | --- |
| Browser | React, Vite, strict TypeScript, TanStack Query, Zustand | [Match UI](frontend/src/App.tsx) · [Stream](frontend/src/features/match/live.ts) · [Offline state](frontend/src/features/match/offline.ts) |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic | [App lifecycle](backend/app/main.py) · [Routes](backend/app/modules) · [Settings](backend/app/config/settings.py) |
| Game and persistence | Pure Python, PostgreSQL, SQLAlchemy, asyncpg, Alembic | [Domain](backend/app/domain) · [Migrations](backend/app/database/migrations/versions) · [Seed](backend/app/database/seed.py) |
| Background work | asyncio, Redis, Google Gen AI SDK | [Workers](backend/app/workers) · [Realtime](backend/app/realtime) · [Gemini adapter](backend/app/modules/ai/provider.py) |
| Delivery | Docker Compose, Caddy, GitHub Actions | [Services](docker-compose.yml) · [Gateway](frontend/Caddyfile) · [CI](.github/workflows/ci.yml) · [Operations](ops) |

<details>
<summary><strong>Environment, local development without Docker and private admin setup</strong></summary>

Start from [backend/.env.example](backend/.env.example) and [frontend/.env.example](frontend/.env.example). Keep actual values in ignored files or the host’s secret store. Anything prefixed `VITE_` is visible to browsers.

| Setting | Use |
| --- | --- |
| `APP_ENV`, `PUBLIC_ORIGIN` | Development, test or production and one exact browser origin without a trailing slash. Production requires HTTPS |
| `DATABASE_URL`, `REDIS_URL` | Override bundled credentials for native or hosted services. Production requires passwords of at least 16 characters |
| `POSTGRES_PASSWORD`, `REDIS_PASSWORD` | Generated local credentials for the bundled Compose services |
| `VITE_API_BASE` | `/api` locally or the public HTTPS backend ending in `/api`. Also determines the WebSocket host |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional server-only provider settings. Check quotas and spend before enabling |
| `AI_TIMEOUT_SECONDS`, `AI_ATTEMPTS` | Default 12 seconds and one attempt |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_CONTACT` | Optional matching key pair and monitored `mailto:` address for wicket push |
| `TRUST_GATEWAY` | Keep false for direct access. Compose enables it behind a private Caddy gateway that overwrites the client IP header |

For native development, use separate local PostgreSQL and Redis services. In `backend/.env` set their URLs, `APP_ENV=development` and `PUBLIC_ORIGIN=http://127.0.0.1:5173`. Use `uv sync --locked`, `uv run alembic upgrade head` and `uv run python -m app.database.seed` from `backend/`. Start each process in its own terminal.

```sh
# backend/
uv run uvicorn app.main:api --factory --no-access-log --no-proxy-headers --ws websockets --ws-max-size 1024 --ws-max-queue 4 --ws-ping-interval 15 --ws-ping-timeout 10
```

```sh
# backend/
uv run python -m app.workers
```

```sh
# frontend/
npm ci
npm run dev
```

**Identity.** Signup creates fans. Passwords use Argon2id. Opaque session tokens expire after 12 hours and only their digests are stored in PostgreSQL. The browser keeps the token in memory, so reloading requires signing in again.

To create a private local admin on the Compose stack, run the following from the repository root. Supply a fresh email, a display name and a unique 12–128 character password interactively. An existing fan email cannot be promoted through this command. Repeating it for an existing admin preserves the password.

```sh
docker compose --env-file backend/.env exec backend python -m app.admin
```

</details>

<details>
<summary><strong>Tests, contract generation and browser checks</strong></summary>

Use Node 24, Python 3.12, [uv.lock](backend/uv.lock) and [package-lock.json](frontend/package-lock.json). Use `npm.cmd` and `npx.cmd` in PowerShell if needed. The [CI workflow](.github/workflows/ci.yml) shows the isolated service setup.

**Before running database tests**, set `APP_ENV=test` and point `DATABASE_URL` and `REDIS_URL` to **disposable**, password-protected PostgreSQL 16 and Redis 7 instances. Use a checkout without real provider keys. Tests write data. Keep these settings separate from development and hosting.

```sh
cd backend
uv sync --locked
uv run ruff format --check app tests scripts
uv run ruff check app tests scripts
uv run mypy app tests scripts
uv run alembic upgrade head
uv run python -m app.database.seed
uv run pytest -q
uv run python -m scripts.export_api
cd ../frontend
npm ci
npm run contracts
git diff --exit-code -- openapi.json src/services/api.d.ts
npm run lint
npm run typecheck
npm test
npm run build
```

Run the browser checks from `frontend/` in a separate shell with the local Compose stack running and `BASE_URL` unset.

```sh
npx playwright install chromium
npm run e2e
node scripts/smoke.mjs
```

The [backend tests](backend/tests) cover scoring, contention, leases, roles, reconnects and moderation. The [frontend tests](frontend/tests) cover component behaviour, browser journeys and accessibility. Provider fixtures exercise error handling without using paid quota.

For separately authorized **real provider** checks, use `uv run python -m app.modules.ai.preflight`, `uv run python -m scripts.ask_smoke --authorized` or `uv run python -m scripts.moderation_smoke --authorized` from `backend/`. These can consume quota and incur charges.

</details>

## Deployment

| Topology | Services | Guide |
| --- | --- | --- |
| **Free demo** | Vercel serves `frontend/dist`. One Render Docker Web Service runs `python -m app.free` from `backend/`, including migrations, seed, API and background work | [Render and Vercel](backend/docs/render-vercel.md) |
| **Separate Render services** | A paid web service owns pre-deploy migrations. A separate worker runs `python -m app.workers` from the same image | [Service settings](backend/docs/render-vercel.md#3-deploy-the-api-first-then-the-worker) |
| **Self-hosted** | Caddy, two API replicas, independent worker, PostgreSQL and Redis on an always-on Linux host | [TLS, backup, restore and rollback](backend/docs/deployment.md) |

For the hosted demo, set `PUBLIC_ORIGIN=https://krik-buzz-two.vercel.app` on Render and `VITE_API_BASE=https://krikbuzz-api-qhfe.onrender.com/api` on Vercel. Substitute your own domains for a fork. Rebuild the frontend after changing its environment. The [Render Free limits](https://render.com/docs/free) include idle sleep and a 30-day Postgres lifetime. Use persistent, always-on infrastructure for uninterrupted simulation.

### Troubleshooting

| Symptom | First check |
| --- | --- |
| App loads but never connects | Check the browser’s request to `/api/ready`. It should reach Render and return JSON. Check the Vercel production variable and redeploy |
| HTTP 403 or socket handshake denied | Match `PUBLIC_ORIGIN` to the exact browser origin, including scheme and port |
| Health is OK but readiness returns 503 | Check PostgreSQL, Redis authentication and the simulator. The free service needs `python -m app.free` |
| Score moves but commentary stays provisional | Check Render logs for `ai_unavailable`, `ai_failure` and `editorial_completed`. [Provider diagnostics](backend/docs/render-vercel.md#gemini-on-the-single-render-service) |
| Chat returns 503 | Moderation could not approve the message or a dependency failed. Respect `Retry-After` |
| Old UI after a release | Close other app tabs and reopen so the updated service worker can activate |

## What's verified

| Capability | Evidence | Remaining check |
| --- | --- | --- |
| Live scoring and replay | Public WebSocket returned 403–406 and replayed 404–406 after reconnecting from 403. [Audit notes](backend/docs/submission.md) | Hosted 50-client latency and continuous uptime |
| Auth and predictions | [Role tests](backend/tests/integration/test_identity.py) and [25 simultaneous picks](backend/tests/integration/test_picks.py) with one accepted | Full hosted fan journey |
| AI and moderation | [Fixture results](backend/docs/benchmarks.md) and [batch tests](backend/tests/integration/test_editorial.py). At the 27 Dec 2026 check, all 36 recent balls at sequence 2045 were pending | Verify live model coverage, chat approval and three-highlight summaries |
| Mobile and offline | [320 px](backend/docs/screens/320.png) · [390 px](backend/docs/screens/390.png) · [tablet](backend/docs/screens/768.png) · [scorecard](backend/docs/screens/card.png) · [zoom](backend/docs/screens/zoom.png). Offline reload tested locally | Physical devices and manual screen-reader review |
| Voice and wicket alerts | [Voice input and playback](frontend/src/features/match/Voice.tsx) and [Web Push](backend/app/modules/push.py) implemented. Public push key absent at the same check | Browser permission, speech and background notification delivery |

## Documentation

- **Explore** — [Demo script](backend/docs/demo.md) · [Judging checklist](backend/docs/submission.md) · [Technical walkthrough](backend/docs/interview-preparation.md)
- **Build** — [Current Python specification](Krikbuzz-Python.md) · [Original brief](Krikbuzz.md) · [Architecture](backend/docs/architecture.md) · [Decisions](backend/docs/decisions.md)
- **Operate** — [Hosting guide](backend/docs/render-vercel.md) · [Release runbook](backend/docs/deployment.md) · [Monitor](ops/monitor.mjs) · [Progress and test history](backend/docs/progress.md)

The teams, players, match events and stadium artwork are fictional. The interface uses Lucide React and bundles Inter and Barlow Condensed through Fontsource. [Attribution and dependencies](backend/docs/architecture.md#attribution)
