# Data dictionary

## `outputs/<quarter>/india_solar_summary.csv`

One row per detected and deduplicated cluster.

| Column | Type | Meaning |
|---|---|---|
| `cluster_id` | integer | Sequential identifier within the quarter |
| `state` | string | Indian state or union territory from the boundary join |
| `area_sq_km` | float | Projected footprint area of the cluster |
| `capacity_gw` | float | `area_sq_km * year_factor / 1000` (see [Capacity factors](#capacity-factors)) |
| `latitude` | float | Centroid latitude, EPSG:4326 |
| `longitude` | float | Centroid longitude, EPSG:4326 |
| `vector_file` | string | Source per-crop vector file(s), comma separated |

This file covers large-scale solar only. It does not include rooftop solar.

## `outputs/<quarter>/india_solar_clusters.geojson`

Dissolved cluster polygons with capacity. This is the most convenient file for
analysis.

| Property | Meaning |
|---|---|
| `cluster_id` | Sequential identifier, matching the summary CSV |
| `state` | State or union territory from the boundary join |
| `area_sq_km` | Projected cluster area |
| `capacity_gw` | `area_sq_km * year_factor / 1000` |
| `latitude`, `longitude` | Cluster centroid, EPSG:4326 |

Geometry is EPSG:4326.

## Capacity factors

Capacity is detected panel area multiplied by a year-specific nameplate
density. These are multiplication factors, not capacity utilisation factors or
plant load factors.

| Year | Factor (MW/km²) |
|---|---|
| 2018 | 51.5 |
| 2019 | 55.8 |
| 2020 | 60.09 |
| 2021 | 64.4 |
| 2022 | 68.69 |
| 2023 | 68.69 |
| 2024 | 68.69 |

The pipeline picks the factor for the calendar year of the quarter. Years
before 2019 use 51.5 MW/km²; years after 2024 use 68.69 MW/km². The schedule is
stored in `config/defaults.yml` under `capacity.year_factors`.

The table is from the [Global Renewables Watch FAQ](https://www.globalrenewableswatch.org/faq),
which treats the first year a farm is detected as its construction year.
OSM-GRW does not track first detection, so it uses the quarter year as a proxy.
For 2022 and later quarters the factor is 68.69 MW/km².

## `outputs/<quarter>/india_grw.geojson`

Merged detection polygons before dissolving.

| Property | Meaning |
|---|---|
| `filename` | Upstream prediction tile that produced the polygon |
| `area` | Raster polygon area in square metres |
| `indiv_area` | Area of the individual polygon before merging |
| `source_file` | Per-crop GeoJSON that contributed the polygon |

Geometry is EPSG:4326.

## `outputs/timeseries.csv`

Appended on every publish, one row per quarter.

| Column | Meaning |
|---|---|
| `quarter` | e.g. `2026q3` |
| `total_gw_large_scale` | Satellite estimate of large-scale solar |
| `clusters` | Number of clusters in the summary |
| `area_sq_km` | Total detected panel area |
| `run_date` | Publication date |
| `pbf` | OSM extract URL |
| `mosaic` | Planet basemap name |
| `config_hash` | First 12 characters of the config hash |
| `validation_passed` | Whether all validation gates passed |

## `runs/<quarter>/manifest.json`

| Key | Meaning |
|---|---|
| `quarter` | Run quarter |
| `resolved_at` | Timestamp of input resolution |
| `publication_date` | Date used for the run |
| `pbf` | Chosen OSM snapshot URL, label and fallback flag |
| `mosaic` | Planet basemap id, name and acquisition window |
| `config_hash` | Hash of the merged configuration |
| `version` | Package version |

## `runs/<quarter>/report.json`

Validation output. Contains pass/fail per check, cluster counts, OSM feature
count and the large-scale capacity total.
