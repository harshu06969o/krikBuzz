"""Transactional wake-ups and ordered public auxiliary messages."""

from alembic import op

revision = "002_stream"
down_revision = "001_live"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE public_updates(
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        match_id varchar(64) NOT NULL REFERENCES matches,
        frame jsonb NOT NULL,
        source uuid UNIQUE NOT NULL REFERENCES outbox
    )""")
    op.execute("CREATE INDEX updates_cursor ON public_updates(match_id,id)")
    op.execute("""
    CREATE FUNCTION notify_match() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF NEW.kind IN ('chat','leaderboard') THEN
            PERFORM pg_advisory_xact_lock(hashtextextended(NEW.match_id,42));
            INSERT INTO public_updates(match_id,frame,source)
            VALUES (NEW.match_id,NEW.payload,NEW.id);
        END IF;
        PERFORM pg_notify('krik_live',NEW.match_id);
        RETURN NEW;
    END $$""")
    op.execute("""
    CREATE TRIGGER notify_outbox AFTER INSERT ON outbox
    FOR EACH ROW EXECUTE FUNCTION notify_match()""")
