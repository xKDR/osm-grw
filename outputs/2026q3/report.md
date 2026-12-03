# OSM-GRW solar capacity estimate: 2026q3

| Measure | Value |
|---|---|
| Large-scale solar (satellite) | 130.748 GW |
| CEA rooftop adjustment | 32.600 GW |
| Total solar capacity | 163.348 GW |
| Clusters | 4425 |
| Merged vector features | 4560 |

Provenance:

- OSM snapshot: https://download.geofabrik.de/asia/india-260901.osm.pbf
- Planet mosaic: PlanetScope quarterly basemap, 2026 Q3
- Model: Global Renewables Watch solar_model.ckpt (v1.1)
- Config: 50% crop padding, 68.69 MW/km2, 10,000 m2 minimum area
- Run date: 2026-12-03

The satellite estimate covers utility-scale projects visible in OpenStreetMap.
It excludes rooftop solar, so the CEA rooftop series is added separately. It
also cannot establish whether a detected plant is connected to the grid.

## Links

- Paper: https://www.xkdr.org/paper/measurement-of-renewable-energy-capacity-in-india
- Blog: https://blog.theleapjournal.org/2026/12/how-much-renewable-energy-capacity-does.html

## Reproduce

```bash
osm-grw run --quarter 2026q3 --rooftop-gw 32.6
```

See `docs/methodology.md` for the method and `docs/data_dictionary.md` for
field definitions.
