"""Stage 9: copy a validated run into outputs/ and update the time series."""

from __future__ import annotations

import csv
import json
import shutil
import time

from . import config as cfgmod
from .utils import ensure_dir, sha256_file


def _timeseries_upsert(path, row: dict) -> None:
    fieldnames = [
        "quarter",
        "total_gw_large_scale",
        "rooftop_gw",
        "total_gw_with_rooftop",
        "clusters",
        "run_date",
        "pbf",
        "mosaic",
        "config_hash",
    ]
    rows = []
    if path.exists():
        with path.open("r", encoding="utf-8") as handle:
            rows = [item for item in csv.DictReader(handle) if item["quarter"] != row["quarter"]]
    rows.append(row)
    rows.sort(key=lambda item: item["quarter"])
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _report_markdown(ctx, report: dict, manifest: dict) -> str:
    cfg = ctx.cfg
    title = cfgmod.get(cfg, "publish.report_title", "OSM-GRW solar capacity estimate")
    paper = cfgmod.get(cfg, "publish.paper_url")
    blog = cfgmod.get(cfg, "publish.blog_url")
    pbf = (manifest.get("pbf") or {}).get("url", "not recorded")
    mosaic = (manifest.get("mosaic") or {}).get("name", "not recorded")
    return f"""# {title}: {ctx.quarter}

| Measure | Value |
|---|---|
| Large-scale solar (satellite) | {report['total_gw_large_scale']:.3f} GW |
| CEA rooftop adjustment | {report['rooftop_gw']:.3f} GW |
| Total solar capacity | {report['total_gw_with_rooftop']:.3f} GW |
| Clusters | {report['clusters']} |
| Merged vector features | {report['merged_features']} |

Provenance:

- OSM snapshot: {pbf}
- Planet mosaic: {mosaic}
- Config hash: {manifest.get('config_hash', 'unknown')}
- Run date: {report['generated_at']}
- Validation: {'passed' if report['passed'] else 'overridden'}

The satellite estimate covers utility-scale projects visible in OpenStreetMap.
It excludes rooftop solar, so the CEA rooftop series is added separately. It
also cannot establish whether a detected plant is connected to the grid.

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
    summary_target = target / "india_solar_summary.csv"
    merged_target = target / "india_grw.geojson"
    shutil.copy2(summary_source, summary_target)
    shutil.copy2(merged_source, merged_target)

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
            "rooftop_gw": report["rooftop_gw"],
            "total_gw_with_rooftop": report["total_gw_with_rooftop"],
            "clusters": report["clusters"],
            "run_date": time.strftime("%Y-%m-%d"),
            "pbf": (manifest.get("pbf") or {}).get("url", ""),
            "mosaic": (manifest.get("mosaic") or {}).get("name", ""),
            "config_hash": manifest.get("config_hash", ""),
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
