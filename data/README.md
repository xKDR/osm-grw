# Input data

## `india.geojson`

State and union-territory boundaries for India, used to clip OSM features and
to assign clusters to states.

- 37 polygon features
- CRS: EPSG:4326
- Key properties: `STNAME`, `STNAME_SH`, `STCODE11`, `State_LGD`
- Geometry is simplified (`MaxSimpTol` = 300)

The file came from the project's working folder. Its original upstream source
was not recorded there. Before redistributing it, verify the source and licence.
The LGD identifiers suggest a Government of India boundary layer, but that is
not confirmed.

## `grw_mw_cap.csv`

Published GRW quarterly solar and wind capacity, in MW. Columns: `Date`,
`Solar`, `Wind`, `Total`. The `Solar` column is in MW; divide by 1000 for GW.
The file covers `2017-10` to `2024-04`.

## Capacity factors

The pipeline converts detected panel area to capacity with a year-specific
multiplication factor in MW per km². These are multiplication factors applied to
area, not capacity utilisation factors or plant load factors.

| Year | Factor (MW/km²) |
|---|---|
| 2018 | 51.5 |
| 2019 | 55.8 |
| 2020 | 60.09 |
| 2021 | 64.4 |
| 2022 | 68.69 |
| 2023 | 68.69 |
| 2024 | 68.69 |

Years before 2019 use 51.5 MW/km²; years after 2024 use 68.69 MW/km². The table
is from the [Global Renewables Watch FAQ](https://www.globalrenewableswatch.org/faq),
which treats the first year a farm is detected as its construction year.
OSM-GRW uses the quarter year as a proxy because it does not track first
detection. The schedule is stored in `config/defaults.yml` under
`capacity.year_factors`.

## What is downloaded at run time

| Input | Source |
|---|---|
| OSM extract | Geofabrik, `asia/india-YYMMDD.osm.pbf` |
| PlanetScope imagery | Planet Basemaps API |
| GRW solar model | `microsoft/global-renewables-watch` release v1.1 |

## Attribution

PlanetScope imagery is © Planet Labs PBC and remains subject to
[Planet's Terms of Use](https://www.planet.com/terms-of-use/). The published
outputs are derived vector data and contain no PlanetScope source imagery.
Required attribution:

> Imagery © Planet Labs PBC, processed by XKDR Forum.
