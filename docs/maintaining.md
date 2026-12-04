# Maintaining the release and website

This note is for maintainers. The README documents the data pipeline only; the
website and release workflow are maintainer-only.

Maintainer targets are hidden from `make help` and refuse to run unless
`MAINTAINER=1` is set.

## Render the site

```bash
MAINTAINER=1 make site QUARTER=2026q3
```

This rebuilds `website/data/latest.json`, the simplified map preview and the
quarterly time series from `outputs/`, then renders the Quarto site to
`website/_site`.

The history chart combines the published GRW series from `data/grw_mw_cap.csv`
with the OSM-GRW point estimates in `src/osm_grw/history.py`. Published quarters
in `outputs/timeseries.csv` take precedence over the seed constants. The April
2026 point is 106.6 GW, not an interpolation.

## Publish a quarter

```bash
MAINTAINER=1 make quarterly QUARTER=2026q4
```

This runs the pipeline, builds the site, creates a GitHub Release tagged
`data-2026q4`, commits the small outputs and pushes. GitHub Actions then renders
and deploys Pages.

Full-resolution GeoJSON stays in the release. The repository keeps the summary
CSV, report, manifest, checksums and the small website data.

## GitHub Pages

Enable Pages once under **Settings → Pages → Source: GitHub Actions**. The
workflow in `.github/workflows/pages.yml` runs on changes to `website/**` or the
published outputs, downloads the exact cluster layer from the matching data
release, and deploys `website/_site`.
