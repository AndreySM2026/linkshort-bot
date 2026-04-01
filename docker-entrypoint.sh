#!/bin/sh
set -e
cd /app
export PYTHONPATH=/app
alembic upgrade head
exec "$@"
