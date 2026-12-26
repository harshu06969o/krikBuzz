# Local evidence

2026-12-26 Windows Python 3.12 to isolated WSL PostgreSQL 16.2 and Redis 7.0.15. Two supervisors, one cancelled after the second tick. Five scheduled deliveries spanning game rollover. DB gaps 2.402937, 2.418421, 2.505317, 2.586893 s. Reader gaps 2.438, 2.422, 2.484, 2.609 s. Run `uv run pytest -qs tests/integration/test_cadence.py` in backend.

Run `node scripts/fanout.mjs` in frontend on an isolated running stack with demo already ticking. Fifty live sockets plus paused, replay and reconnect peers. Waits at least 60 seconds and through rollover. Saves per-frame times in ignored fanout.log. Local clocks must agree. The separate closed-interval run below covers the longer gate.

Short regression run on the same isolated services. Independent replay checked 320 cursors over four tied games, including REST pagination, extras, stored totals and rates. Twenty-five simultaneous picks yielded one 201 and 24 conflicts. Both first-ball lock orders passed. Uvicorn and two real WebSocket clients verified replay, live balls, chat and rank invalidation. Redis admitted five attempts including blocked and unavailable verdicts. Accelerated Redis key expiry allowed another attempt. Model outputs were test fixtures. The later two-context run covered reconnection and ranks. Approved browser chat and a full ten-second wall-clock expiry remain unverified.

Cadence with a test-only 8 second provider delay, two supervisors and rollover. DB gaps 2.444408, 2.580913, 2.476377 and 2.502582 seconds. Maximum reader gap 2.454 seconds. Playwright two-context and keyboard tests passed in 26.7 s. Real chat approval remains blocked.

## 50-client closed interval

Windows 11 loopback, Caddy 2.11.9 and Python 3.12, two Uvicorn nodes with 25 clients each. Worker separate. Node 24.15.0. Each run lasted 180 seconds and crossed rollover. The first run used PostgreSQL in WSL. Windows and WSL clocks diverged (−201.5 ms minimum delay, 1391.5 ms maximum, estimated uncertainty 507.5 ms). [Failed run](evidence/audit.json). Reader cadence separately reached 3.813 seconds in the WSL test suite. No timestamps were corrected after the fact.

Restored a disposable database on native PostgreSQL 16.16 to share the client clock. Redis remained in WSL. [Measured run](evidence/native-audit.json) at afb6d0e passed on seq 258–329 inclusive. No missing, mismatched, duplicated, late or reordered events among 3,600 receptions. Median 19.5 ms, p95 37.5 ms, p99 48.5 ms, maximum 60.5 ms at client 37 seq 292. Estimated uncertainty 11 ms. Maximum server gap 2605 ms. Reconnect replay 35.3 ms. This evidence applies to the recorded local SHA.

Faults were separate. The replica probe observed ten contiguous balls on each node during repeated notifications and a four-second Redis restart, with a maximum reader gap of 2.61 seconds. Five blocked chat attempts split between A/B exhausted the shared window and the sixth returned 429. Worker stop and restart produced a separate 4.268 s gap in pre-audit WSL history. The gateway served B while A was down. Temporary local HTTPS and WSS passed with a trusted test certificate, receiving seq 322 from A and 323 from B. No public test.

## Reproduction and scope

Use [local setup](../../README.md) with isolated services. From backend run `uv run pytest -q --tb=short --show-capture=no --disable-warnings`. For the black-box check use `uv run python -m scripts.contract` with APP_ENV=test and TEST_PORT set to the running disposable loopback gateway port (default 13010). The replica interruption probe is restricted to a disposable fault-test stack. From frontend run `npm test`, `npx playwright test --workers=1`, `node scripts/screens.mjs` and `CLIENTS=50 DURATION=180 OUTPUT=audit.log node scripts/audit.mjs` with BASE_URL set to that gateway. The harness reads the Git revision or the source archive stamp. Never use the fault probe on a shared host.

98 backend, 4 frontend unit and 8 Chromium tests passed locally. The deterministic Ask set produced 38 correct answers, 12 correct refusals and two clarification requests. Zero false refusals and zero unsupported claims on those fixtures. The browser test observed unavailable chat. Approved delivery used provider fixtures in integration tests. Real language accuracy is unknown. With separate approval and private configuration run `uv run python -m scripts.ask_smoke --authorized` and `uv run python -m scripts.moderation_smoke --authorized` separately from deterministic tests. No paid or public checks were run.

Dependency review used `uv audit --locked` and `npm audit --audit-level=high`. No known vulnerabilities reported in those runs. File/history checks for environment files, private keys, dumps and common token patterns are limited checks. No assurance of a full security audit.
