"""Lease one line per delivery and one digest per completed innings."""

from alembic import op

revision = "005_editorial"
down_revision = "004_chat"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE commentary_jobs DROP CONSTRAINT commentary_jobs_pkey,
        ADD COLUMN kind text NOT NULL DEFAULT 'commentary'
            CHECK (kind IN ('commentary','summary')),
        ADD COLUMN rejected int NOT NULL DEFAULT 0,
        ADD COLUMN queued_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        ADD COLUMN finished_at timestamptz,
        ADD PRIMARY KEY(match_id,seq,kind)
    """)
    op.execute("""
        UPDATE commentary_jobs j SET queued_at=d.created_at FROM deliveries d
        WHERE (j.match_id,j.seq)=(d.match_id,d.seq)
    """)
    op.execute("""
        CREATE INDEX editorial_pending ON commentary_jobs(queued_at)
        WHERE finished_at IS NULL
    """)
    op.execute("""
        INSERT INTO commentary_jobs(match_id,seq,kind,queued_at)
        SELECT d.match_id,max(d.seq),'summary',i.finished_at
        FROM innings i JOIN deliveries d ON i.game_id=d.game_id AND i.number=d.innings
        WHERE i.finished_at IS NOT NULL
        GROUP BY d.match_id,i.game_id,i.number,i.finished_at
    """)
    op.execute("""
        ALTER TABLE summaries ADD COLUMN highlights jsonb NOT NULL DEFAULT '[]'
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION notify_match() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF NEW.kind IN ('chat','leaderboard','commentary','summary') THEN
            PERFORM pg_advisory_xact_lock(hashtextextended(NEW.match_id,42));
            INSERT INTO public_updates(match_id,frame,source)
            VALUES (NEW.match_id,NEW.payload,NEW.id);
        END IF;
        PERFORM pg_notify('krik_live',NEW.match_id);
        RETURN NEW;
    END $$""")
