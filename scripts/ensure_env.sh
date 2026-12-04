#!/usr/bin/env bash
# Ensure the project environment, osmium, model weights and boundary exist.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ENV_NAME="${OSM_GRW_ENV:-osm-grw}"
NEED_SETUP=0

if [ ! -x ".pixi/envs/default/bin/python" ]; then
  if ! command -v conda >/dev/null 2>&1; then
    NEED_SETUP=1
  elif ! conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
    NEED_SETUP=1
  fi
fi

if [ "$NEED_SETUP" -eq 0 ]; then
  if ! bash scripts/with_env.sh osmium --version >/dev/null 2>&1; then
    NEED_SETUP=1
  fi
fi

if [ ! -f "vendor/global-renewables-watch/models/solar_model.ckpt" ]; then
  NEED_SETUP=1
fi

if [ ! -f "data/india.geojson" ]; then
  echo "error: data/india.geojson is missing" >&2
  exit 1
fi

if [ "$NEED_SETUP" -eq 1 ]; then
  echo "==> Project environment or model weights missing; running setup"
  bash scripts/setup.sh
fi

echo "==> Environment: ${ENV_NAME}"
