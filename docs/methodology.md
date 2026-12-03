# Methodology

This note describes the satellite leg of *Measurement of renewable energy
capacity in India* (XKDR Working Paper 45). It is the method the code in this
repository implements.

## Why a hybrid approach

The Global Renewables Watch (GRW) dataset applies a segmentation model to
satellite imagery and converts detected panel area to capacity. Its first-stage
model has high recall and low precision: run over a whole country, it labels
dark surfaces such as rivers as solar panels. Microsoft's second-stage support
vector machine, which removes those false positives, was not released.

The OSM-GRW approach replaces the missing filter with a spatial prior from
OpenStreetMap. We only look where OSM says there is a solar project. This
raises precision at the cost of recall: a project absent from OSM is missed.

## Steps

### 1. Target quarter and inputs

The default target is the most recent quarter that has ended. A run resolves:

- a Planet quarterly basemap whose acquisition window lies inside the quarter;
- a Geofabrik OSM extract from the last month start of the quarter, falling
  back to `india-latest.osm.pbf` when the dated file is unavailable.

Both choices are recorded in `runs/<quarter>/manifest.json`.

### 2. OSM solar polygons

From the OSM extract we keep features tagged with any of:

```
power=plant, power=generator, plant:source=solar,
generator:source=solar, generator:method=photovoltaic,
generator:type=solar_photovoltaic_panel
```

We drop features that also mention wind, keep polygons and multipolygons,
repair invalid geometry, deduplicate by OSM id, and clip to India with a 0.02
degree buffer.

### 3. Imagery

We list PlanetScope quads intersecting India, keep those that intersect an OSM
polygon, and download them as quarterly basemap tiles. Each tile is
reprojected to EPSG:3857 and trimmed to a multiple of 4096 pixels.

### 4. Cropping

For each OSM footprint we compute its bounding box and pad it by 50% of its
width and height, with a floor of 750 m on each side. The padding allows for
phased construction between the OSM snapshot and the imagery. Each crop is
padded to 4096 x 4096 and written as a compressed GeoTIFF.

The paper describes a 30% buffer. The pipeline that produced the published
September 2026 number uses 50%; this release keeps 50% for reproducibility.

### 5. Inference

We run the original GRW solar checkpoint (`models/solar_model.ckpt`) on each
crop. Because the model only ever sees candidate project sites, its low
precision has limited room to hurt. Inference is the expensive step: roughly 16
hours on 32 threads and 128 GB of RAM for a full quarter.

### 6. Polygonization and deduplication

Prediction rasters are polygonized at the native resolution with a minimum area
of 10,000 m2, matching the GRW detection threshold. Polygons from adjacent
crops can overlap, so all detections are dissolved before clustering.

### 7. Capacity

```
area_sq_km  = projected_area_m2 / 1e6
capacity_mw = area_sq_km * 68.69
capacity_gw = capacity_mw / 1000
```

68.69 MW/km2 is the GRW nameplate density for fixed-tilt solar from 2022
onwards (Robinson et al., 2025). The paper's footnote gives the full schedule:
51.5 MW/km2 before 2019, rising by 4.33 MW/km2 per year to a cap of 68.69.

The satellite estimate covers large-scale projects only. Rooftop and
small-scale installations are outside the scope of this pipeline, and no
rooftop adjustment is applied.

## Calibration

The same procedure applied to December 2023 reproduces the published GRW
estimate within 1.7%. This checks replication of the GRW method, not accuracy
against metered installed capacity. `scripts/` and `docs/reproducing.md`
describe how to repeat it.

## Validation

Before publishing, the pipeline checks that:

- OSM features, crops, predictions and vector polygons are non-empty;
- fewer than 5% of Planet quads failed;
- the merged capacity is positive;
- for `2026q3`, the large-scale total is within 2% of 130.7 GW.

A failed gate stops publication. `--skip-checks` overrides it and the report
records that validation was overridden.

## Limitations

- Recall depends on OSM coverage and tagging quality.
- Capacity is inferred from panel area, not from nameplate data.
- Imagery cannot establish grid connection.
- Rooftop and small-scale installations are not observed.
- The model is trained on imagery similar to the PlanetScope quarterly
  basemaps; other sensors are out of scope.
