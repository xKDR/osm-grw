# Archived scripts

These files are kept for provenance, not for use. They duplicate parts of the
pipeline or depend on files that are not in this repository.

| File | Status |
|---|---|
| `india_osm_area.py` | Earlier OSM extraction that used `india-latest.osm.pbf` and a grid of osmium extracts. Superseded by `src/osm_grw/fetch_osm.py`. |
| `area_osm.py` | Capacity estimate from raw OSM areas at 65.9 MW/km2. Superseded by the GRW inference path and the year-specific factors (68.69 MW/km2 from 2022). |
| `combine_vec.py` | Merged crop vectors. Superseded by `src/osm_grw/estimate_capacity.py`. |
| `grw.py` | Rajasthan plot with a hardcoded local path and a PNG output. Not part of the release. |
| `states.R` | State-level workbook join. Depends on `mnre_cmie_solar_cap.xlsx` and `gem.csv`, which are not part of this repository. |
| `planet_scope_test.py`, `planet_scope_test2.py` | One-off Planet API diagnostics. |

The paper and blog source files live outside this repository at
`../osm_grw_paper_and_blog/` and are linked from the README.
