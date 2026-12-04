# OSM-GRW solar capacity estimate: 2026q3

| Measure | Value |
|---|---|
| Large-scale solar (satellite) | 130.748 GW |
| Clusters | 4425 |
| Merged vector features | 4560 |

Provenance:

- OSM snapshot: https://download.geofabrik.de/asia/india-260901.osm.pbf
- Planet mosaic: PlanetScope quarterly basemap, 2026 Q3
- Model: Global Renewables Watch solar_model.ckpt (v1.1)
- Config: 50% crop padding, 68.69 MW/km2, 10,000 m2 minimum area
- Run date: 2026-12-03

The estimate covers utility-scale projects visible in OpenStreetMap. Rooftop
solar and small-scale installations are out of scope, and the method cannot
establish whether a detected plant is connected to the grid.

Imagery © Planet Labs PBC, processed by XKDR Forum. PlanetScope imagery remains
subject to Planet's Terms of Use (https://www.planet.com/terms-of-use/). The
published files contain derived vector data only and no PlanetScope source
imagery.

## Links

- Paper: https://www.xkdr.org/paper/measurement-of-renewable-energy-capacity-in-india
- Blog: https://blog.theleapjournal.org/2026/12/how-much-renewable-energy-capacity-does.html

## Reproduce

```bash
osm-grw run --quarter 2026q3
```

See `docs/methodology.md` for the method and `docs/data_dictionary.md` for
field definitions.
