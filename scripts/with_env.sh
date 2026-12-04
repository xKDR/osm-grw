#!/usr/bin/env bash
# Run a command inside the project environment, loading .env first.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export OSM_GRW_ROOT="$ROOT"
ENV_NAME="${OSM_GRW_ENV:-osm-grw}"

if [ -n "${PYTHON_BIN:-}" ]; then
  exec "$PYTHON_BIN" "$@"
fi

if [ -x ".pixi/envs/default/bin/python" ]; then
  if [ "${1:-}" = "python" ]; then
    shift
    exec .pixi/envs/default/bin/python "$@"
  fi
  exec ".pixi/envs/default/bin/$1" "${@:2}"
fi

if command -v conda >/dev/null 2>&1; then
  if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
    exec conda run --no-capture-output -n "$ENV_NAME" "$@"
  fi
fi

exec "$@"
