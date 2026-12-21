#!/usr/bin/env bash
# Run in Linux or WSL as an unprivileged user, with a Linux Node installation.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$(pg_config --bindir):$PATH"
tmp=$(mktemp -d)
cleanup() {
  if [[ -n ${redis_pid:-} ]]; then
    kill "$redis_pid" 2>/dev/null || true
    wait "$redis_pid" || true
  fi
  if [[ -f "$tmp/pg/postmaster.pid" ]]; then
    pg_ctl -D "$tmp/pg" -m fast -w stop
  fi
  rm -rf -- "$tmp"
}
trap cleanup EXIT
free_port() {
  node -e "const s = require('net').createServer().listen(0,'127.0.0.1',()=>{console.log(s.address().port);s.close()})"
}
pg_port=$(free_port)
printf '%s\n' test-only > "$tmp/password"
initdb -D "$tmp/pg" -U krikbuzz --auth-local=trust --auth-host=scram-sha-256 --pwfile="$tmp/password" --no-locale -E UTF8 > /dev/null
pg_ctl -D "$tmp/pg" -o "-h 127.0.0.1 -p $pg_port -k $tmp" -l "$tmp/pg.log" -w start
createdb -h "$tmp" -p "$pg_port" -U krikbuzz krikbuzz_test
redis_port=$(free_port)
redis-server --bind 127.0.0.1 --port "$redis_port" --dir "$tmp" --save "" --appendonly no > "$tmp/redis.log" &
redis_pid=$!
for attempt in {1..50}; do
  if redis-cli -h 127.0.0.1 -p "$redis_port" ping 2>/dev/null | grep -q PONG; then break; fi
  sleep .1
done
kill -0 "$redis_pid"
env -i PATH="$PATH" HOME="$HOME" LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" \
  TEST_DATABASE_URL="postgresql://krikbuzz:test-only@127.0.0.1:$pg_port/krikbuzz_test" \
  TEST_REDIS_URL="redis://127.0.0.1:$redis_port/15" \
  npm run check
