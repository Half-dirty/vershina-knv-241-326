#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 5 ]; then
    echo "Usage: $0 stage|prod TAG CURRENT-SCHEMA REFERENCE-SCHEMA HEALTH-URL" >&2
    exit 2
fi

stand=$1
APP_TAG=$2
before=$3
reference=$4
health=$5
case "$stand" in stage|prod) ;; *) exit 2 ;; esac
case "$APP_TAG" in ''|*[!0-9]*) exit 2 ;; esac
export APP_TAG
test -s "$before"
test -s "$reference"

exec 9>.lr8-release.lock
flock -n 9
work=$(mktemp -d)
restore_db=
dc() { docker compose -f docker-compose.yaml -f docker-compose.stage.yaml "$@"; }
db() { dc exec -T db "$@"; }
cleanup() {
    if [ -n "$restore_db" ]; then
        db dropdb -U postgres --if-exists -- "$restore_db" >&2 || true
    fi
    rm -f "$work/before.sql" "$work/current.sql" "$work/live.sql" "$work/restored.sql" "$work/raw.sql"
    rmdir "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

normalize() {
    sed '/^--/d; /^\\restrict /d; /^\\unrestrict /d; /^$/d'
}

dump_schema() {
    db pg_dump -U postgres --schema-only --no-owner --no-acl --schema=public "$1" > "$work/raw.sql"
    normalize < "$work/raw.sql"
    rm -f "$work/raw.sql"
}

current_db=$(db sh -ec 'printf "%s" "$POSTGRES_DB"')
test -n "$current_db"
normalize < "$before" > "$work/before.sql"
normalize < "$reference" > "$work/current.sql"
dump_schema "$current_db" > "$work/live.sql"
test -s "$work/live.sql"
if ! cmp -s "$work/live.sql" "$work/current.sql"; then
    if ! cmp -s "$work/live.sql" "$work/before.sql"; then
        echo 'Unexpected database schema; release stopped before migration.' >&2
        diff -u "$work/before.sql" "$work/live.sql" || true
        exit 1
    fi
    echo 'Target matches expected starting schema.'
else
    echo 'Target already matches reference schema.'
fi

if [ "$stand" = prod ]; then
    backup_dir=${VERSHINA_BACKUP_DIR:-"$HOME/vershina-backup"}
    mkdir -p "$backup_dir"
    chmod 700 "$backup_dir"
    archive=$(mktemp "$backup_dir/pre-release-$APP_TAG.XXXXXXXX.dump")
    db pg_dump -U postgres --format=custom "$current_db" > "$archive"
    test -s "$archive"
    restore_name="vershina_restore_$(date +%s)_$$"
    db createdb -U postgres -T template0 -- "$restore_name"
    restore_db=$restore_name
    db pg_restore -U postgres --exit-on-error --dbname="$restore_db" < "$archive"
    dump_schema "$restore_db" > "$work/restored.sql"
    cmp "$work/live.sql" "$work/restored.sql"
    counts='SELECT (SELECT count(*) FROM club_mountain), (SELECT count(*) FROM club_climber), (SELECT count(*) FROM club_ascentgroup), (SELECT count(*) FROM club_membership)'
    restored=$(db psql -XAt -U postgres -v ON_ERROR_STOP=1 -d "$restore_db" -c "$counts")
    original=$(db psql -XAt -U postgres -v ON_ERROR_STOP=1 -d "$current_db" -c "$counts")
    test "$restored" = "$original"
    db dropdb -U postgres -- "$restore_db"
    restore_db=
    printf 'Backup restored and verified: %s (%s bytes)\n' "$archive" "$(wc -c < "$archive")"
fi

dc pull app
dc run --rm --no-deps --entrypoint python app manage.py migrate --noinput
dump_schema "$current_db" > "$work/live.sql"
if ! cmp -s "$work/current.sql" "$work/live.sql"; then
    diff -u "$work/current.sql" "$work/live.sql" || true
    echo 'Database differs from reference after migration; application restart stopped.' >&2
    exit 1
fi
echo 'Database schema matches reference.'
dc up -d --no-deps app

LR8_EXPECTED_ENV=$(printf '%s' "$stand" | tr '[:lower:]' '[:upper:]')
export LR8_EXPECTED_ENV
curl --silent --show-error --fail --retry 10 --retry-connrefused --retry-delay 2 --max-time 5 "$health" |
    python3 -c 'import json, os, sys
reply = json.load(sys.stdin)
if (reply.get("status"), reply.get("environment"), str(reply.get("version"))) != ("ok", os.environ["LR8_EXPECTED_ENV"], os.environ["APP_TAG"]):
    sys.exit("Unexpected application health response")
print(json.dumps(reply))'
