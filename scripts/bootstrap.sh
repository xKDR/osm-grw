#!/usr/bin/env bash
# Idempotent bootstrap: API key, environment, model weights, boundary file.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

if [ -z "${PLANET_API_KEY:-}" ]; then
  if [ -t 0 ]; then
    printf 'Planet API key (Basemaps access): '
    read -rsp '' PLANET_API_KEY
    printf '\n'
    if [ -z "$PLANET_API_KEY" ]; then
      echo "error: no API key entered" >&2
      exit 1
    fi
    umask 077
    printf 'PLANET_API_KEY=%s\n' "$PLANET_API_KEY" > .env
    chmod 600 .env
    export PLANET_API_KEY
    echo "==> Saved Planet API key to .env (mode 600)"
  else
    echo "error: PLANET_API_KEY is not set." >&2
    echo "Run interactively, or export PLANET_API_KEY before running make." >&2
    exit 1
  fi
fi

bash scripts/ensure_env.sh

echo "==> Planet API key: found"
echo "==> Quarter: ${QUARTER:-latest}"
