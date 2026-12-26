# Release and recovery

Only on an authorized Linux host. Local evidence is in [benchmarks](benchmarks.md). Public deployment, Docker runtime and billing checks are outstanding.

## Prepare

Use a clean Git checkout, Docker Engine with the Compose plugin v2.24+, bash, flock, OpenSSL, curl and synchronized UTC clocks. For external probes use Node 24 and npm ci in frontend. Point the approved DNS record at the host. Allow inbound TCP 80/443 to Caddy only and restrict management separately. Enable Docker at boot. Restrict outbound HTTPS at the host to certificate issuance, the configured Gemini service and [supported push hosts](../app/modules/push.py), with DNS and time sync. Data volumes must survive recreation. Keep the checkout and Compose project name stable.

Provision backend/.env privately, mode 0600, one literal unquoted assignment per line. Start from [the example](../.env.example).

| Name | Production |
| --- | --- |
| APP_ENV | production |
| SITE_ADDRESS, PUBLIC_ORIGIN | Approved hostname alone and its exact https origin without trailing slash |
| HTTP_BIND, HTTPS_BIND | Approved interface with :80 and :443 respectively |
| POSTGRES_PASSWORD, REDIS_PASSWORD | Different random secrets of at least 32 URL-safe characters, e.g. from openssl rand -hex 32 |
| DATABASE_URL, REDIS_URL | Empty for bundled services. Compose supplies internal hosts and trusted gateway settings |
| GEMINI_MODEL, GEMINI_API_KEY | Approved model ID and service key. Verify structured output, quota, spend cap and data consent before enabling |
| AI_TIMEOUT_SECONDS, AI_ATTEMPTS | 12 and 1 by default |
| VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY, VAPID_CONTACT | Private signing key, matching browser public key and monitored mailto address. Keep signing key stable |
| UPSTREAMS | Default backend:8000 backend2:8000, no affinity |

Use a clean shell. Never echo expanded Compose config or enable shell tracing. Dockerfile bases and data images are pinned by digest. The [release script](../../ops/release.sh) serializes releases, tags application images with HEAD, validates settings, starts private services, backs up, migrates and seeds once, then checks worker, API A, API B and gateway in order.

```sh
bash ops/release.sh deploy
test "$(cat .release/current)" = "$(git rev-parse HEAD)"
export RELEASE_TAG=$(cat .release/current)
docker compose --env-file backend/.env ps
export BASE_URL="https://$SITE_ADDRESS" # set SITE_ADDRESS to approved host first
curl -fsSi "$BASE_URL/api/health"
curl -fsSi "$BASE_URL/api/ready"
curl -fsSI "$BASE_URL/sw.js"
node frontend/scripts/smoke.mjs
MINUTES=30 node ops/monitor.mjs
CLIENTS=50 DURATION=180 OUTPUT=audit.log node frontend/scripts/audit.mjs
```

Run the probes from a second network with approval for the load. Compare running image tags with HEAD. Health must be exactly `{"status":"ok"}`, readiness age at most 7500 ms, API no-store, sw.js no-cache. Confirm advancing seq after leaving all tabs closed, deep links, two devices, WSS reconnect, reload offline, close all tabs and reopen for a shell update. Check voice, permission denial, real background push and unsubscribe. Check real AI approval, blocking, evidence and eventual one final line per ball including retries. Save UTC interval, geography, SHA, cost, job lag and audit without credentials. See [acceptance](submission.md).

## Operations and recovery

- Compose restarts failed long-running processes. Monitor health externally. Page on stalled seq, gaps above 3 seconds, readiness failures, rising retry counts or oldest job above 60 seconds. Check provider 429s, token counters and billing alerts at 70% and 90% of approved budget. These external alerts require operator setup.
- Keep all deliveries and evidence through judging. Budget 34,560 scheduled deliveries per day plus admin ticks. Measure database growth with pg_database_size and account for chat, indexes, WAL, Redis AOF, bounded rotated logs, backups and at least twice projected growth in free space. Alert at 70% disk use. Do not prune replay data during the event.
- Run `bash ops/release.sh backup` before releases and daily. Encrypt and copy off-host under the authorized retention policy. Run `bash ops/restore-check.sh .release/FILE.dump` for a populated dump. It restores into a disposable network-isolated database and checks the demo cursor against history. A first-install empty dump has no application data. For disaster recovery restore the last verified dump to a new volume with writers stopped, check migrations and cursors, revoke restored sessions, reconcile missed deliveries and subscriptions, then switch traffic after private probes. Never overwrite the sole copy.
- Roll back with `bash ops/release.sh rollback` only to the previous schema-compatible image. A failed rollout attempts this automatically when a previous tag exists. Retain old images. Use additive migrations with dual-compatible readers before changing writers, retire old fields after the rollback window. For an incompatible change like a pre-005 worker with revised summary keys, isolate the upgrade and use a forward fix. Do not mix incompatible releases or downgrade the live database.
- To isolate B, set UPSTREAMS=backend:8000 in backend/.env, export the current RELEASE_TAG, then run `docker compose --env-file backend/.env up -d --no-deps --no-build --force-recreate frontend`. Verify A before stopping backend2. Keep worker running. Restore B and readiness before reverting UPSTREAMS and recreating the gateway. Reconnecting sockets resume from the last applied cursor.
