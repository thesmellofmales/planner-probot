#!/bin/bash
set -e

echo "=== Planner Pro Startup ==="
echo "DATABASE_URL: ${DATABASE_URL:+set}"
echo "BOT_TOKEN: ${BOT_TOKEN:+set}"
echo "EXCEL_FILE: ${EXCEL_FILE:-??????_????_2026.xlsx}"

if [ -z "$DATABASE_URL" ]; then
    echo "WARNING: DATABASE_URL not set — using SQLite fallback"
    export DATABASE_URL="sqlite:///data/planner.db"
    mkdir -p data
fi

if [ -z "$BOT_TOKEN" ]; then
    echo "ERROR: BOT_TOKEN is required"
    exit 1
fi

echo "Running database migrations..."
python -c "
from db.session import get_session, engine
from db.models import Base
Base.metadata.create_all(bind=engine)
print('Tables created:', list(Base.metadata.tables.keys()))
" 2>&1 || echo "DB init skipped (no PostgreSQL?)"

echo "Starting bot..."
exec python -m bot.bot
