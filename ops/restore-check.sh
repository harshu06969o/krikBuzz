#!/usr/bin/env bash
# Uses a fresh network-isolated container with no bind mounts or published ports.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $# == 1 && -s "$1" ]]
image=$(docker compose --env-file backend/.env config --images | grep '^postgres:16-alpine@sha256:')
[[ -n "$image" ]]
id=$(docker run -d --rm --network none -e POSTGRES_PASSWORD="$(openssl rand -hex 24)" "$image")
trap 'docker stop "$id" >/dev/null' EXIT
for i in {1..60}; do
    if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null; then break; fi
    sleep 1
done
docker exec -i "$id" pg_restore --exit-on-error --no-owner --no-acl -U postgres -d postgres < "$1"
docker exec -i "$id" psql -U postgres -v ON_ERROR_STOP=1 <<'SQL'
SELECT version_num FROM alembic_version;
SELECT id,head FROM matches;
DO $$ BEGIN
 IF NOT EXISTS(SELECT FROM matches WHERE id='demo') OR EXISTS(
    SELECT FROM matches m LEFT JOIN deliveries d ON d.match_id=m.id
    GROUP BY m.id,m.head HAVING count(d.seq)<>m.head OR coalesce(max(d.seq),0)<>m.head
 ) THEN RAISE EXCEPTION 'invalid match history'; END IF;
END $$;
SQL
