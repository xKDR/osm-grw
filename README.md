# OSM-GRW: measuring India's utility-scale solar capacity

A reproducible pipeline that measures utility-scale solar capacity in India by
combining OpenStreetMap project footprints with quarterly PlanetScope imagery
and Microsoft's Global Renewables Watch (GRW) segmentation model. The paper
needed a series that runs past the published GRW end point in 2024 Q2.
Microsoft released the first-stage model but not the second-stage filter that
removes false positives from a country-wide run, so OSM-GRW uses OpenStreetMap
footprints as the spatial prior instead.

For September 2026 the pipeline estimates **130.7 GW of large-scale solar**.
The paper adds CEA's 32.6 GW rooftop series when comparing with official
totals; this release reports the satellite-measured large-scale figure only.

- Paper: [Measurement of renewable energy capacity in India](https://www.xkdr.org/paper/measurement-of-renewable-energy-capacity-in-india), XKDR Working Paper 45.
- Upstream GRW paper: [Global Renewables Watch](https://arxiv.org/abs/2503.14860), arXiv:2503.14860.
- GRW FAQ: [How is solar and wind capacity measured?](https://www.globalrenewableswatch.org/faq)
- Blog: [How much renewable energy capacity does India have?](https://blog.theleapjournal.org/2026/12/how-much-renewable-energy-capacity-does.html)
- Data releases: [github.com/xkdr/osm-grw/releases](https://github.com/xkdr/osm-grw/releases)

This repository covers the satellite leg only. It does not ingest CEA or CMIE
series, adjust for rooftop solar, or estimate wind capacity.

## Quickstart

Requirements: Linux, Python 3.10 to 3.12, conda or pixi, `osmium-tool`, a
Planet API key with Basemaps access, and about 150 GB of free disk. A full
quarter needs roughly 50 GB of imagery and about 16 hours of inference on 32
threads and 128 GB of RAM.

```bash
git clone https://github.com/xkdr/osm-grw.git
cd osm-grw

make
```

On the first run `make` will:

1. prompt for the Planet API key and save it to `.env` with mode 600;
2. create the project environment and install the package;
3. clone the upstream GRW checkout and download the model weights;
4. resolve the latest complete quarter;
5. run the pipeline and publish the outputs.

A specific quarter:

```bash
make QUARTER=2026q3
```

A trial run on 10 Planet quads:

```bash
make TRIAL=1
```

A failed run resumes from the last completed stage. Use `FORCE=1` to rerun
everything.

## What it does

1. Resolve the latest complete quarter, its PlanetScope quarterly basemap and a
   dated OSM extract.
2. Extract solar polygons from OSM.
3. Download only the PlanetScope quads that touch those polygons.
4. Pad each footprint by 50% and crop a 4096 x 4096 tile.
5. Run the GRW solar model on each crop, which screens out most false positives
   that a continent-wide run would produce.
6. Polygonize detections, merge them, and convert area to capacity using the
   year-specific factor in the table below.
7. Validate the result, then publish the CSV, GeoJSON, report and checksums.

The 50% padding is the value used for the published September 2026 estimate.
The paper text describes a 30% buffer; see [Caveats](#caveats).

### Capacity factors

Detected panel area is converted to nameplate capacity with a year-specific
multiplication factor in MW per km²:

| Year | Factor (MW/km²) |
|---|---|
| 2018 | 51.5 |
| 2019 | 55.8 |
| 2020 | 60.09 |
| 2021 | 64.4 |
| 2022 | 68.69 |
| 2023 | 68.69 |
| 2024 | 68.69 |

These are multiplication factors applied to panel area, not capacity
utilisation factors or plant load factors. The pipeline selects the row for the
calendar year of the quarter. Years before 2019 use 51.5 MW/km²; years after
2024 use 68.69 MW/km², so the 2026 quarters use 68.69 MW/km².

The table is from the [Global Renewables Watch FAQ](https://www.globalrenewableswatch.org/faq).
The FAQ scales linearly from 30 MW/km² in 2013 to 69 MW/km² in 2022, about
4.33 MW/km² per year, and treats the first year a solar farm is detected as its
construction year. OSM-GRW does not track first detection, so it uses the
quarter's calendar year as a proxy.

The schedule lives in `config/defaults.yml` under `capacity.year_factors`. It is
used by the pipeline and the published report, and is documented in the data
dictionary. The historical GRW series is not recomputed; the factors apply to
the panel area measured in each OSM-GRW run.

## Outputs

`outputs/<quarter>/` contains:

| File | Contents |
|---|---|
| `india_solar_summary.csv` | One row per detected cluster: state, area, capacity, centroid, source tile |
| `india_solar_clusters.geojson` | Dissolved cluster polygons with capacity (release asset) |
| `india_grw.geojson` | Merged detected polygons (release asset) |
| `report.md` | Headline numbers and provenance |
| `manifest.json` | Resolved inputs, model checksum and config hash |
| `checksums.txt` | SHA-256 of the released files |

`outputs/timeseries.csv` accumulates one row per published quarter.

## Repository layout

```text
src/osm_grw/        pipeline modules and history
config/             defaults; trial config
data/               state boundaries and GRW history
docs/               method, data dictionary, reproduction notes
outputs/            published quarterly results (small files only)
runs/               per-quarter state and intermediates (gitignored)
vendor/             upstream GRW checkout and models (gitignored)
scripts/            setup and bootstrap wrappers
deploy/             optional systemd service and timer
```

## Caveats

- OSM coverage limits recall. A plant with no OSM polygon is not detected.
- Satellite imagery shows that panels exist, not that they are connected to
  the grid.
- Rooftop and small-scale installations are out of scope. The pipeline does not
  adjust for rooftop solar.
- The paper reports a 30% buffer while the code that produced the published
  figure uses 50%. This release keeps 50% so that `2026q3` reproduces 130.7 GW.
  Both values are configurable in `config/defaults.yml`.
- `capacity.year_factors` in `config/defaults.yml` is the authoritative
  schedule for converting panel area to capacity. It runs from 51.5 MW/km²
  before 2019 to 68.69 MW/km² from 2022 onwards. The [GRW FAQ](https://www.globalrenewableswatch.org/faq)
  gives this table and treats the first year a farm is detected as its
  construction year. The arXiv paper's text reports 65.9 MW/km² for 2022–2024;
  the FAQ gives 68.69 MW/km², which this release uses to reproduce the
  published 130.7 GW estimate. OSM-GRW uses the quarter year as a proxy because
  it does not track first detection.
- Planet basemaps lag the quarter end by several weeks. The tool exits with
  status 3 until the basemap appears.

## Data and licensing

Code is MIT licensed. Data under `data/` and `outputs/` is CC BY 4.0. See
`LICENSE` and `DATA-LICENSE`. OSM data is ODbL; Planet imagery keeps Planet's
terms; the GRW model is MIT.

PlanetScope imagery is © Planet Labs PBC and remains subject to
[Planet's Terms of Use](https://www.planet.com/terms-of-use/) and the
[Master Content License Agreement](https://www.planet.com/licensing-information/).
The published polygons are derived vector data and contain no PlanetScope source
imagery. Required attribution:

> Imagery © Planet Labs PBC, processed by XKDR Forum.

## Citation

```bibtex
@software{osmgrw2026,
  title  = {OSM-GRW: measuring utility-scale solar capacity in India},
  author = {Hande, Rounak and Narain, Utkarsh and Shah, Ajay},
  year   = {2026},
  version = {1.1.0},
  url    = {https://github.com/xkdr/osm-grw}
}
```

See `CITATION.cff` for the paper and blog references.