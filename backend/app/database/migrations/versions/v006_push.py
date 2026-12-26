from alembic import op

revision = "006_push"
down_revision = "005_editorial"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE push_jobs(
          match_id varchar(64), seq bigint, endpoint text
             REFERENCES push_subscriptions ON DELETE CASCADE,
          expires_at timestamptz NOT NULL, attempted_at timestamptz,
          PRIMARY KEY(match_id,seq,endpoint),
          FOREIGN KEY(match_id,seq) REFERENCES deliveries
        )""")
    op.execute("""
        CREATE INDEX push_pending ON push_jobs(expires_at) WHERE attempted_at IS NULL
    """)
    op.execute("""
        CREATE FUNCTION on_wicket() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          INSERT INTO push_jobs(match_id,seq,endpoint,expires_at)
          SELECT NEW.match_id,NEW.seq,endpoint,NEW.created_at+interval '90 seconds'
          FROM push_subscriptions
          WHERE match_id=NEW.match_id AND created_at<=NEW.created_at
          ON CONFLICT DO NOTHING;
          RETURN NEW;
        END $$""")
    op.execute("""
        CREATE TRIGGER new_wicket AFTER INSERT ON deliveries FOR EACH ROW
        WHEN (NEW.outcome='bowled') EXECUTE FUNCTION on_wicket()""")
