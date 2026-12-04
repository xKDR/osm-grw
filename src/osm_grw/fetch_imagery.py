"""Stage 3: download PlanetScope quarterly quads that touch OSM solar polygons."""

from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import geopandas as gpd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.vrt import WarpedVRT
from shapely.geometry import shape

from . import config as cfgmod
from .utils import ensure_dir

TARGET_CRS = "EPSG:3857"
BLOCK_SIZE = 4096


def _format_raster(in_path, date_str: str, chunk_name: str, out_dir):
    """Standardise a quad to block-size multiples for the inference model."""
    out_path = os.path.join(out_dir, f"india_{date_str}_{chunk_name}.tiff")
    with rasterio.open(in_path) as src:
        with WarpedVRT(src, crs=TARGET_CRS, resampling=Resampling.bilinear) as vrt:
            width = (vrt.width // BLOCK_SIZE) * BLOCK_SIZE
            height = (vrt.height // BLOCK_SIZE) * BLOCK_SIZE
            if width == 0 or height == 0:
                width, height = vrt.width, vrt.height
            profile = vrt.profile.copy()
            profile.update(
                {
                    "driver": "GTiff",
                    "count": vrt.count,
                    "height": height,
                    "width": width,
                    "crs": TARGET_CRS,
                    "tiled": True,
                    "compress": "deflate",
                }
            )
            data = vrt.read(
                range(1, vrt.count + 1),
                window=rasterio.windows.Window(0, 0, width, height),
            )
            with rasterio.open(out_path, "w", **profile) as dst:
                dst.write(data)
    return out_path


def _download(url: str, destination, session, timeout: int, attempts: int = 3) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with session.get(url, stream=True, timeout=timeout) as response:
                response.raise_for_status()
                with open(destination, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=65536):
                        handle.write(chunk)
            if os.path.getsize(destination) == 0:
                raise IOError("empty download")
            return
        except (requests.RequestException, IOError):
            if os.path.exists(destination):
                os.remove(destination)
            if attempt == attempts:
                raise
            time.sleep(2**attempt)


def _quad_geometry(quad: dict):
    if quad.get("geometry"):
        return shape(quad["geometry"])
    if "bbox" in quad:
        west, south, east, north = quad["bbox"]
        return shape(
            {
                "type": "Polygon",
                "coordinates": [
                    [(west, south), (east, south), (east, north), (west, north), (west, south)]
                ],
            }
        )
    return None


def _quad_intersects_osm(quad, osm_gdf) -> bool:
    geometry = _quad_geometry(quad)
    if geometry is None:
        return False
    candidate = gpd.GeoSeries([geometry], crs="EPSG:4326").to_crs(TARGET_CRS).iloc[0]
    return bool(osm_gdf.intersects(candidate).any())


def _process_quad(quad, session, acquisition, out_dir, osm_gdf, timeout, log):
    quad_id = quad["id"]
    output = os.path.join(out_dir, f"india_{acquisition}_quad_{quad_id}.tiff")
    if os.path.exists(output):
        return "skipped"

    geometry = _quad_geometry(quad)
    if geometry is None:
        return "skipped"
    candidate = gpd.GeoDataFrame(geometry=[geometry], crs="EPSG:4326").to_crs(TARGET_CRS)
    if gpd.sjoin(candidate, osm_gdf, predicate="intersects").empty:
        return "skipped"

    download_url = quad.get("_links", {}).get("download")
    if not download_url:
        return "skipped"

    tmp = os.path.join(out_dir, f"tmp_{quad_id}.tif")
    try:
        _download(download_url, tmp, session, timeout)
        _format_raster(tmp, acquisition, f"quad_{quad_id}", out_dir)
        return "downloaded"
    except Exception as exc:  # noqa: BLE001 - report and continue with other quads
        log.warning("Quad %s failed: %s", quad_id, exc)
        return "failed"
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _list_quads(session, cfg, mosaic_id: str, bounds) -> list[dict]:
    url = f"{cfgmod.get(cfg, 'planet.basemaps_url')}/{mosaic_id}/quads"
    params = {"bbox": ",".join(f"{value:.6f}" for value in bounds), "_page_size": 100}
    timeout = cfgmod.get(cfg, "planet.request_timeout", 60)
    quads: list[dict] = []
    while url:
        response = session.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        quads.extend(payload.get("items", []))
        url = payload.get("_links", {}).get("_next")
        params = None
    return quads


def run(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    api_key = os.environ.get("PLANET_API_KEY")
    if not api_key:
        raise RuntimeError("PLANET_API_KEY is not set")

    snapshot = ctx.state.stage("resolve")
    mosaic = snapshot.get("mosaic") or {}
    if not mosaic.get("id"):
        raise RuntimeError("Resolve stage did not record a Planet mosaic")

    osm_path = run_dir / "osm" / "india_osm_solar.geojson"
    if not osm_path.exists():
        raise RuntimeError(f"OSM stage output missing: {osm_path}")
    osm_gdf = gpd.read_file(osm_path).to_crs(TARGET_CRS)

    boundary = gpd.read_file(cfgmod.root_path(cfg, "paths.data_dir") / "india.geojson")
    bounds = boundary.to_crs("EPSG:4326").total_bounds

    out_dir = ensure_dir(run_dir / "imagery")
    timeout = cfgmod.get(cfg, "planet.request_timeout", 60)
    acquisition = mosaic["quarter"]

    session = requests.Session()
    session.auth = (api_key, "")
    try:
        quads = _list_quads(session, cfg, mosaic["id"], bounds)
        log.info("Mosaic %s lists %d quads over India", mosaic["id"], len(quads))
        candidates = [quad for quad in quads if _quad_intersects_osm(quad, osm_gdf)]
        intersecting = len(candidates)
        max_quads = int(cfgmod.get(cfg, "planet.max_quads", 0) or 0)
        if max_quads:
            candidates = candidates[:max_quads]
        log.info(
            "Mosaic %s: %d quads intersect OSM solar polygons; downloading %d",
            mosaic["id"],
            intersecting,
            len(candidates),
        )
        counts = {"downloaded": 0, "skipped": 0, "failed": 0}
        workers = cfgmod.get(cfg, "planet.max_workers", 4)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                pool.submit(
                    _process_quad, quad, session, acquisition, str(out_dir), osm_gdf, timeout, log
                )
                for quad in candidates
            ]
            for future in as_completed(futures):
                counts[future.result()] += 1
    finally:
        session.close()

    log.info(
        "Imagery: downloaded=%d skipped=%d failed=%d",
        counts["downloaded"],
        counts["skipped"],
        counts["failed"],
    )
    counts["total_quads"] = len(candidates)
    counts["intersecting_quads"] = intersecting
    counts["acquisition"] = acquisition
    return counts
