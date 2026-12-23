# Forward migrations

Run `uv run alembic revision --autogenerate -m "describe change"` from backend after importing model metadata in env.py. Review constraints, downgrade safety and data compatibility before applying. Step 01 owns no application tables.
