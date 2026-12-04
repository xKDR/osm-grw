"""Stage 9: copy a validated run into outputs/ and update the time series."""

from __future__ import annotations

import csv
import json
import shutil
import time

from . import capacity
from . import config as cfgmod
from .utils import ensure_dir, sha256_file


def _timeseries_upsert(path, row: dict) -> None:
    fieldnames = [
        "quarter",
        "total_gw_large_scale",
        "clusters",
        "area_sq_km",
        "run_date",
        "pbf",
        "mosaic",
        "config_hash",
        "validation_passed",
    ]
    rows = []
    if path.exists():
        with path.open("r", encoding="utf-8") as handle:
            rows = [item for item in csv.DictReader(handle) if item.get("quarter") != row["quarter"]]
    rows.append(row)
    rows.sort(key=lambda item: item.get("quarter", ""))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _summary_area(path) -> float:
    if not path.exists():
        return 0.0
    with path.open("r", encoding="utf-8") as handle:
        return sum(float(row.get("area_sq_km") or 0) for row in csv.DictReader(handle))


def _report_markdown(ctx, report: dict, manifest: dict) -> str:
    cfg = ctx.cfg
    title = cfgmod.get(cfg, "publish.report_title", "OSM-GRW solar capacity estimate")
    paper = cfgmod.get(cfg, "publish.paper_url")
    blog = cfgmod.get(cfg, "publish.blog_url")
    pbf = (manifest.get("pbf") or {}).get("url", "not recorded")
    mosaic = (manifest.get("mosaic") or {}).get("name", "not recorded")
    model = manifest.get("model") or {}
    model_path = model.get("path", "not recorded")
    model_hash = model.get("sha256", "")
    padding = cfgmod.get(cfg, "crop.padding_percent")
    quarter_tuple = getattr(ctx, "quarter_tuple", None)
    year = quarter_tuple[0] if quarter_tuple else int(str(ctx.quarter)[:4])
    density = capacity.factor_for_year(year, cfg)
    minimum = cfgmod.get(cfg, "capacity.min_area_m2")
    validation = "passed" if report["passed"] else "overridden"
    return f"""# {title}: {ctx.quarter}

| Measure | Value |
|---|---|
| Large-scale solar (satellite) | {report['total_gw_large_scale']:.3f} GW |
| Clusters | {report['clusters']} |
| Merged vector features | {report['merged_features']} |

Provenance:

- OSM snapshot: {pbf}
- Planet mosaic: {mosaic}
- Model: {model_path}{f" (SHA-256 {model_hash[:16]}...)" if model_hash else ""}
- Config: {padding:.0%} crop padding, {density:g} MW/km2 capacity factor for {year}, {minimum:,} m2 minimum area
- Config hash: {manifest.get('config_hash', 'unknown')}
- Run date: {report['generated_at']}
- Validation: {validation}

Capacity is panel area multiplied by a year-specific nameplate density:
{capacity.SCHEDULE_TEXT}.
These are multiplication factors applied to detected panel area, not capacity
utilisation or plant load factors. Years before 2019 use 51.5 MW/km2 and years
after 2024 use 68.69 MW/km2, so this {year} quarter uses {density:g} MW/km2.

The table is from the Global Renewables Watch FAQ
(https://www.globalrenewableswatch.org/faq), which treats the first year a farm
is detected as its construction year. OSM-GRW does not track first detection,
so this report uses the quarter year as a proxy. The arXiv paper's text gives
65.9 MW/km2 for 2022-2024; the FAQ gives 68.69 MW/km2, which this release uses
to reproduce the published estimate.

The estimate covers utility-scale projects visible in OpenStreetMap. Rooftop
solar and small-scale installations are out of scope, and the method cannot
establish whether a detected plant is connected to the grid.

Imagery © Planet Labs PBC, processed by XKDR Forum. PlanetScope imagery remains
subject to Planet's Terms of Use (https://www.planet.com/terms-of-use/). The
published files contain derived vector data only and no PlanetScope source
imagery.

## Links

- Paper: {paper}
- Blog: {blog}

## Reproduce

```bash
osm-grw run --quarter {ctx.quarter}
```

See `docs/methodology.md` for the method and `docs/data_dictionary.md` for
field definitions.
"""


def run(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    report = json.loads((run_dir / "report.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

    outputs_dir = ensure_dir(cfgmod.root_path(cfg, "paths.outputs_dir"))
    target = ensure_dir(outputs_dir / ctx.quarter)

    summary_source = run_dir / "results" / "india_solar_summary.csv"
    merged_source = run_dir / "vectors" / "india_grw.geojson"
    clusters_source = run_dir / "vectors" / "india_solar_clusters.geojson"
    summary_target = target / "india_solar_summary.csv"
    merged_target = target / "india_grw.geojson"
    clusters_target = target / "india_solar_clusters.geojson"
    shutil.copy2(summary_source, summary_target)
    shutil.copy2(merged_source, merged_target)
    if clusters_source.exists():
        shutil.copy2(clusters_source, clusters_target)

    (target / "manifest.json").write_text(
        json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8"
    )
    (target / "report.md").write_text(_report_markdown(ctx, report, manifest), encoding="utf-8")

    checksums = []
    for path in sorted(target.iterdir()):
        if path.name == "checksums.txt" or not path.is_file():
            continue
        checksums.append(f"{sha256_file(path)}  {path.name}")
    (target / "checksums.txt").write_text("\n".join(checksums) + "\n", encoding="utf-8")

    _timeseries_upsert(
        outputs_dir / "timeseries.csv",
        {
            "quarter": ctx.quarter,
            "total_gw_large_scale": report["total_gw_large_scale"],
            "clusters": report["clusters"],
            "area_sq_km": round(_summary_area(summary_target), 4),
            "run_date": time.strftime("%Y-%m-%d"),
            "pbf": (manifest.get("pbf") or {}).get("url", ""),
            "mosaic": (manifest.get("mosaic") or {}).get("name", ""),
            "config_hash": manifest.get("config_hash", ""),
            "validation_passed": report.get("passed", False),
        },
    )

    latest = outputs_dir / "latest"
    if latest.is_symlink() or latest.is_file():
        latest.unlink()
    elif latest.is_dir():
        shutil.rmtree(latest)
    latest.symlink_to(ctx.quarter)

    log.info("Published %s to %s", ctx.quarter, target)
    return {"published": str(target), "timeseries": str(outputs_dir / "timeseries.csv")}
