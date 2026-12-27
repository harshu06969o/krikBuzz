# Decision log

## 2026-12-27 · Bounded commentary for the single-service deployment

The public API returned 36 pending lines at head 636, with no current reports. This does not distinguish a missing Render setting from a quota, request, validation or processing failure. The free service uses a single paced consumer for commentary and summaries. The model selects from per-row server-rendered phrasings, including three highlights for each summary. Only exact choices are accepted, each validated against its own row. Invalid entries are retried without discarding other successful rows. A ten-second pause after success trades editorial latency for fewer requests. Auth, score, socket delivery, Ask and moderation do not wait for this loop. Keep standalone worker behavior separate. No synthetic success, provider switch, paid request, public diagnostic route or changed wire format.

## 2026-12-27 · Official judging brief supplied by the user

G1 is two WebSocket instances coordinated with Redis pub/sub. G2 is an AI innings summary with three highlights. Wicket push, offline scorecard and voice Ask are bonuses. The 50-client delivery test applies to the public link. The local two-node run is separate evidence. An always-live demo must continue without viewers.

## 2026-12-27 · Free hosting clarification

The user confirmed Render Free. The optional app.free command runs migrations and idempotent seed before serving, then nests the existing worker and API lifespans. The shared process saves a paid worker but cannot advance the match during sleep. Compose and paid services keep their existing defaults.

## 2026-12-21 · Step 01 foundation

Follow the original [Krikbuzz.md](../../Krikbuzz.md) through step 01. Use npm workspaces, [Node 26 LTS](https://nodejs.org/en/about/previous-releases), strict TypeScript, React, Vite, TanStack Query, Express, ws, Zod, pg, the Redis client and the official Gemini SDK. Use built-in Node facilities for environment loading, request IDs, JSON logging and command orchestration. Keep socket stream state and cricket domain logic for their named steps. Use one image with the built SPA and separate commands for API, worker and migration. A separate Python edition arrived during this step. Its opening instruction says to finish this prompt and reconcile at step 02.

## 2026-12-21 · Hosting selected, access pending

Target an existing authorized always-on Linux VM with Docker Compose and Caddy. One origin simplifies browser access, TLS and upgrade routing. Start with one web process, one worker and private PostgreSQL and Redis with persistent volumes. The second replica belongs to a later step. The single VM is a failure domain. Require a named operator, confirmed access for the whole event, no sleep or short idle cutoff, DNS control, ports 80 and 443, outbound access for images and Gemini, storage, backup and rollback plans, clock sync, and approved spend. Size CPU and RAM using measured load. No server, domain, credentials, billing or launch authorization is confirmed. No infrastructure was changed. If a VM is unavailable, evaluate an always-on container service with a separate worker and managed private data services against the same criteria. See [staging](staging.md).

## 2026-12-21 · AI capacity remains unknown

No configured Gemini key or model was available. Zero external model calls. Actual model, structured output access, tier, quota, token cost and effective limits remain unknown. Validate an approved project with the manual preflight and [project quota page](https://ai.google.dev/gemini-api/docs/rate-limits). Keep the original returned model version distinct from a requested alias.

At one delivery every 2.5 seconds, before retries, moderation, Ask and summaries, the commentary budget is as follows.

| Schedule                     | Minute |  Hour |    Day | Five days |
| ---------------------------- | -----: | ----: | -----: | --------: |
| One call per delivery        |     24 | 1,440 | 34,560 |   172,800 |
| One call per four deliveries |      6 |   360 |  8,640 |    43,200 |

Four-ball batching adds up to 7.5 seconds of collection delay. Prefer one per ball where measured capacity permits. Reserve headroom for other features. Estimate daily cost from representative input and output tokens per call multiplied by the respective current prices per million tokens, divided by one million and multiplied by calls per day. Account for retries and other billable tokens. A single synthetic response cannot establish sustained throughput or production cost.

## Step 02 · 2026-12-26

No event clarification received. Restored the original brief byte-for-byte from 4f0a602. The [Python edition](../../Krikbuzz-Python.md) supersedes stack and path instructions following the already committed Python migration. Preserve the original HTTP and socket shapes. Step 01 had no application migrations or data to transform. Use reviewed forward SQL through Alembic and a separate idempotent seed.

Email is trimmed, lowercase ASCII with a dotted domain. Registration forbids extra fields. Use Argon2id with 64 MiB, three passes, one lane, random salts and two parallel hashes per API process, reviewed against [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Use the same verification work on unknown accounts. Tokens contain 32 random bytes, only SHA-256 digests are stored and sessions expire after 12 hours. Bearer dependencies fetch current roles per request. Redis counts login and signup together per minute per account (10) and address (40). Refuse when Redis is unavailable. Trust only the explicit private gateway configuration. Keep the 8 KiB limit even on chunked uploads. No public admin or promotion flow.

## Steps 03–06

No further official clarifications. Roster side and position identify a player throughout demo history. A game seed and cursor select weighted outcomes with at most two consecutive extras. Replay uses persisted outcomes. Over is one-based with legalBallNumber 1–6. scoreAfter.overs becomes 1.0 after 0.6. Scheduled due times survive restart. Extra admin balls leave them alone. Repeatable-read snapshots and keyset history use the same immutable rows as WS.

Each API node has one replaceable notification listener and shared polling per watched match. PostgreSQL sends NOTIFY only at commit. Every subscriber registers before capturing its head. The writer drains the same bounded queue after replay and repairs any sequence jump from storage. Auxiliary messages have a separate commit-ordered cursor. No viewer identity is sent on the socket.

The over completion trigger creates a unique durable settlement. Workers claim with SKIP LOCKED and commit stored points, marker, version and public notification atomically. Prediction closing and ball append share a match lock. Chat holds a separate advisory lock only while committing, so ID order matches publication order. Failed moderation never enters the outbox. Model metrics are token counts when available. Monetary cost and language accuracy are unmeasured.

## Steps 07–15

No new organizer clarification. Use an event-specific grammar for model wording and a strict semantic check for Ask. Preserve an explicit provisional state until a job validates. Sign in again on reload. No bearer persistence. Redis wakeups may be lost or duplicated, so both replicas always repair from Postgres. Keep the public shell versioned separately from the IndexedDB score. Prefer per-ball AI until a measured quota requires batching. An approved model, device, external host and publication permission remain outstanding. The [runbook](deployment.md) assumes one Linux host with two API processes, a separate worker and private persistent services.

## 2026-12-27 · Render and Vercel option

The user requested separate hosting and will configure the services. One public VITE_API_BASE selects the HTTP and WebSocket origin to prevent drift. Local /api keeps the existing gateway behavior. FastAPI continues to allow one exact frontend origin and exposes retry and request ID headers. One web service owns migrations and the worker overrides the shared image command. This option requires approved always-on compute. No change to the event contract or default Compose topology.
