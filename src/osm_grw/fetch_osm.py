"""Stage 2: download an OSM extract and extract Indian solar polygons."""

from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path

import geopandas as gpd
import pandas as pd

from . import config as cfgmod
from .utils import ensure_dir, run_cmd


def _download(url: str, destination: Path, log) -> None:
    if destination.exists() and destination.stat().st_size > 1000:
        log.info("Reusing OSM extract at %s", destination)
        return
    ensure_dir(destination.parent)
    log.info("Downloading OSM extract from %s", url)
    tmp = destination.with_suffix(destination.suffix + ".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(destination)
    log.info("Saved %s (%s)", destination, _human(destination.stat().st_size))


def _human(size: int) -> str:
    return f"{size / (1024**3):.2f} GB" if size > 1024**3 else f"{size / (1024**2):.1f} MB"


def run(ctx) -> dict:
    cfg, run_dir, log, state = ctx.cfg, ctx.run_dir, ctx.log, ctx.state
    snapshot = state.stage("resolve").get("pbf") or {}
    url = snapshot.get("url")
    if not url:
        raise RuntimeError("Resolve stage did not record an OSM snapshot URL")

    input_dir = ensure_dir(run_dir / "input")
    osm_dir = ensure_dir(run_dir / "osm")
    work_dir = ensure_dir(run_dir / "osm_work")
    pbf_path = input_dir / (snapshot.get("label", "snapshot") + ".osm.pbf")
    if snapshot.get("fallback"):
        pbf_path = input_dir / "india-latest.osm.pbf"

    _download(url, pbf_path, log)

    boundary_path = cfgmod.root_path(cfg, "paths.data_dir") / "india.geojson"
    india = gpd.read_file(boundary_path)
    india["geometry"] = india.geometry.make_valid()
    india = india[india.geometry.is_valid & ~india.geometry.is_empty]
    if india.crs is None:
        india = india.set_crs("EPSG:4326")
    try:
        india_union = india.union_all()
    except AttributeError:  # geopandas < 0.14
        india_union = india.unary_union
    boundary = india_union.buffer(cfgmod.get(cfg, "osm.boundary_buffer_deg", 0.02))

    filtered = work_dir / "filtered.pbf"
    tags = cfgmod.get(cfg, "osm.tags", [])
    run_cmd(["osmium", "tags-filter", pbf_path, *tags, "-o", filtered, "--overwrite"], log=log)
    if not filtered.exists() or filtered.stat().st_size < 100:
        raise RuntimeError("Tag filtering produced no solar or power features")

    exported = work_dir / "export.geojson"
    run_cmd(
        ["osmium", "export", "--geometry-types=polygon", filtered, "-o", exported, "--overwrite"],
        log=log,
    )

    gdf = gpd.read_file(exported)
    if gdf.empty:
        raise RuntimeError("osmium export produced no polygons")

    mask_solar = pd.Series(False, index=gdf.index)
    mask_wind = pd.Series(False, index=gdf.index)
    for column in gdf.columns:
        if column in ("geometry", "id", "@id"):
            continue
        values = gdf[column].astype(str).str.lower()
        mask_solar |= values.str.contains("solar|photovoltaic", na=False)
        mask_wind |= values.str.contains("wind", na=False)
    gdf = gdf[mask_solar & ~mask_wind]
    gdf = gdf[gdf.geometry.type.isin(["Polygon", "MultiPolygon"])]
    gdf["geometry"] = gdf.geometry.make_valid()
    gdf = gdf[gdf.geometry.is_valid & ~gdf.geometry.is_empty]
    if gdf.empty:
        raise RuntimeError("No valid solar polygons remained after filtering")

    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    else:
        gdf = gdf.to_crs("EPSG:4326")
    gdf = gdf[gdf.intersects(boundary)]

    id_column = "@id" if "@id" in gdf.columns else ("id" if "id" in gdf.columns else None)
    if id_column:
        gdf = gdf.drop_duplicates(subset=[id_column])

    gdf = gdf.reset_index(drop=True).to_crs("EPSG:3857")
    output = osm_dir / "india_osm_solar.geojson"
    gdf.to_file(output, driver="GeoJSON")

    shutil.rmtree(work_dir, ignore_errors=True)
    log.info("Wrote %d solar polygons to %s", len(gdf), output)
    return {"features": int(len(gdf)), "path": str(output), "pbf": str(pbf_path)}
