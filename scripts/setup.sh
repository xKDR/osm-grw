#!/usr/bin/env bash
# One-command setup: environment, package, upstream models, API key.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

ENV_NAME="${OSM_GRW_ENV:-osm-grw}"
echo "==> Setting up OSM-GRW in $ROOT (env: $ENV_NAME)"

if command -v pixi >/dev/null 2>&1; then
  echo "==> Using pixi"
  pixi install
  PY=(pixi run python)
elif command -v conda >/dev/null 2>&1; then
  echo "==> Using conda"
  if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
    conda env update -f environment.yml -n "$ENV_NAME" --prune
  else
    conda env create -f environment.yml -n "$ENV_NAME"
  fi
  PY=(conda run --no-capture-output -n "$ENV_NAME" python)
else
  echo "error: neither pixi nor conda was found." >&2
  echo "Install pixi (https://pixi.sh) or conda, then rerun make setup." >&2
  exit 1
fi

echo "==> Installing the osm-grw package"
"${PY[@]}" -m pip install -e .

echo "==> Checking upstream GRW checkout"
UPSTREAM="vendor/global-renewables-watch"
if [ ! -f "$UPSTREAM/inference_solar.py" ]; then
  mkdir -p vendor
  git clone https://github.com/microsoft/global-renewables-watch.git "$UPSTREAM"
  git -C "$UPSTREAM" checkout dc7bd33
else
  echo "==> Using existing checkout at $UPSTREAM"
fi

echo "==> Checking upstream model files"
"${PY[@]}" - <<'PY'
import hashlib
from pathlib import Path

import requests

models = Path("vendor/global-renewables-watch/models")
models.mkdir(parents=True, exist_ok=True)

FILES = {
    "solar_model.ckpt": (
        "https://github.com/microsoft/global-renewables-watch/releases/download/v1.1/solar_model.ckpt",
        "ecd76801e02f2f5e6843b6c0d6b0274c25f22af6527a72dd5515f3ea32cd72d5",
    ),
    "wind_model.pth": (
        "https://github.com/microsoft/global-renewables-watch/releases/download/v1.1/wind_model.pth",
        None,
    ),
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


for name, (url, expected) in FILES.items():
    target = models / name
    if not target.exists():
        print(f"downloading {name}")
        tmp = target.with_suffix(target.suffix + ".part")
        for attempt in range(1, 4):
            try:
                with requests.get(
                    url, stream=True, timeout=120, allow_redirects=True
                ) as response:
                    response.raise_for_status()
                    with tmp.open("wb") as handle:
                        for chunk in response.iter_content(chunk_size=1 << 20):
                            if chunk:
                                handle.write(chunk)
                tmp.replace(target)
                break
            except Exception as exc:  # noqa: BLE001 - retry transient downloads
                if tmp.exists():
                    tmp.unlink()
                if attempt == 3:
                    raise
                print(f"retry {attempt}/3: {exc}")
    if expected:
        actual = sha256(target)
        if actual != expected:
            raise SystemExit(f"checksum mismatch for {name}: {actual}")
    print(f"ok {name}")
PY

echo "==> Checking state boundary"
if [ ! -f data/india.geojson ]; then
  echo "error: data/india.geojson is missing" >&2
  exit 1
fi

echo "==> Checking Planet API key"
if [ ! -f .env ]; then
  if [ -t 0 ]; then
    printf 'Planet API key (Basemaps access): '
    read -rsp '' PLANET_API_KEY
    printf '\n'
    if [ -n "$PLANET_API_KEY" ]; then
      umask 077
      printf 'PLANET_API_KEY=%s\n' "$PLANET_API_KEY" > .env
      chmod 600 .env
      echo "==> Saved Planet API key to .env (mode 600)"
    fi
  else
    echo "==> No .env yet; export PLANET_API_KEY before running make"
  fi
fi

if [ ! -f .env.example ]; then
  cat > .env.example <<'ENV'
# Copy to .env and fill in. Never commit .env.
PLANET_API_KEY=your_planet_api_key

# Optional: absolute path to the Python interpreter of the project environment.
# PYTHON_BIN=/opt/conda/envs/osm-grw/bin/python
ENV
fi

echo
echo "Setup complete. Next:"
echo "  make dry-run"
echo "  make"
