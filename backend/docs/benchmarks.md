# Local evidence

2026-12-26 Windows Python 3.12 to isolated WSL PostgreSQL 16.2 and Redis 7.0.15. Two supervisors, one cancelled after the second tick. Five scheduled deliveries spanning game rollover. DB gaps 2.402937, 2.418421, 2.505317, 2.586893 s. Reader gaps 2.438, 2.422, 2.484, 2.609 s. Run `uv run pytest -qs tests/integration/test_cadence.py` in backend.

Run `node scripts/fanout.mjs` in frontend on an isolated running stack with demo already ticking. Fifty live sockets plus paused, replay and reconnect peers. Waits at least 60 seconds and through rollover. Saves per-frame times in ignored fanout.log. Local clocks must agree. Long baseline pending by request.
