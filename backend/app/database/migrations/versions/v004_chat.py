from alembic import op

revision = "004_chat"
down_revision = "003_picks"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE chat ADD COLUMN client_id uuid NOT NULL DEFAULT gen_random_uuid()"
    )
    op.execute("ALTER TABLE chat ADD UNIQUE(match_id,user_id,client_id)")
