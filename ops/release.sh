#!/usr/bin/env bash
# Run from a reviewed checkout on an authorized Linux host. No remote publication.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
envfile=backend/.env
[[ -f "$envfile" ]] || { echo 'Provision backend/.env first' >&2; exit 1; }
# Do not let inherited Compose variables override the reviewed file.
unset SITE_ADDRESS HTTP_BIND HTTPS_BIND POSTGRES_PASSWORD REDIS_PASSWORD UPSTREAMS RELEASE_TAG
chmod 600 "$envfile"
mkdir -p .release
exec 9>.release/lock
flock -n 9 || { echo 'Another release is running' >&2; exit 1; }
dc() { docker compose --env-file "$envfile" "$@"; }
get_setting() { sed -n "s/^$1=//p" "$envfile" | tr -d '\r'; }
origin=$(get_setting PUBLIC_ORIGIN)
[[ $(get_setting APP_ENV) == production && "$origin" == https://* ]]
[[ "$origin" == "https://$(get_setting SITE_ADDRESS)" ]]
[[ -z $(get_setting DATABASE_URL) && -z $(get_setting REDIS_URL) ]]
[[ $(get_setting HTTP_BIND) == *:80 && $(get_setting HTTPS_BIND) == *:443 ]]
[[ $(get_setting POSTGRES_PASSWORD) =~ ^[A-Za-z0-9_-]{32,}$ ]]
[[ $(get_setting REDIS_PASSWORD) =~ ^[A-Za-z0-9_-]{32,}$ ]]
dc config -q
backup() {
    local file=".release/$(date -u +%Y%m%dT%H%M%SZ).dump"
    dc exec -T postgres pg_dump -U krikbuzz -Fc krikbuzz > "$file.partial"
    dc exec -T postgres pg_restore -l < "$file.partial" >/dev/null
    mv "$file.partial" "$file"
    printf 'Saved %s\n' "$file"
}
roll() {
    export RELEASE_TAG="$1"
    for service in worker backend backend2 frontend; do
        dc up -d --no-deps --no-build --pull never --wait --wait-timeout 90 "$service" || return 1
    done
    curl -fsS --retry 4 --max-time 10 "$origin/api/ready" >/dev/null || return 1
    [[ $(curl -fsS --max-time 10 "$origin/api/health") == '{"status":"ok"}' ]] || return 1
}
case "${1:-}" in
    backup) backup ;;
    rollback)
        [[ -s .release/previous ]]
        previous=$(cat .release/previous)
        roll "$previous"
        printf '%s\n' "$previous" >.release/current
        ;;
    deploy)
        [[ -z $(git status --porcelain) ]]
        RELEASE_TAG="$(git rev-parse --verify HEAD)"
        export RELEASE_TAG
        candidate="$RELEASE_TAG"
        previous=$(cat .release/current 2>/dev/null || true)
        dc build migrate frontend
        dc run --rm --no-deps -T migrate python -c 'from app.config.settings import load_settings; assert load_settings().app_env == "production"'
        dc up -d --wait --wait-timeout 90 postgres redis
        backup
        dc run --rm --no-deps -T migrate
        if ! roll "$candidate"; then
            if [[ -n "$previous" ]]; then roll "$previous"; fi
            exit 1
        fi
        if [[ -n "$previous" && "$previous" != "$candidate" ]]; then
            printf '%s\n' "$previous" >.release/previous
        fi
        printf '%s\n' "$candidate" >.release/current
        ;;
    *) echo 'Use deploy, backup or rollback' >&2; exit 2 ;;
esac
