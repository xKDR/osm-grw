#!/usr/bin/env bash
# Create or update a GitHub data release for one quarter.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

QUARTER_ARG="${1:-latest}"
if [ "$QUARTER_ARG" = "latest" ]; then
  if [ -L outputs/latest ]; then
    QUARTER="$(readlink outputs/latest)"
  else
    QUARTER="$(tail -n 1 outputs/timeseries.csv | cut -d, -f1)"
  fi
else
  QUARTER="$QUARTER_ARG"
fi

if [ -z "$QUARTER" ] || [ ! -d "outputs/$QUARTER" ]; then
  echo "error: no outputs found for quarter '$QUARTER'" >&2
  exit 1
fi

if ! command -v gh >/dev/null 2>&1; then
  echo "error: GitHub CLI (gh) is required for releases." >&2
  echo "Install it from https://cli.github.com/ and run 'gh auth login'." >&2
  exit 1
fi

if ! gh auth status >/dev/null 2>&1; then
  echo "error: gh is not authenticated. Run 'gh auth login'." >&2
  exit 1
fi

mkdir -p dist
ZIP="dist/osm-grw-${QUARTER}.zip"
rm -f "$ZIP" "$ZIP.sha256"
(
  cd outputs
  zip -qr "../$ZIP" "$QUARTER"
)
sha256sum "$ZIP" > "$ZIP.sha256"

ASSETS=("$ZIP" "$ZIP.sha256")
for name in india_grw.geojson india_solar_clusters.geojson india_solar_summary.csv report.md manifest.json checksums.txt; do
  if [ -f "outputs/$QUARTER/$name" ]; then
    ASSETS+=("outputs/$QUARTER/$name")
  fi
done

TAG="data-${QUARTER}"
TITLE="OSM-GRW data: ${QUARTER/q/ Q}"
NOTES="outputs/$QUARTER/report.md"

if gh release view "$TAG" >/dev/null 2>&1; then
  echo "==> Updating existing release $TAG"
  gh release upload "$TAG" "${ASSETS[@]}" --clobber
else
  echo "==> Creating release $TAG"
  gh release create "$TAG" "${ASSETS[@]}" --title "$TITLE" --notes-file "$NOTES"
fi

echo "==> Release: $TAG"
