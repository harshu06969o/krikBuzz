CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email varchar(254) NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND position('@' in email)>1),
    name varchar(60) NOT NULL CHECK (btrim(name)<>''),
    password_hash text NOT NULL CHECK (password_hash LIKE '$argon2id$%'),
    role text NOT NULL DEFAULT 'fan' CHECK (role IN ('fan','admin')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE sessions (
    token_hash bytea PRIMARY KEY CHECK (octet_length(token_hash)=32),
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    revoked_at timestamptz
);
CREATE INDEX sessions_by_user ON sessions(user_id);
CREATE INDEX session_expiry ON sessions(expires_at);
CREATE TABLE matches (
    id varchar(64) PRIMARY KEY,
    current_game uuid NOT NULL,
    head bigint NOT NULL DEFAULT 0 CHECK (head BETWEEN 0 AND 9007199254740991),
    next_due_at timestamptz NOT NULL DEFAULT now(),
    last_tick_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX match_due ON matches(next_due_at);
CREATE TABLE rosters (
    match_id varchar(64) REFERENCES matches,
    player_id text NOT NULL,
    side smallint NOT NULL CHECK (side IN (1,2)),
    position smallint NOT NULL CHECK (position BETWEEN 1 AND 11),
    team text NOT NULL,
    name text NOT NULL,
    PRIMARY KEY (match_id,player_id),
    UNIQUE (match_id,side,position)
);
CREATE TABLE games (
    id uuid PRIMARY KEY,
    match_id varchar(64) NOT NULL REFERENCES matches,
    first_seq bigint NOT NULL CHECK (first_seq BETWEEN 1 AND 9007199254740991),
    seed uuid NOT NULL DEFAULT gen_random_uuid(),
    innings smallint NOT NULL DEFAULT 1 CHECK (innings IN (1,2)),
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    result text CHECK (result IN ('tie','defended','chased')),
    CHECK ((result IS NULL) = (finished_at IS NULL)),
    UNIQUE(match_id,first_seq),
    UNIQUE(match_id,id)
);
ALTER TABLE matches ADD FOREIGN KEY(id,current_game) REFERENCES games(match_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE innings (
    game_id uuid REFERENCES games,
    number smallint CHECK (number IN (1,2)),
    snapshot jsonb CHECK (jsonb_typeof(snapshot)='object'),
    finished_at timestamptz,
    PRIMARY KEY(game_id,number)
);
CREATE TABLE over_states (
    game_id uuid,
    innings smallint,
    over_no smallint CHECK (over_no BETWEEN 1 AND 5),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','started','complete','void','cancelled')),
    runs integer NOT NULL DEFAULT 0 CHECK (runs>=0),
    legal smallint NOT NULL DEFAULT 0 CHECK (legal BETWEEN 0 AND 6),
    CHECK ((status='complete')=(legal=6)),
    PRIMARY KEY(game_id,innings,over_no),
    FOREIGN KEY(game_id,innings) REFERENCES innings
);
CREATE TABLE deliveries (
    match_id varchar(64),
    seq bigint CHECK (seq BETWEEN 1 AND 9007199254740991),
    game_id uuid NOT NULL,
    innings smallint NOT NULL,
    over_no smallint NOT NULL,
    striker text NOT NULL,
    non_striker text NOT NULL,
    bowler text NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('0','1','2','3','4','6','bowled','wide','noBall')),
    legal_ball_number smallint CHECK (legal_ball_number BETWEEN 1 AND 6),
    score_after jsonb NOT NULL CHECK (jsonb_typeof(score_after)='object'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK ((outcome IN ('wide','noBall'))=(legal_ball_number IS NULL)),
    CHECK (striker<>non_striker AND bowler NOT IN (striker,non_striker)),
    PRIMARY KEY(match_id,seq),
    UNIQUE(game_id,innings,over_no,legal_ball_number),
    FOREIGN KEY(match_id,game_id) REFERENCES games(match_id,id),
    FOREIGN KEY(game_id,innings,over_no) REFERENCES over_states,
    FOREIGN KEY(match_id,striker) REFERENCES rosters,
    FOREIGN KEY(match_id,non_striker) REFERENCES rosters,
    FOREIGN KEY(match_id,bowler) REFERENCES rosters
);
CREATE FUNCTION reject_event_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'immutable cricket history'; END $$;
CREATE TRIGGER immutable_delivery BEFORE UPDATE OR DELETE OR TRUNCATE ON deliveries FOR EACH STATEMENT EXECUTE FUNCTION reject_event_change();
CREATE TRIGGER immutable_roster BEFORE UPDATE OR DELETE OR TRUNCATE ON rosters FOR EACH STATEMENT EXECUTE FUNCTION reject_event_change();
CREATE TABLE predictions (
    game_id uuid,
    innings smallint,
    over_no smallint,
    user_id uuid REFERENCES users,
    bucket text NOT NULL CHECK (bucket IN ('0-5','6-10','11+')),
    points smallint CHECK (points IN (0,3,10)),
    cancelled boolean NOT NULL DEFAULT false CHECK (NOT cancelled OR points IS NULL),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(game_id,innings,over_no,user_id),
    FOREIGN KEY(game_id,innings,over_no) REFERENCES over_states
);
CREATE TABLE chat (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY CHECK (id BETWEEN 1 AND 9007199254740991),
    match_id varchar(64) NOT NULL REFERENCES matches,
    user_id uuid NOT NULL REFERENCES users,
    body varchar(500) NOT NULL CHECK (btrim(body)<>''),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX chat_cursor ON chat(match_id,id);
CREATE TABLE commentary_jobs (
    match_id varchar(64),
    seq bigint,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','leased','ready','unavailable')),
    line text,
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts>=0),
    lease_token uuid,
    available_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(match_id,seq),
    FOREIGN KEY(match_id,seq) REFERENCES deliveries
);
CREATE INDEX commentary_queue ON commentary_jobs(status,available_at);
CREATE TABLE summaries (
    game_id uuid,
    innings smallint,
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(game_id,innings),
    FOREIGN KEY(game_id,innings) REFERENCES innings
);
CREATE TABLE outbox (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    match_id varchar(64) NOT NULL REFERENCES matches,
    kind text NOT NULL CHECK (btrim(kind)<>''),
    ball_seq bigint,
    payload jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz,
    CHECK (kind<>'ball' OR ball_seq IS NOT NULL),
    UNIQUE(match_id,kind,ball_seq),
    FOREIGN KEY(match_id,ball_seq) REFERENCES deliveries
);
CREATE INDEX outbox_pending ON outbox(created_at,id) WHERE published_at IS NULL;
CREATE TABLE push_subscriptions (
    endpoint text PRIMARY KEY CHECK (endpoint LIKE 'https://%' AND length(endpoint)<=2048),
    user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
    match_id varchar(64) NOT NULL REFERENCES matches,
    p256dh text NOT NULL,
    auth text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX push_match ON push_subscriptions(match_id,user_id);
