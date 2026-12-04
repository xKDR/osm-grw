#!/usr/bin/env bash
# Cron entry point. Runs the latest complete quarter and exits 3 harmlessly
# when the Planet basemap for that quarter has not been published yet.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p runs

{
  echo "===== $(date -Is) starting latest-quarter run ====="
  set +e
  bash scripts/with_env.sh python -m osm_grw.cli run --quarter latest
  code=$?
  set -e
  echo "===== $(date -Is) finished with exit $code ====="
  exit $code
} >> runs/cron.log 2>&1