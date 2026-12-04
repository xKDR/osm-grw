#!/usr/bin/env bash
# Maintainer quarterly update: run, build site, release, commit and push.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

QUARTER_ARG="${1:-latest}"

make run QUARTER="$QUARTER_ARG"
make site QUARTER="$QUARTER_ARG" MAINTAINER=1

if [ -L outputs/latest ]; then
  QUARTER="$(readlink outputs/latest)"
else
  QUARTER="$(tail -n 1 outputs/timeseries.csv | cut -d, -f1)"
fi

if [ -z "$QUARTER" ]; then
  echo "error: could not resolve the published quarter" >&2
  exit 1
fi

make release QUARTER="$QUARTER" MAINTAINER=1

git add outputs website/data
if git diff --cached --quiet; then
  echo "==> No tracked changes to commit"
else
  git commit -m "data: publish ${QUARTER}"
fi
git push

echo "==> Published ${QUARTER}. GitHub Actions will render and deploy the site."
