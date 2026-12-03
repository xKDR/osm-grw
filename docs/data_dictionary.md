# Data dictionary

## `outputs/<quarter>/india_solar_summary.csv`

One row per detected and deduplicated cluster.

| Column | Type | Meaning |
|---|---|---|
| `cluster_id` | integer | Sequential identifier within the quarter |
| `state` | string | Indian state or union territory from the boundary join |
| `area_sq_km` | float | Projected footprint area of the cluster |
| `capacity_gw` | float | `area_sq_km * 68.69 / 1000` |
| `latitude` | float | Centroid latitude, EPSG:4326 |
| `longitude` | float | Centroid longitude, EPSG:4326 |
| `vector_file` | string | Source per-crop vector file(s), comma separated |

This file covers large-scale solar only. It does not include rooftop solar.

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
| `total_gw_large_scale` | Satellite estimate before rooftop |
| `rooftop_gw` | CEA adjustment used for the run |
| `total_gw_with_rooftop` | Sum of the two |
| `clusters` | Number of clusters in the summary |
| `run_date` | Publication date |
| `pbf` | OSM extract URL |
| `mosaic` | Planet basemap name |
| `config_hash` | First 12 characters of the config hash |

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
count, large-scale capacity, rooftop adjustment and the rooftop-adjusted total.
