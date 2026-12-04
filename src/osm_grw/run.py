"""Pipeline orchestrator: resolve inputs, run stages, validate and publish."""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from . import config as cfgmod
from . import publish, resolve, validate
from .utils import (
    RunState,
    disk_free_gb,
    ensure_dir,
    get_logger,
    human_gb,
    sha256_file,
    write_json,
)

MIN_PYTHON = (3, 10)
REQUIRED_PACKAGES = ("geopandas", "rasterio", "shapely", "pandas", "fiona", "requests", "yaml")


@dataclass
class Context:
    cfg: dict
    quarter: str
    run_dir: Path
    state: RunState
    log: object
    skip_checks: bool = False


STAGES = [
    ("osm", "osm_grw.fetch_osm"),
    ("imagery", "osm_grw.fetch_imagery"),
    ("crops", "osm_grw.make_crops"),
    ("inference", "osm_grw.run_inference"),
]


def _session(cfg):
    import requests

    session = requests.Session()
    key = os.environ.get("PLANET_API_KEY")
    if key:
        session.auth = (key, "")
    return session


def _check_python(cfg) -> None:
    if sys.version_info < MIN_PYTHON:
        raise RuntimeError(f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ is required")
    maximum = cfgmod.get(cfg, "preflight.python_max_minor", 13)
    if sys.version_info.minor >= maximum:
        raise RuntimeError(
            f"Upstream torchgeo requires Python < 3.{maximum}; found {sys.version.split()[0]}"
        )


def _check_dependencies() -> None:
    missing = [name for name in REQUIRED_PACKAGES if importlib.util.find_spec(name) is None]
    if missing:
        raise RuntimeError(
            "Missing Python packages: "
            + ", ".join(missing)
            + ". Run `make setup` or activate the project environment."
        )


def preflight(ctx: Context) -> None:
    cfg, log = ctx.cfg, ctx.log
    _check_python(cfg)
    _check_dependencies()

    if not shutil.which("osmium"):
        raise RuntimeError("osmium-tool is not on PATH; run `make setup`")
    if not os.environ.get("PLANET_API_KEY"):
        raise RuntimeError("PLANET_API_KEY is not set")

    upstream = cfgmod.root_path(cfg, "paths.upstream_dir")
    model = upstream / cfgmod.get(cfg, "inference.model_relative_path")
    boundary = cfgmod.root_path(cfg, "paths.data_dir") / "india.geojson"
    if not model.exists():
        raise RuntimeError(f"Model checkpoint missing: {model}; run `make setup`")
    if not boundary.exists():
        raise RuntimeError(f"State boundary missing: {boundary}")

    minimum = cfgmod.get(cfg, "preflight.min_free_gb", 150)
    free = disk_free_gb(ctx.run_dir)
    log.info("Free disk: %s (need %s)", human_gb(free), human_gb(minimum))
    if free < minimum:
        raise RuntimeError(
            f"Not enough free disk: {human_gb(free)} available, {human_gb(minimum)} required"
        )


def _resolve(ctx: Context) -> dict:
    session = _session(ctx.cfg)
    try:
        mosaic = resolve.discover_mosaic(session, ctx.cfg, ctx.quarter_tuple, log=ctx.log)
        pbf = resolve.resolve_pbf(ctx.cfg, ctx.quarter_tuple, session=session, log=ctx.log)
    finally:
        session.close()
    model_path = cfgmod.root_path(ctx.cfg, "paths.upstream_dir") / cfgmod.get(
        ctx.cfg, "inference.model_relative_path"
    )
    model = {"path": str(model_path)}
    if model_path.exists():
        model["sha256"] = sha256_file(model_path)

    payload = {
        "quarter": ctx.quarter,
        "resolved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "publication_date": time.strftime("%Y-%m-%d"),
        "mosaic": mosaic,
        "pbf": pbf,
        "model": model,
        "config_hash": ctx.cfg.get("_hash"),
        "version": _version(),
    }
    write_json(ctx.run_dir / "manifest.json", payload)
    ctx.state.mark("resolve", **payload)
    return payload


def _version() -> str:
    from . import __version__

    return __version__


def _polygonize(ctx: Context) -> dict:
    predictions = ctx.run_dir / "predictions"
    vectors = ensure_dir(ctx.run_dir / "vectors")
    cfg = ctx.cfg
    command = [
        sys.executable,
        "-m",
        "osm_grw.polygonize",
        "--input-dir",
        str(predictions),
        "--output-dir",
        str(vectors),
        "--min-area",
        str(cfgmod.get(cfg, "capacity.min_area_m2", 10000)),
        "--num-workers",
        str(cfgmod.get(cfg, "planet.max_workers", 4)),
        "--overwrite",
    ]
    env = os.environ.copy()
    root = cfgmod.repo_root()
    env["PYTHONPATH"] = str(root / "src") + os.pathsep + env.get("PYTHONPATH", "")
    ctx.log.info("Running polygonization")
    result = subprocess.run(command, cwd=str(root), env=env, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Polygonization failed:\n{result.stderr.strip()[-2000:]}")
    vectors_written = len(list(vectors.glob("*_solar.geojson")))
    if vectors_written == 0:
        raise RuntimeError("Polygonization produced no solar vectors")
    ctx.log.info("Polygonization wrote %d vector files", vectors_written)
    return {"vector_files": vectors_written}


def _load_manifest(ctx: Context) -> dict:
    path = ctx.run_dir / "manifest.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def run_pipeline(
    cfg: dict,
    quarter_arg: str | None = "latest",
    force: bool = False,
    dry_run: bool = False,
    skip_checks: bool = False,
    keep_intermediates: bool = False,
) -> dict:
    log = get_logger()

    year, qnum = resolve.resolve_quarter(quarter_arg)
    label = resolve.quarter_label(year, qnum)
    run_path = cfgmod.run_dir(cfg, label)

    if dry_run:
        log.info("Dry run for quarter %s", label)
        log.info("Run directory would be: %s", run_path)
        pbf = resolve.resolve_pbf(cfg, (year, qnum), log=log)
        log.info("OSM snapshot: %s", pbf["url"])
        if os.environ.get("PLANET_API_KEY"):
            session = _session(cfg)
            try:
                mosaic = resolve.discover_mosaic(session, cfg, (year, qnum), log=log)
                log.info("Planet mosaic: %s (%s)", mosaic["name"], mosaic["id"])
            finally:
                session.close()
        else:
            log.warning("PLANET_API_KEY not set; skipped Planet mosaic resolution")
        log.info("Stages: %s", ", ".join(name for name, _ in STAGES))
        return {"dry_run": True, "quarter": label}

    run_path = ensure_dir(run_path)
    state = RunState(run_path)
    ctx = Context(
        cfg=cfg,
        quarter=label,
        run_dir=run_path,
        state=state,
        log=log,
        skip_checks=skip_checks,
    )
    ctx.quarter_tuple = (year, qnum)

    preflight(ctx)

    if force or not state.is_done("resolve"):
        _resolve(ctx)
    else:
        log.info("Resuming: resolve already complete")

    for name, module_name in STAGES:
        if state.is_done(name) and not force:
            log.info("Skipping %s (already complete)", name)
            continue
        started = time.time()
        log.info("=== Stage: %s ===", name)
        try:
            module = importlib.import_module(module_name)
            result = module.run(ctx)
        except Exception as exc:
            state.mark(name, status="failed", error=str(exc))
            raise
        state.mark(name, duration_s=round(time.time() - started, 1), **(result or {}))
    if force or not state.is_done("polygonize"):
        started = time.time()
        log.info("=== Stage: polygonize ===")
        try:
            result = _polygonize(ctx)
        except Exception as exc:
            state.mark("polygonize", status="failed", error=str(exc))
            raise
        state.mark("polygonize", duration_s=round(time.time() - started, 1), **result)
    else:
        log.info("Skipping polygonize (already complete)")

    if force or not state.is_done("capacity"):
        started = time.time()
        log.info("=== Stage: capacity ===")
        try:
            module = importlib.import_module("osm_grw.estimate_capacity")
            result = module.run(ctx)
        except Exception as exc:
            state.mark("capacity", status="failed", error=str(exc))
            raise
        state.mark("capacity", duration_s=round(time.time() - started, 1), **(result or {}))
    else:
        log.info("Skipping capacity (already complete)")

    report = validate.run(ctx)
    state.mark("validate", passed=report["passed"])
    if force or not state.is_done("publish"):
        published = publish.run(ctx)
        state.mark("publish", **published)
    else:
        log.info("Skipping publish (already complete)")

    if not keep_intermediates:
        for name in ("imagery", "crops", "predictions"):
            shutil.rmtree(run_path / name, ignore_errors=True)
        log.info("Removed intermediate imagery, crops and predictions")

    log.info(
        "Done: %s = %.3f GW large-scale solar",
        label,
        report["total_gw_large_scale"],
    )
    return report


def status(cfg: dict) -> list[dict]:
    runs_dir = cfgmod.root_path(cfg, "paths.runs_dir")
    entries = []
    if not runs_dir.exists():
        return entries
    for path in sorted(runs_dir.iterdir()):
        state_path = path / "state.json"
        if not state_path.exists():
            continue
        state = json.loads(state_path.read_text(encoding="utf-8"))
        report_path = path / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
        stages = state.get("stages", {})
        entries.append(
            {
                "quarter": path.name,
                "stages": {name: entry.get("status") for name, entry in stages.items()},
                "total_gw_large_scale": report.get("total_gw_large_scale"),
                "passed": report.get("passed"),
            }
        )
    return entries
