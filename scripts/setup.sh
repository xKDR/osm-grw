#!/usr/bin/env bash
# One-command setup: environment, package, upstream models.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Setting up OSM-GRW in $ROOT"

if command -v pixi >/dev/null 2>&1; then
  echo "==> Using pixi"
  pixi install
  PY=(pixi run python)
elif command -v conda >/dev/null 2>&1; then
  echo "==> Using conda"
  if conda env list | awk '{print $1}' | grep -qx "osm-grw"; then
    conda env update -f environment.yml --prune
  else
    conda env create -f environment.yml
  fi
  PY=(conda run -n osm-grw python)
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
import os
import urllib.request
from pathlib import Path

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
        urllib.request.urlretrieve(url, tmp)
        tmp.replace(target)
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

if [ ! -f .env ]; then
  cat > .env.example <<'ENV'
# Copy to .env and fill in. Never commit .env.
PLANET_API_KEY=your_planet_api_key
ENV
  echo "==> Wrote .env.example; export PLANET_API_KEY or copy it to .env"
fi

echo
echo "Setup complete. Next:"
echo "  export PLANET_API_KEY=..."
echo "  make dry-run"
echo "  make run"
