# Methodology

This note describes the satellite leg of *Measurement of renewable energy
capacity in India* (XKDR Working Paper 45). It is the method the code in this
repository implements.

## Why a hybrid approach

The paper needed a large-scale solar series that extends past the published GRW
end point in 2024 Q2. The Global Renewables Watch (GRW) dataset applies a
segmentation model to satellite imagery and converts detected panel area to
capacity. Its first-stage model has high recall and low precision: run over a
whole country, it labels dark surfaces such as rivers as solar panels.
Microsoft released the model but not the
[second-stage support vector machine](https://arxiv.org/abs/2503.14860) that
removes those false positives.

OSM-GRW supplies the missing filter with a spatial prior from OpenStreetMap. We
only look where OSM says there is a solar project. This raises precision at the
cost of recall: a project absent from OSM is missed.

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
capacity_mw = area_sq_km * factor_for_year
capacity_gw = capacity_mw / 1000
```

`factor_for_year` is the nameplate density for the calendar year of the
quarter, in MW per km²:

| Year | Factor (MW/km²) |
|---|---|
| 2018 | 51.5 |
| 2019 | 55.8 |
| 2020 | 60.09 |
| 2021 | 64.4 |
| 2022 | 68.69 |
| 2023 | 68.69 |
| 2024 | 68.69 |

These are multiplication factors applied to detected panel area. They are not
capacity utilisation factors or plant load factors. Years before 2019 use
51.5 MW/km², and years after 2024 use 68.69 MW/km²; a 2026 quarter therefore
uses 68.69 MW/km².

The table and the linear interpolation come from the
[Global Renewables Watch FAQ](https://www.globalrenewableswatch.org/faq). The
FAQ scales from 30 MW/km² in 2013 to 69 MW/km² in 2022, about 4.33 MW/km² per
year, and assumes that the first year a solar farm is detected equals its
construction year. OSM-GRW does not track first detection, so it uses the
calendar year of the quarter as a proxy. For 2022 and later quarters this is
68.69 MW/km², the value used in the published release.

The arXiv paper's text reports 65.9 MW/km² for 2022–2024. The official FAQ
gives 68.69 MW/km², which this release uses to reproduce the published 130.7 GW
estimate. The schedule is stored in `capacity.year_factors` in
`config/defaults.yml`.

The dissolved cluster polygons are written to
`outputs/<quarter>/india_solar_clusters.geojson` and are the most convenient
file for analysis.

The satellite estimate covers large-scale projects only. Rooftop and
small-scale installations are outside the scope of this pipeline, and no
rooftop adjustment is applied.

## Calibration

The same procedure applied to December 2023 reproduces the published GRW
estimate within 1.7%. This is a replication check of the GRW method; it says
nothing about accuracy against metered installed capacity. `scripts/` and
`docs/reproducing.md` describe how to repeat it.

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

## References

- Robinson, C., Ortiz, A., Kim, A., Dodhia, R., Zolli, A., Nagaraju, S. K.,
  Oakleaf, J., Kiesecker, J., & Ferres, J. M. L. (2025). *Global Renewables
  Watch: A Temporal Dataset of Solar and Wind Energy Derived from Satellite
  Imagery*. arXiv:2503.14860. <https://arxiv.org/abs/2503.14860>
- Global Renewables Watch. *FAQ: How is solar and wind capacity measured?*
  <https://www.globalrenewableswatch.org/faq> (accessed 4 December 2026).
- Hande, R., Narain, U., & Shah, A. (2026). *Measurement of renewable energy
  capacity in India*. XKDR Working Paper 45.
  <https://www.xkdr.org/paper/measurement-of-renewable-energy-capacity-in-india>
