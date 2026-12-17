#!/bin/sh
set -e
cd /app
alembic upgrade head
python -m app.seed
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir /app/app
