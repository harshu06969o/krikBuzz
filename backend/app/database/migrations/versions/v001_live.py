"""Forward-only initial application schema. Step 01 has no app tables."""

from pathlib import Path

from alembic import op

revision = "001_live"
down_revision = None


def upgrade() -> None:
    sql = Path(__file__).with_suffix(".sql").read_text(encoding="utf-8")
    for statement in sql.strip().split(";\n"):
        op.get_bind().exec_driver_sql(statement)


def downgrade() -> None:
    raise RuntimeError("Forward migrations only")
