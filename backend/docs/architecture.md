# From a delivery to a fan

```mermaid
sequenceDiagram
  participant F as Browser
  participant H as API hub
  participant D as PostgreSQL
  participant W as Worker
  participant M as Model
  F->>H: GET snapshot then WS since lastSeq
  H->>H: Register bounded queue
  H->>D: Read head H then pages up to H
  W->>D: Lock match, check due, commit ball, state, jobs and outbox
  D-->>H: Committed change
  H-->>F: Ordered replay then contiguous live balls
  W->>D: Claim job and commit lease
  W->>M: Public facts and allowed phrases
  M-->>W: Typed line
  W->>D: Validate then save if lease still owned
  H-->>F: Commentary patches ballSeq
```

The [pure reducer](../app/domain/cricket.py) accepts an outcome. [Selection](../app/domain/selection.py) supplies outcomes to [append](../app/database/append.py). Scheduled and private admin ticks share the same match lock as [picks](../app/modules/predictions.py). The committed head increments once per ball across games. A rollback cannot consume a cursor. A separate worker scores each completed over once. See [rules](../../README.md#scoring).

The [hub](../app/realtime/hub.py) shares a 150 ms repair poll per watched match on each node. PostgreSQL notifications and [Redis wakeups](../app/realtime/relay.py) shorten the wait. Each writer has 128 queue slots and a send deadline. A slow reader can reconnect after 1013. [Browser recovery](../../frontend/src/features/match/live.ts) preserves the last contiguous cursor, repairs holes from REST and refreshes ancillary data separately. [Offline shell](../../frontend/scripts/worker.js) bypasses API and authorized requests. Only public score state is saved in IndexedDB.

## Data model

See [initial SQL and forward revisions](../app/database/migrations/versions). UTC timestamps, foreign keys and safe integer bounds protect the wire contract.

| Records | Invariant |
| --- | --- |
| users → sessions | Unique normalized email, Argon2id password, opaque session digest with expiry and revocation |
| matches → games → innings → over_states | One shared match cursor, per-game batting order and derived scorecards. Rosters provide stable player IDs |
| deliveries | Immutable match and seq history. Rebuild snapshots by reducing persisted outcomes in game order |
| predictions and settlements | One user pick per game, innings and over. Points and settlement marker committed together |
| chat and outbox | Only approved public messages. Outbox carries committed changes. Wakeups may repeat |
| commentary_jobs and summaries | Lease token fences stale workers. Kind distinguishes the ball and innings ending on the same seq |
| push_subscriptions and jobs | Owned endpoints and per-wicket dedupe. External delivery depends on browser and push service |

## Grounding and cost

[Provider](../app/modules/ai/provider.py) uses the configured Gemini model and bounded JSON output. [Moderation](../app/modules/ai/moderation.py) receives candidate text only after local screening and shared throttling. Uncertain approval fails closed. The server supplies names, quantities and evidence. The standalone [workers](../app/workers/editorial.py) require an allowed phrase with exact placeholders and reserve every fourth claim for older work. The [single-service deployment](render-vercel.md#gemini-on-the-single-render-service) groups up to eight jobs and validates each selection against its own [allowed phrases](../app/modules/ai/editorial.py). Both modes renew leases and retain provisional copy during failures.

[Ask](../app/modules/ask.py) captures game and head, releases the DB connection and checks a typed plan against a full-question [grammar](../app/modules/ai/intent.py). Disagreement requests clarification. Supported exact questions can run during outages. [Answers](../app/modules/ai/answers.py) come from recorded deliveries through the pinned head. This narrow vocabulary can decline valid paraphrases.

For each category below collect daily requests including retries, actual billed input/output tokens per request and approved unit rates per million. Daily model cost is the sum of requests × (mean input × input rate + mean output × output rate) / 1,000,000 plus other billable tokens. Add host, storage, backups and egress separately.

| Category | Daily request basis before retries |
| --- | --- |
| Ball lines | 34,560 at 2.5 seconds plus admin deliveries |
| Summaries | Closed innings count |
| Moderation | Valid candidates passing local screening |
| Ask | Supported questions sent for classification |

No live model version, price or sustained quota was verified. Use [capacity notes](decisions.md) and the authorized preflight before turning on a backlog. Restrict logs to counters, timing, IDs and error classes.

## Attribution

Fictional teams and generated match events. Original stadium illustration, team marks and app icons. Interface icons use Lucide React. Inter and Barlow Condensed are bundled through Fontsource. Dependency versions are in [npm](../../frontend/package-lock.json) and [uv](../uv.lock). No live sports data feed.
