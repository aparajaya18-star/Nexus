#!/usr/bin/env bash
set -eu
# Free Render services have no pre-deploy hook. Initialize once before workers start.
flask --app app init-db
exec gunicorn app:app --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 2 --timeout 90
