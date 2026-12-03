# OSM-GRW: measuring India's utility-scale solar capacity

A reproducible pipeline that measures utility-scale solar capacity in India by
combining OpenStreetMap project footprints with quarterly PlanetScope imagery
and Microsoft's Global Renewables Watch (GRW) segmentation model. It extends
the published GRW series, which stops at 2024 Q2, to the latest quarter.

For September 2026 the pipeline estimates **130.7 GW of large-scale solar**.
Adding CEA's 32.6 GW rooftop series gives **163.3 GW** in total, against
171.1 GW reported by CEA and 129.0 GW in the CMIE Capex database.

- Paper: [Measurement of renewable energy capacity in India](https://www.xkdr.org/paper/measurement-of-renewable-energy-capacity-in-india), XKDR Working Paper 45.
- Blog: [How much renewable energy capacity does India have?](https://blog.theleapjournal.org/2026/12/how-much-renewable-energy-capacity-does.html)

This repository covers the satellite leg only. It does not ingest CEA or CMIE
series, and it does not estimate wind capacity.

## How it works

1. Resolve the latest complete quarter, its PlanetScope quarterly basemap and a
   dated OSM extract.
2. Extract solar polygons from OSM.
3. Download only the PlanetScope quads that touch those polygons.
4. Pad each footprint by 50% and crop a 4096 x 4096 tile.
5. Run the GRW solar model on each crop, which screens out most false positives
   that a continent-wide run would produce.
6. Polygonize detections, merge them, and convert area to capacity at
   68.69 MW/km2.
7. Validate the result, then publish the CSV, GeoJSON, report and checksums.

The 50% padding and 68.69 MW/km2 are the values used for the published
September 2026 estimate. The paper text describes a 30% buffer; see
[Caveats](#caveats).

## Quickstart

Requirements: Linux, Python 3.10 to 3.12, conda or pixi, `osmium-tool`, a
Planet API key with Basemaps access, and about 150 GB of free disk. A full
quarter needs roughly 50 GB of imagery and about 16 hours of inference on 32
threads and 128 GB of RAM.

```bash
git clone https://github.com/xkdr/osm-grw.git
cd osm-grw

make setup                       # environment, package, model weights
export PLANET_API_KEY=...        # the only required secret

make dry-run                     # resolves quarter, mosaic, OSM snapshot
make run                         # latest complete quarter, end to end
```

A specific quarter:

```bash
make run QUARTER=2026q3
```

The first run downloads the OSM extract and imagery. A failed run resumes from
the last completed stage; use `--force` to rerun everything.

## Automation

`osm-grw run --quarter latest` (the default) picks the most recent quarter that
has ended, then checks that Planet has published a basemap for it. If not, the
command exits with status 3 and does nothing, so a weekly cron job is cheap.

Install the timer on the server:

```bash
sudo cp deploy/osm-grw.service deploy/osm-grw.timer /etc/systemd/system/
# edit WorkingDirectory and the path in the service first
sudo systemctl daemon-reload
sudo systemctl enable --now osm-grw.timer
```

Each run writes `runs/<quarter>/state.json`, `manifest.json` and `report.json`.
Published output lands in `outputs/<quarter>/`, and `outputs/latest` is a
symlink to the newest quarter.

The one manual input is the CEA rooftop series. Satellite imagery cannot see
rooftop solar, so `capacity.rooftop_gw` (default 32.6 GW for 2026 Q3) must be
updated from the CEA monthly release before each run, or passed as
`--rooftop-gw`. Set it to 0 to report large-scale capacity only.

## Outputs

`outputs/<quarter>/` contains:

| File | Contents |
|---|---|
| `india_solar_summary.csv` | One row per detected cluster: state, area, capacity, centroid, source tile |
| `india_grw.geojson` | Merged detected polygons with area and source file |
| `report.md` | Headline numbers and provenance |
| `checksums.txt` | SHA-256 of the released files |

`outputs/timeseries.csv` accumulates one row per published quarter.

## Repository layout

```
src/osm_grw/        pipeline modules and CLI
config/             defaults; override with --config
data/               state boundaries (inputs)
docs/               method, data dictionary, reproduction notes
outputs/            published quarterly results
runs/               per-quarter state and intermediates (gitignored)
vendor/             upstream GRW checkout, models and code (heavy files gitignored)
deploy/             systemd service and timer
scripts/            setup and cron wrappers
```

## Caveats

- OSM coverage limits recall. A plant with no OSM polygon is not detected.
- Satellite imagery shows that panels exist, not that they are connected to
  the grid.
- The CEA rooftop adjustment is external and must be updated each quarter.
- The paper reports a 30% buffer while the code that produced the published
  figure uses 50%. This release keeps 50% so that `2026q3` reproduces 163.3 GW.
  Both values are configurable in `config/defaults.yml`.
- `capacity.mw_per_km2` is 68.69. An earlier prototype used 65.9; that value is
  not used here.
- Planet basemaps lag the quarter end by several weeks. The tool reports this
  rather than guessing.

## Data and licensing

Code is MIT licensed. Data under `data/` and `outputs/` is CC BY 4.0. See
`LICENSE` and `DATA-LICENSE`. OSM data is ODbL; Planet imagery keeps Planet's
terms; the GRW model is MIT.

## Citation

```bibtex
@software{osmgrw2026,
  title  = {OSM-GRW: measuring utility-scale solar capacity in India},
  author = {Hande, Rounak and Narain, Utkarsh and Shah, Ajay},
  year   = {2026},
  version = {1.0.0},
  url    = {https://github.com/xkdr/osm-grw}
}
```

See `CITATION.cff` for the paper and blog references.
