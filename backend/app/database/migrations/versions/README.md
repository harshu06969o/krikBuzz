# Forward migrations

Step 01 had no application tables. Alembic revision 001_live creates the initial schema without dropping data. Apply with one migration owner, then run python -m app.database.seed. Keep the SQL file beside its revision, one statement ending per line. Add reviewed forward revisions manually. The SQL schema is authoritative and ORM metadata is empty. Never autogenerate drops. Back up before deployment and test restores on an isolated database.
