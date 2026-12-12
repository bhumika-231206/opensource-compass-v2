#!/bin/sh
set -eu
cd /srv/backend
python -m app.production
python -m alembic -c alembic.ini upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --no-access-log --no-proxy-headers
