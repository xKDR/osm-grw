#!/usr/bin/env bash
# Thin wrapper so the pipeline can be launched the same way everywhere.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
exec bash scripts/with_env.sh python -m osm_grw.cli run "$@"