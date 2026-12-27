# Render and Vercel production setup

## Free demo with one Web Service

If an older build shows a blank blue screen, set Production `VITE_API_BASE` to the Render HTTPS URL ending in `/api` and redeploy Vercel. The updated client also accepts the bare HTTPS origin or a trailing slash. Close old tabs and reload to activate the updated service worker.

For Render Free use this section alone. Push the commit containing `backend/app/free.py`. Use one **Free Web Service** with Docker, root `backend`, Dockerfile `./Dockerfile`, context `.`, health path `/api/health`, and **Docker Command** `python -m app.free`. Skip pre-deploy and do not create a Background Worker. Each cold start upgrades the schema, seeds missing demo data and starts both roles in one process. Use one instance only.

Set these variables on the Web Service, substituting the actual Vercel production domain and authenticated internal URLs for same-region Render Postgres and Key Value. Both passwords must have at least 16 characters.

```dotenv
APP_ENV=production
PUBLIC_ORIGIN=https://YOUR-PROJECT.vercel.app
DATABASE_URL=<internal Postgres URL>
REDIS_URL=<authenticated internal Key Value URL>
PORT=8000
TRUST_GATEWAY=false
```

On Vercel use Vite, root `frontend`, Node 24, `npm ci`, `npm run build`, output `dist`. Set Production `VITE_API_BASE=https://YOUR-API.onrender.com/api` and redeploy. Verify Render `/api/ready` and increasing `lastSeq` at `/api/matches/demo`. See step 5 below for additional checks.

### Gemini on the single Render service

Set GEMINI_API_KEY and GEMINI_MODEL in the Web Service environment only after checking quota and billing. Local .env files are excluded from Docker builds. Keep AI_ATTEMPTS=1. For zero provider requests leave the key unset. Without a working provider, commentary stays provisional, ordinary chat fails closed and Ask can still answer supported questions through its local parser.

The free command uses one editorial loop, with up to eight independent jobs per request and a ten-second pause after each successful batch. Six slots prefer recent deliveries and two prefer older work. A new delivery can show provisional text until a later batch succeeds. Each result must select one of the allowed phrasings for its own delivery, or four choices for a summary with three highlights. Failed rows remain queued. The API and match clock keep running. At one SDK attempt this loop can still use up to about 8,640 requests per day of continuous uptime, plus separate chat and Ask requests. Check actual project limits. This is not a billing cap.

Look for these Render log events and check `node ops/monitor.mjs` with BASE_URL set to the Render origin. Readiness only measures storage and simulator health. Look for lastCommentarySeq to advance over multiple samples.

| Event | Meaning and next check |
| --- | --- |
| ai_unavailable | A key or model is missing on the running service |
| editorial_batch | Batch processing enabled. This does not confirm provider access |
| ai_failure with http 400, 401, 403 or 404 | Check key restrictions, permissions, availability, model ID and structured-output support. Editorial loop pauses five minutes |
| ai_failure with http 429 | Check project rate limits and daily quota. Editorial loop pauses one minute |
| ai_failure with null http | Inspect the exception class for timeouts, connectivity or validation errors |
| editorial_completed | Compare completed with claimed. Missing, duplicated and invalid selections remain pending |
| editorial_metrics | Compare total, generated, rejected and oldest over time for each job type |

[Render Free limits](https://render.com/docs/free) include sleep after 15 minutes without inbound traffic, temporary Postgres (30 days) and loss of Key Value data on restart. The simulator pauses during sleep. Allow time for a cold start and retry. Export important data before expiry.

## Paid alternative with separate API and worker

Use this path instead of the Compose release scripts. It assumes one always-on paid Render web service with a pre-deploy command, one paid background worker, managed Postgres and authenticated Key Value in the same region. Confirm cost, retention and backups before creating services. This is a single API deployment. The two-replica measurements in the README apply to the local Caddy stack.

## 1. Reserve your domains

Push the reviewed commit to the connected branch. Import the repo in Vercel with root `frontend`, framework Vite, Node 24, install `npm ci`, build `npm run build`, output `dist`. Copy the stable Production domain. The initial build cannot connect until step 4. Use the same domain when opening the app. Preview domains are deliberately excluded.

## 2. Set shared Render variables

Create a shared environment group and attach it to both services. Replace the examples with actual values. No surrounding quotes, blank placeholders or trailing slash on PUBLIC_ORIGIN.

```dotenv
APP_ENV=production
PUBLIC_ORIGIN=https://YOUR-PROJECT.vercel.app
DATABASE_URL=<internal Postgres URL>
REDIS_URL=<authenticated internal Key Value URL>
TRUST_GATEWAY=false
```

Both URLs need passwords of at least 16 characters. Enable internal authentication in Key Value before copying its URL. Keep external access restricted. Keep the default pool size of 5 initially. Uvicorn ignores forwarded headers, so check whether proxy addresses share rate limits before inviting a crowd. Do not enable gateway trust on an unverified proxy.

Never upload a local .env file or put provider secrets in Vercel. Keep production credentials out of local Compose, migrations and tests. Use dedicated development values locally.

## 3. Deploy the API first, then the worker

Both services use the same Git repo, branch, Docker runtime, root directory `backend`, Dockerfile `./Dockerfile`, context `.`. Start with one instance each. Coordinate releases manually so migrations finish before deploying a new worker.

| Render field | Web Service | Background Worker |
| --- | --- | --- |
| Name | krikbuzz-api | krikbuzz-worker |
| Extra variables | PORT=8000 and NODE_ID=api-1 | NODE_ID=worker-1 |
| Pre-Deploy Command | `/bin/sh -ec "alembic upgrade head && python -m app.database.seed"` | Leave empty |
| Docker Command | Leave empty | `python -m app.workers` |
| Health Check Path | `/api/health` | None |

The API uses the Dockerfile CMD. The worker replaces that CMD to run the match clock and jobs. An empty pre-deploy field on the worker prevents duplicate migration jobs. If the web service lacks pre-deploy support, check its plan before proceeding.

Wait for Render's API URL plus `/api/health` to return `{"status":"ok"}` before creating the worker. After the worker starts, check `/api/ready` for HTTP 200 and simulatorAgeMs at most 7500. Check that lastSeq at `/api/matches/demo` rises across two requests five seconds apart.

## 4. Connect Vercel

Set **only** `VITE_API_BASE=https://YOUR-API.onrender.com/api` in Vercel Production and redeploy. Include /api exactly once without a final slash. Remove obsolete VITE_WS_ORIGIN settings. The client uses Render directly for HTTP and derives wss://YOUR-API.onrender.com/ws from this value. No API rewrite is needed. Check API endpoints on Render. Vercel serves the SPA and service worker.

## 5. Verify from PowerShell

From the repository root with Node 24 and frontend dependencies installed, substitute both actual domains.

```powershell
$env:BASE_URL="https://YOUR-API.onrender.com"
$env:SITE_URL="https://YOUR-PROJECT.vercel.app"
node frontend/scripts/smoke.mjs
$env:MINUTES="30"
node ops/monitor.mjs
```

Smoke checks the SPA deep link, CORS, readiness and replay across two WebSocket connections. The monitor checks the API every 15 seconds. Also open the production frontend, test signup and login, watch live updates, disconnect and reconnect, and verify the score advances with all tabs closed.

## Optional features and updates

After verifying budget and data permissions, add GEMINI_API_KEY and GEMINI_MODEL to the API first. Run `python -m app.modules.ai.preflight` in the API shell for a real provider request. Enable both values on the worker only when prepared for commentary volume and queued jobs. Defaults are AI_TIMEOUT_SECONDS=12 and AI_ATTEMPTS=1. Without provider access, chat moderation can return 503 and AI commentary remains pending. For push, configure the same VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY and VAPID_CONTACT=mailto:your-address on both services. Create an admin only through `python -m app.admin` in a private API shell.

Before future migrations verify a recent restorable database backup. Deploy a backward-compatible API first, then the worker and frontend. Roll back to compatible revisions only. Platform code rollback does not revert database changes. See [Render deploys](https://render.com/docs/deploys), [Key Value](https://render.com/docs/key-value) and [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite).
