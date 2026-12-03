"""Stage 8: sanity gates before anything is published."""

from __future__ import annotations

import csv
import json
import time

from . import config as cfgmod
from .utils import write_json


def _read_summary(path):
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            rows.append(row)
    return rows


def _feature_count(path) -> int:
    with path.open("r", encoding="utf-8") as handle:
        return len(json.load(handle).get("features", []))


def collect(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    quarter = ctx.quarter
    checks = []

    def check(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})

    summary_path = run_dir / "results" / "india_solar_summary.csv"
    merged_path = run_dir / "vectors" / "india_grw.geojson"
    osm_path = run_dir / "osm" / "india_osm_solar.geojson"

    summary_rows = _read_summary(summary_path) if summary_path.exists() else []
    total_gw = sum(float(row["capacity_gw"]) for row in summary_rows)
    rooftop = float(cfgmod.get(cfg, "capacity.rooftop_gw", 0) or 0)
    total_with_rooftop = total_gw + rooftop

    check("summary_exists", summary_path.exists(), str(summary_path))
    check("summary_non_empty", len(summary_rows) > 0, f"{len(summary_rows)} clusters")
    check("capacity_positive", total_gw > 0, f"{total_gw:.3f} GW large-scale")

    merged_features = _feature_count(merged_path) if merged_path.exists() else 0
    check("merged_exists", merged_path.exists(), str(merged_path))
    check("merged_non_empty", merged_features > 0, f"{merged_features} features")

    osm_features = 0
    if osm_path.exists():
        osm_features = _feature_count(osm_path)
    minimum = cfgmod.get(cfg, "validation.min_osm_features", 100)
    check("osm_features", osm_features >= minimum, f"{osm_features} >= {minimum}")

    imagery = ctx.state.stage("imagery")
    if imagery:
        failed = imagery.get("failed", 0)
        total = max(imagery.get("total_quads", 0), 1)
        check("imagery_failures", failed / total < 0.05, f"{failed}/{total} quads failed")

    inference = ctx.state.stage("inference")
    if inference:
        check(
            "inference_complete",
            inference.get("predictions", 0) >= inference.get("new", 0),
            f"{inference.get('predictions', 0)} predictions",
        )

    reference_quarter = cfgmod.get(cfg, "validation.reference_quarter")
    if reference_quarter and quarter == reference_quarter:
        expected = cfgmod.get(cfg, "validation.reference_total_gw")
        reference_rooftop = cfgmod.get(cfg, "validation.reference_rooftop_gw", rooftop)
        tolerance = cfgmod.get(cfg, "validation.reference_tolerance_pct", 2.0)
        measured = total_gw + reference_rooftop
        delta = abs(measured - expected) / expected * 100 if expected else 100
        check(
            "published_quarter_reference",
            delta <= tolerance,
            f"measured {measured:.3f} GW vs {expected} GW (+/-{tolerance}%)",
        )

    passed = all(item["passed"] for item in checks)
    report = {
        "quarter": quarter,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "passed": passed,
        "total_gw_large_scale": round(total_gw, 4),
        "rooftop_gw": rooftop,
        "total_gw_with_rooftop": round(total_with_rooftop, 4),
        "clusters": len(summary_rows),
        "merged_features": merged_features,
        "osm_features": osm_features,
        "checks": checks,
    }
    write_json(run_dir / "report.json", report)
    log.info("Validation %s", "passed" if passed else "FAILED")
    for item in checks:
        log.info("  %s: %s (%s)", item["name"], "ok" if item["passed"] else "fail", item["detail"])
    return report


def run(ctx) -> dict:
    report = collect(ctx)
    if not report["passed"] and not ctx.skip_checks:
        raise RuntimeError(
            "Validation gates failed. Inspect runs/"
            f"{ctx.quarter}/report.json, then rerun with --skip-checks to override."
        )
    return report
