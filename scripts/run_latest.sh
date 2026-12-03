#!/usr/bin/env bash
# Cron entry point. Runs the latest complete quarter and exits 3 harmlessly
# when the Planet basemap for that quarter has not been published yet.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p runs
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

{
  echo "===== $(date -Is) starting latest-quarter run ====="
  "${PYTHON_BIN:-python}" -m osm_grw.cli run --quarter latest
  code=$?
  echo "===== $(date -Is) finished with exit $code ====="
  exit $code
} >> runs/cron.log 2>&1
