"""Stage 4: crop downloaded imagery to the OSM project footprints."""

from __future__ import annotations

import os

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.mask import mask
from shapely.geometry import box

from . import config as cfgmod
from .utils import ensure_dir


def run(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    osm_path = run_dir / "osm" / "india_osm_solar.geojson"
    if not osm_path.exists():
        raise RuntimeError(f"OSM stage output missing: {osm_path}")

    target_size = cfgmod.get(cfg, "crop.target_size", 4096)
    padding = cfgmod.get(cfg, "crop.padding_percent", 0.50)
    min_padding = cfgmod.get(cfg, "crop.min_padding_m", 750)
    max_crops = int(cfgmod.get(cfg, "crop.max_crops", 0) or 0)

    osm_gdf = gpd.read_file(osm_path)
    if osm_gdf.crs is None:
        osm_gdf = osm_gdf.set_crs("EPSG:3857")
    elif osm_gdf.crs != "EPSG:3857":
        osm_gdf = osm_gdf.to_crs("EPSG:3857")

    boxes = []
    for geometry in osm_gdf.geometry:
        minx, miny, maxx, maxy = geometry.bounds
        pad_x = max((maxx - minx) * padding, min_padding)
        pad_y = max((maxy - miny) * padding, min_padding)
        boxes.append(box(minx - pad_x, miny - pad_y, maxx + pad_x, maxy + pad_y))
    buffered = gpd.GeoSeries(boxes, crs="EPSG:3857")

    input_dir = run_dir / "imagery"
    crop_dir = ensure_dir(run_dir / "crops")
    tifs = sorted(path for path in input_dir.iterdir() if path.suffix.lower() in (".tif", ".tiff"))
    if not tifs:
        raise RuntimeError(f"No imagery found in {input_dir}")

    written = 0
    for tif in tifs:
        if max_crops and written >= max_crops:
            break
        output = crop_dir / f"crop_{tif.name}"
        if output.exists():
            written += 1
            continue
        with rasterio.open(tif) as src:
            try:
                out_image, out_transform = mask(src, buffered, crop=True)
            except ValueError:
                continue
            if out_image.sum() == 0:
                continue
            _, height, width = out_image.shape
            pad_h = max(0, target_size - height)
            pad_w = max(0, target_size - width)
            if pad_h or pad_w:
                out_image = np.pad(
                    out_image, ((0, 0), (0, pad_h), (0, pad_w)), mode="constant"
                )
            meta = src.meta.copy()
            meta.update(
                {
                    "driver": "GTiff",
                    "count": out_image.shape[0],
                    "height": target_size,
                    "width": target_size,
                    "transform": out_transform,
                    "crs": src.crs,
                    "compress": "lzw",
                    "tiled": True,
                    "blockxsize": 256,
                    "blockysize": 256,
                    "dtype": src.dtypes[0],
                }
            )
            with rasterio.open(output, "w", **meta) as dst:
                dst.write(out_image.astype(src.dtypes[0]))
        written += 1

    log.info("Wrote %d crops to %s", written, crop_dir)
    return {"crops": written, "imagery": len(tifs)}
