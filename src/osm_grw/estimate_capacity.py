"""Stage 7: convert polygons to capacity and write the per-quarter outputs."""

from __future__ import annotations

import geopandas as gpd
import pandas as pd

from . import capacity
from . import config as cfgmod
from .utils import ensure_dir


def run(ctx) -> dict:
    cfg, run_dir, log = ctx.cfg, ctx.run_dir, ctx.log
    vectors_dir = run_dir / "vectors"
    tile_files = sorted(
        path
        for path in vectors_dir.glob("crop_*.geojson")
        if "osm" not in path.name.lower() and path.name != "india_grw.geojson"
    )
    if not tile_files:
        raise RuntimeError(f"No tile GeoJSON files found in {vectors_dir}")

    # GRW keys the density to the first year a farm is detected, which it
    # treats as construction year. OSM-GRW does not track first detection, so
    # the quarter year is used as a proxy. If per-feature construction years
    # become available, apply factor_for_year per feature.
    quarter_tuple = getattr(ctx, "quarter_tuple", None)
    year = quarter_tuple[0] if quarter_tuple else int(str(ctx.quarter)[:4])
    mw_per_km2 = capacity.factor_for_year(year, cfg)
    minimum_area = cfgmod.get(cfg, "capacity.min_area_m2", 10000)

    log.info("Reading %d tile vector files", len(tile_files))
    log.info("Capacity factor: %g MW/km2 for %s (quarter-year proxy)", mw_per_km2, year)
    frames = []
    for path in tile_files:
        gdf = gpd.read_file(path)
        if gdf.empty:
            continue
        if gdf.crs != "EPSG:3857":
            gdf = gdf.to_crs("EPSG:3857")
        gdf["indiv_area"] = gdf.geometry.area
        gdf = gdf[gdf["indiv_area"] >= minimum_area]
        if not gdf.empty:
            gdf["source_file"] = path.name
            frames.append(gdf)

    if not frames:
        raise RuntimeError("No polygons met the minimum area threshold")

    combined = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs="EPSG:3857")
    merged_path = vectors_dir / "india_grw.geojson"
    combined.to_crs("EPSG:4326").to_file(merged_path, driver="GeoJSON")
    log.info("Merged polygons written to %s", merged_path)

    unified = combined.dissolve()
    clusters = unified.explode(index_parts=False).reset_index(drop=True)
    clusters["area_sq_km"] = clusters.geometry.area / 1e6
    clusters["capacity_mw"] = clusters["area_sq_km"] * mw_per_km2
    clusters["capacity_gw"] = clusters["capacity_mw"] / 1000
    clusters["temp_id"] = clusters.index

    joined = gpd.sjoin(
        clusters,
        combined[["geometry", "source_file"]],
        how="left",
        predicate="intersects",
    )
    source_column = "source_file_right" if "source_file_right" in joined.columns else "source_file"
    mapping = joined.groupby("temp_id")[source_column].apply(
        lambda values: ", ".join(values.dropna().unique())
    )
    clusters["vector_file"] = clusters["temp_id"].map(mapping)

    india = gpd.read_file(cfgmod.root_path(cfg, "paths.data_dir") / "india.geojson")
    if india.crs != "EPSG:4326":
        india = india.to_crs("EPSG:4326")
    state_column = next(
        (
            column
            for column in ["STNAME", "stname", "STATE", "state", "NAME_1", "name_1"]
            if column in india.columns
        ),
        None,
    )

    centroids = clusters.copy()
    centroids.geometry = centroids.geometry.centroid
    centroids = centroids.to_crs("EPSG:4326")
    join_columns = ["geometry"] + ([state_column] if state_column else [])
    with_state = gpd.sjoin(
        centroids, india[join_columns], how="left", predicate="intersects"
    )

    state_map = {}
    for row in with_state.itertuples():
        state = getattr(row, state_column) if state_column and hasattr(row, state_column) else "Unknown"
        state_map.setdefault(row.Index, state)

    records = []
    for idx, row in clusters.iterrows():
        centroid = centroids.loc[idx].geometry
        records.append(
            {
                "cluster_id": idx + 1,
                "state": state_map.get(idx, "Unknown"),
                "area_sq_km": row.area_sq_km,
                "capacity_gw": row.capacity_gw,
                "latitude": centroid.y,
                "longitude": centroid.x,
                "vector_file": row.vector_file,
            }
        )

    results_dir = ensure_dir(run_dir / "results")
    summary_path = results_dir / "india_solar_summary.csv"
    pd.DataFrame(records).to_csv(summary_path, index=False)

    cluster_gdf = clusters.copy()
    cluster_gdf["cluster_id"] = cluster_gdf.index + 1
    cluster_gdf["state"] = cluster_gdf.index.map(state_map).fillna("Unknown")
    cluster_gdf["latitude"] = centroids.geometry.y
    cluster_gdf["longitude"] = centroids.geometry.x
    cluster_gdf = cluster_gdf[
        [
            "cluster_id",
            "state",
            "area_sq_km",
            "capacity_gw",
            "latitude",
            "longitude",
            "vector_file",
            "geometry",
        ]
    ]
    cluster_path = vectors_dir / "india_solar_clusters.geojson"
    cluster_gdf.to_crs("EPSG:4326").to_file(cluster_path, driver="GeoJSON")
    log.info("Cluster polygons written to %s", cluster_path)

    total_area = sum(record["area_sq_km"] for record in records)
    total_gw = sum(record["capacity_gw"] for record in records)
    log.info(
        "Capacity: %.3f GW over %.2f sq km (%d clusters) -> %s",
        total_gw,
        total_area,
        len(records),
        summary_path,
    )
    return {
        "clusters": len(records),
        "area_sq_km": round(total_area, 4),
        "total_gw": round(total_gw, 4),
        "mw_per_km2": mw_per_km2,
        "summary": str(summary_path),
        "merged": str(merged_path),
        "clusters_path": str(cluster_path),
    }
