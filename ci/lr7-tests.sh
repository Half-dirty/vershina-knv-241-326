#!/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "Usage: sh ci/lr7-tests.sh <app-image> <teamcity-build-id>" >&2
    exit 2
fi

app_image=$1
build_id=$2
case "$build_id" in
    ''|*[!0-9]*) echo "Expected a numeric TeamCity build ID" >&2; exit 2 ;;
esac

prefix="vershina-lr7-$build_id-$$"
report="reports/lr7-tests.xml"
network_id=
db_container=
test_container=

cleanup() {
    if [ -n "$test_container" ]; then
        docker rm -f -v "$test_container" >/dev/null 2>&1 || true
    fi
    if [ -n "$db_container" ]; then
        docker rm -f -v "$db_container" >/dev/null 2>&1 || true
    fi
    if [ -n "$network_id" ]; then
        docker network rm "$network_id" >/dev/null 2>&1 || true
    fi
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p reports
rm -f "$report"
network_id=$(docker network create "$prefix")
db_password=$(od -An -N24 -tx1 /dev/urandom | tr -d '[:space:]')
django_key=$(od -An -N32 -tx1 /dev/urandom | tr -d '[:space:]')
[ -n "$db_password" ]
[ -n "$django_key" ]
export POSTGRES_PASSWORD="$db_password"
export DJANGO_SECRET_KEY="$django_key"

db_container=$(docker run --detach --rm --name "$prefix-db" \
    --network "$network_id" --network-alias db \
    -e POSTGRES_DB=lr7 -e POSTGRES_USER=lr7 -e POSTGRES_PASSWORD postgres:18.7)

attempt=0
until docker exec "$db_container" pg_isready -h 127.0.0.1 -U lr7 -d lr7 >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 60 ]; then
        echo "Test PostgreSQL did not become ready" >&2
        docker logs "$db_container" >&2
        exit 1
    fi
    sleep 1
done

test_container=$(docker create --name "$prefix-pytest" --network "$network_id" \
    -e POSTGRES_HOST=db -e POSTGRES_PORT=5432 \
    -e POSTGRES_DB=lr7 -e POSTGRES_USER=lr7 -e POSTGRES_PASSWORD -e DJANGO_SECRET_KEY \
    --entrypoint sh "$app_image" -ec '
        python -m venv --system-site-packages /tmp/lr7-venv
        /tmp/lr7-venv/bin/python -m pip install --no-cache-dir -r requirements-test.txt
        /tmp/lr7-venv/bin/python manage.py collectstatic --noinput --verbosity=0
        if [ -f schema/current.sql ]; then
            /tmp/lr7-venv/bin/python manage.py migrate --noinput
        fi
        exec /tmp/lr7-venv/bin/python -m pytest -q -p no:cacheprovider \
            --junitxml=/tmp/lr7-tests.xml \
            club/tests
    ')

docker start -a "$test_container" || true
test_state=$(docker inspect --format '{{.State.Status}}' "$test_container")
if [ "$test_state" != "exited" ]; then
    echo "Test container did not finish" >&2
    exit 1
fi
test_result=$(docker inspect --format '{{.State.ExitCode}}' "$test_container")
docker cp "$test_container:/tmp/lr7-tests.xml" "$report"
if [ "$test_result" = 0 ] && [ -f schema/current.sql ]; then
    schema_file="reports/lr8-test-schema.sql"
    docker exec "$db_container" pg_dump -U lr7 -d lr7 -sOx -n public > "$schema_file"
    test -s "$schema_file"
    schema_sha=$(sed '/^--/d; /^\\restrict /d; /^\\unrestrict /d; /^$/d' "$schema_file" | sha256sum | cut -d ' ' -f 1)
    printf 'TEST database schema SHA-256: %s\n' "$schema_sha"
    printf "##teamcity[setParameter name='env.LR8_TEST_SCHEMA_SHA' value='%s']\n" "$schema_sha"
fi
exit "$test_result"
