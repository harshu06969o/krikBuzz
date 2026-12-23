# Domain boundary

Keep cricket rules deterministic here. Pass clocks and random draws in from callers. Keep FastAPI, Redis, SQLAlchemy, model calls and transport types outside this directory. No cricket rules ship in Step 01.
