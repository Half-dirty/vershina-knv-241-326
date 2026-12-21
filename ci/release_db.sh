#!/bin/sh
set -eu
umask 077

if [ "$#" -ne 5 ]; then
    echo "Usage: $0 stage|prod TAG BASELINE-SHA REFERENCE-SHA HEALTH-URL" >&2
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
is_digest() {
    test "${#1}" -eq 64 && case "$1" in *[!0-9a-f]*) false ;; *) true ;; esac
}
is_digest "$before"
is_digest "$reference"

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
    rm -f "$work/raw.sql" "$work/canonical.sql"
    rmdir "$work"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

normalize() {
    sed '/^--/d; /^\\restrict /d; /^\\unrestrict /d; /^$/d'
}

schema_digest() {
    db pg_dump -U postgres --schema-only --no-owner --no-acl --schema=public "$1" > "$work/raw.sql"
    normalize < "$work/raw.sql" > "$work/canonical.sql"
    test -s "$work/canonical.sql"
    sha256sum "$work/canonical.sql" | cut -d ' ' -f 1
}

current_db=$(db sh -ec 'printf "%s" "$POSTGRES_DB"')
test -n "$current_db"
live=$(schema_digest "$current_db")
if [ "$live" != "$reference" ]; then
    if [ "$live" != "$before" ]; then
        echo 'Unexpected database schema; release stopped before migration.' >&2
        printf 'Expected %s, actual %s\n' "$before" "$live" >&2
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
    test "$(schema_digest "$restore_db")" = "$live"
    counts='SELECT (SELECT count(*) FROM club_mountain), (SELECT count(*) FROM club_climber), (SELECT count(*) FROM club_ascentgroup), (SELECT count(*) FROM club_membership)'
    restored=$(db psql -XAt -U postgres -v ON_ERROR_STOP=1 -d "$restore_db" -c "$counts")
    original=$(db psql -XAt -U postgres -v ON_ERROR_STOP=1 -d "$current_db" -c "$counts")
    test "$restored" = "$original"
    db dropdb -U postgres -- "$restore_db"
    restore_db=
    printf 'Backup restored and verified: %s (%s bytes)\n' "$archive" "$(wc -c < "$archive")"
fi

dc pull app
if [ "$stand" = stage ] && [ "$live" = "$reference" ] && [ ! -f club/migrations/0003_climber_phone.py ]; then
    note_migration=$(db psql -XAt -U postgres -v ON_ERROR_STOP=1 -d "$current_db" \
        -c "SELECT count(*) FROM django_migrations WHERE app='club' AND name='0002_ascentgroup_note'")
    if [ "$note_migration" = 0 ]; then
        dc run --rm --no-deps --entrypoint python app manage.py migrate club 0002 --fake --noinput
    fi
fi
dc run --rm --no-deps --entrypoint python app manage.py migrate --noinput
actual=$(schema_digest "$current_db")
if [ "$actual" != "$reference" ]; then
    printf 'Expected %s, actual %s\n' "$reference" "$actual" >&2
    echo 'Database differs from reference after migration; application restart stopped.' >&2
    exit 1
fi
printf '%s database schema SHA-256: %s (matches reference)\n' "$stand" "$actual"
dc up -d --no-deps app

LR8_EXPECTED_ENV=$(printf '%s' "$stand" | tr '[:lower:]' '[:upper:]')
export LR8_EXPECTED_ENV
curl --silent --show-error --fail --retry 10 --retry-connrefused --retry-delay 2 --max-time 5 "$health" |
    python3 -c 'import json, os, sys
reply = json.load(sys.stdin)
if (reply.get("status"), reply.get("environment"), str(reply.get("version"))) != ("ok", os.environ["LR8_EXPECTED_ENV"], os.environ["APP_TAG"]):
    sys.exit("Unexpected application health response")
print(json.dumps(reply))'
if [ "$stand" = stage ]; then
    printf '%s\n' "$actual" > .lr8-stage.sha.tmp
    mv -f .lr8-stage.sha.tmp .lr8-stage.sha
fi
