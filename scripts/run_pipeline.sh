#!/usr/bin/env bash
# Thin wrapper so the pipeline can be launched the same way everywhere.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
exec "${PYTHON_BIN:-python}" -m osm_grw.cli run "$@"
