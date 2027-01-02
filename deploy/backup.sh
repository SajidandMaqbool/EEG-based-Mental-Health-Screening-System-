#!/bin/bash
# Daily database backup to S3 (NFR-54). Installed as a cron job by setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose exec -T db pg_dump -U mindpulse -Fc mindpulse |
  docker compose exec -T backend python -m backend.storage
