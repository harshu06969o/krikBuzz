# Local evidence

2026-12-26 Windows Python 3.12 to isolated WSL PostgreSQL 16.2 and Redis 7.0.15. Two supervisors, one cancelled after the second tick. Five scheduled deliveries spanning game rollover. DB gaps 2.402937, 2.418421, 2.505317, 2.586893 s. Reader gaps 2.438, 2.422, 2.484, 2.609 s. Run `uv run pytest -qs tests/integration/test_cadence.py` in backend.

Run `node scripts/fanout.mjs` in frontend on an isolated running stack with demo already ticking. Fifty live sockets plus paused, replay and reconnect peers. Waits at least 60 seconds and through rollover. Saves per-frame times in ignored fanout.log. Local clocks must agree. Long baseline pending by request.

Short regression run on the same isolated services. Independent replay checked 320 cursors over four tied games, including REST pagination, extras, stored totals and rates. Twenty-five simultaneous picks yielded one 201 and 24 conflicts. Both first-ball lock orders passed. Uvicorn and two real WebSocket clients verified replay, live balls, chat and rank invalidation. Redis admitted five attempts including blocked and unavailable verdicts. Accelerated Redis key expiry allowed another attempt. Model outputs were test fixtures. Browser-to-browser and full ten-second wall-clock expiry evidence remain pending.

Cadence with a test-only 8 second provider delay, two supervisors and rollover. DB gaps 2.444408, 2.580913, 2.476377 and 2.502582 seconds. Maximum reader gap 2.454 seconds. Playwright two-context and keyboard tests passed in 26.7 s. Real chat approval remains blocked.

## 50-client closed interval

Windows 11 loopback, Caddy 2.11.9 and Python 3.12, two Uvicorn nodes with 25 clients each. Worker separate. Node 24.15.0. Each run lasted 180 seconds and crossed rollover. The first run used PostgreSQL in WSL. Windows and WSL clocks diverged (−201.5 ms minimum delay, 1391.5 ms maximum, estimated uncertainty 507.5 ms). [Failed run](evidence/audit.json). Reader cadence separately reached 3.813 seconds in the WSL test suite. No timestamps were corrected after the fact.

Restored a disposable database on native PostgreSQL 16.16 to share the client clock. Redis remained in WSL. [Measured run](evidence/native-audit.json) at afb6d0e passed on seq 258–329 inclusive. No missing, mismatched, duplicated, late or reordered events among 3,600 receptions. Median 19.5 ms, p95 37.5 ms, p99 48.5 ms, maximum 60.5 ms at client 37 seq 292. Estimated uncertainty 11 ms. Maximum server gap 2605 ms. Reconnect replay 35.3 ms. This evidence applies to the recorded local SHA.

Faults were separate. The replica probe observed ten contiguous balls on each node during repeated notifications and a four-second Redis restart, with a maximum reader gap of 2.61 seconds. Five blocked chat attempts split between A/B exhausted the shared window and the sixth returned 429. Worker stop and restart produced a separate 4.268 s gap in pre-audit WSL history. The gateway served B while A was down. Temporary local HTTPS and WSS passed with a trusted test certificate, receiving seq 322 from A and 323 from B. No public test.
