from alembic import op

revision = "003_picks"
down_revision = "002_stream"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE settlements(
        game_id uuid, innings smallint, over_no smallint,
        settled_at timestamptz,
        PRIMARY KEY(game_id,innings,over_no),
        FOREIGN KEY(game_id,innings,over_no) REFERENCES over_states
    )""")
    op.execute("""
    CREATE INDEX pending_settlements ON settlements(game_id,innings,over_no)
    WHERE settled_at IS NULL""")
    op.execute("""
    CREATE TABLE rank_versions(game_id uuid PRIMARY KEY REFERENCES games,
        version integer NOT NULL CHECK(version>0))""")
    op.execute("""
    INSERT INTO settlements SELECT game_id,innings,over_no,NULL FROM over_states
    WHERE status='complete'""")
    op.execute("""
    CREATE FUNCTION queue_settlement() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        INSERT INTO settlements(game_id,innings,over_no)
        VALUES (NEW.game_id,NEW.innings,NEW.over_no) ON CONFLICT DO NOTHING;
        RETURN NEW;
    END $$""")
    op.execute("""
    CREATE TRIGGER settle_full AFTER UPDATE ON over_states
    FOR EACH ROW WHEN (NEW.status='complete' AND OLD.status<>'complete')
    EXECUTE FUNCTION queue_settlement()""")
