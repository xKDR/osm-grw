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

## What is downloaded at run time

| Input | Source |
|---|---|
| OSM extract | Geofabrik, `asia/india-YYMMDD.osm.pbf` |
| PlanetScope imagery | Planet Basemaps API |
| GRW solar model | `microsoft/global-renewables-watch` release v1.1 |
