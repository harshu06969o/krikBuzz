# Local evidence

2026-12-26 Windows Python 3.12 to isolated WSL PostgreSQL 16.2 and Redis 7.0.15. Two supervisors, one cancelled after the second tick. Five scheduled deliveries spanning game rollover. DB gaps 2.402937, 2.418421, 2.505317, 2.586893 s. Reader gaps 2.438, 2.422, 2.484, 2.609 s. Run `uv run pytest -qs tests/integration/test_cadence.py` in backend.

Run `node scripts/fanout.mjs` in frontend on an isolated running stack with demo already ticking. Fifty live sockets plus paused, replay and reconnect peers. Waits at least 60 seconds and through rollover. Saves per-frame times in ignored fanout.log. Local clocks must agree. Long baseline pending by request.

Short regression run on the same isolated services. Independent replay checked 320 cursors over four tied games, including REST pagination, extras, stored totals and rates. Twenty-five simultaneous picks yielded one 201 and 24 conflicts. Both first-ball lock orders passed. Uvicorn and two real WebSocket clients verified replay, live balls, chat and rank invalidation. Redis admitted five attempts including blocked and unavailable verdicts. Accelerated Redis key expiry allowed another attempt. Model outputs were test fixtures. Browser-to-browser and full ten-second wall-clock expiry evidence remain pending.

Cadence with a test-only 8 second provider delay, two supervisors and rollover. DB gaps 2.444408, 2.580913, 2.476377 and 2.502582 seconds. Maximum reader gap 2.454 seconds. Playwright two-context and keyboard tests passed in 26.7 s. Real chat approval remains blocked.
