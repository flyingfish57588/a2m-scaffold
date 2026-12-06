#!/usr/bin/env bash
# Run the full local gate, including isolated PostgreSQL integration tests.
#
# This is the pre-push gate. CI repeats the same checks, but CI must not be used
# as the first place a failure is discovered.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

IMAGE="${LOCAL_POSTGRES_IMAGE:-postgres:17.9-alpine}"
CONTAINER="a2m-local-postgres-$$"
DATABASE_URL=""

cleanup() {
  if [[ -n "$CONTAINER" ]]; then
    docker rm -f "$CONTAINER" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

if ! command -v docker >/dev/null 2>&1; then
  printf '[ERROR] docker is required for the local PostgreSQL integration gate.\n' >&2
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  printf '[ERROR] docker daemon is not available.\n' >&2
  exit 2
fi

printf '\n== Start isolated PostgreSQL (%s) ==\n' "$IMAGE"
docker run -d --rm --name "$CONTAINER" \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=postgres \
  -p 127.0.0.1::5432 \
  --health-cmd "pg_isready -U postgres" \
  --health-interval 1s \
  --health-timeout 3s \
  --health-retries 30 \
  "$IMAGE" >/dev/null

for _ in $(seq 1 90); do
  STATUS="$(docker inspect -f '{{.State.Health.Status}}' "$CONTAINER" 2>/dev/null || true)"
  if [[ "$STATUS" == "healthy" ]]; then
    break
  fi
  sleep 1
done
STATUS="$(docker inspect -f '{{.State.Health.Status}}' "$CONTAINER" 2>/dev/null || true)"
if [[ "$STATUS" != "healthy" ]]; then
  printf '[ERROR] PostgreSQL container did not become healthy (status=%s).\n' "$STATUS" >&2
  docker logs "$CONTAINER" >&2 || true
  exit 1
fi

PORT="$(docker port "$CONTAINER" 5432/tcp | awk -F: 'NR == 1 {print $NF}')"
if [[ -z "$PORT" ]]; then
  printf '[ERROR] cannot determine the mapped PostgreSQL port.\n' >&2
  exit 1
fi
DATABASE_URL="postgres://postgres:postgres@127.0.0.1:${PORT}/postgres"
printf 'PostgreSQL ready on 127.0.0.1:%s\n' "$PORT"

printf '\n== Repository quality gates (scripts/quality/check_all.sh) ==\n'
bash scripts/quality/check_all.sh

printf '\n== Isolated PostgreSQL integration tests ==\n'
TEST_DATABASE_URL="$DATABASE_URL" \
  cargo test --locked -p foundation-postgres --features integration-tests

printf '\n[PASS] Local quality and PostgreSQL integration gates completed.\n'
