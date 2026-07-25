#!/bin/sh
# Railway volumes are mounted root-owned. Ensure cache + DB paths exist before
# the app imports settings (which mkdir the FastF1/response cache dirs).
set -eu

CACHE_ROOT="${LAPLINE_CACHE_DIR:-/data}"
DB_PATH="${LAPLINE_DATABASE_PATH:-/data/lapline.db}"

mkdir -p "$CACHE_ROOT/fastf1" "$CACHE_ROOT/responses" "$(dirname "$DB_PATH")"

exec "$@"
