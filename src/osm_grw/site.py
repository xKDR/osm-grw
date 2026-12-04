"""Build the small, static data files used by the Quarto website."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

from . import capacity
from . import config as cfgmod
from . import history, resolve
from .utils import ensure_dir, get_logger


def _latest_published_quarter(outputs_dir: Path) -> str | None:
    path = outputs_dir / "timeseries.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path)
    if frame.empty or "quarter" not in frame.columns:
        return None
    return str(frame["quarter"].dropna().max())


def _resolve_quarter(cfg: dict, quarter: str | None) -> str:
    outputs_dir = cfgmod.root_path(cfg, "paths.outputs_dir")
    if quarter and str(quarter).lower() != "latest":
        year, qnum = resolve.parse_quarter(quarter)
        return resolve.quarter_label(year, qnum)
    latest = _latest_published_quarter(outputs_dir)
    if latest:
        return latest
    year, qnum = resolve.resolve_quarter("latest")
    return resolve.quarter_label(year, qnum)


def _round_coords(value, decimals: int):
    if isinstance(value, (int, float)):
        return round(value, decimals)
    if isinstance(value, list):
        return [_round_coords(item, decimals) for item in value]
    if isinstance(value, dict):
        return {key: _round_coords(item, decimals) for key, item in value.items()}
    return value


def _write_geojson(frame: gpd.GeoDataFrame, path: Path, decimals: int) -> None:
    payload = json.loads(frame.to_json())
    payload = _round_coords(payload, decimals)
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


def _summary_frame(outputs_dir: Path, quarter: str) -> pd.DataFrame:
    path = outputs_dir / quarter / "india_solar_summary.csv"
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)


def _clusters_from_full(
    full_path: Path, summary: pd.DataFrame, mw_per_km2: float
) -> gpd.GeoDataFrame:
    """Dissolve merged detections and join them to the published summary."""
    frame = gpd.read_file(full_path)
    if frame.empty:
        return gpd.GeoDataFrame()
    if frame.crs is None:
        frame = frame.set_crs("EPSG:4326")
    frame = frame.to_crs("EPSG:3857")
    frame["geometry"] = frame.geometry.make_valid()
    frame = frame[frame.geometry.is_valid & ~frame.geometry.is_empty]
    clusters = frame.dissolve().explode(index_parts=False).reset_index(drop=True)
    clusters["computed_area_sq_km"] = clusters.geometry.area / 1e6
    clusters["computed_capacity_gw"] = clusters["computed_area_sq_km"] * mw_per_km2 / 1000
    clusters["cluster_index"] = clusters.index

    if not summary.empty:
        points = gpd.GeoDataFrame(
            summary.copy(),
            geometry=gpd.points_from_xy(summary["longitude"], summary["latitude"]),
            crs="EPSG:4326",
        ).to_crs("EPSG:3857")
        joined = gpd.sjoin(
            clusters[["cluster_index", "geometry"]],
            points[["cluster_id", "state", "area_sq_km", "capacity_gw", "geometry"]],
            how="left",
            predicate="intersects",
        )
        joined = joined.drop_duplicates(subset=["cluster_index"])
        lookup = joined.set_index("cluster_index")
        clusters["cluster_id"] = clusters["cluster_index"].map(lookup["cluster_id"])
        clusters["state"] = clusters["cluster_index"].map(lookup["state"])
        clusters["area_sq_km"] = clusters["cluster_index"].map(lookup["area_sq_km"])
        clusters["capacity_gw"] = clusters["cluster_index"].map(lookup["capacity_gw"])
    else:
        clusters["cluster_id"] = clusters["cluster_index"] + 1
        clusters["state"] = "Unknown"
        clusters["area_sq_km"] = clusters["computed_area_sq_km"]
        clusters["capacity_gw"] = clusters["computed_capacity_gw"]

    clusters["cluster_id"] = clusters["cluster_id"].fillna(clusters["cluster_index"] + 1).astype(int)
    clusters["state"] = clusters["state"].fillna("Unknown")
    clusters["area_sq_km"] = clusters["area_sq_km"].fillna(clusters["computed_area_sq_km"])
    clusters["capacity_gw"] = clusters["capacity_gw"].fillna(clusters["computed_capacity_gw"])
    centroids = clusters.geometry.centroid.to_crs("EPSG:4326")
    clusters["latitude"] = centroids.y
    clusters["longitude"] = centroids.x
    return clusters[
        [
            "cluster_id",
            "state",
            "area_sq_km",
            "capacity_gw",
            "latitude",
            "longitude",
            "geometry",
        ]
    ]


def _load_clusters(cfg: dict, outputs_dir: Path, quarter: str) -> gpd.GeoDataFrame:
    quarter_dir = outputs_dir / quarter
    summary = _summary_frame(outputs_dir, quarter)
    mw_per_km2 = capacity.factor_for_quarter(quarter, cfg)

    cluster_path = quarter_dir / "india_solar_clusters.geojson"
    if cluster_path.exists():
        frame = gpd.read_file(cluster_path)
        if frame.crs is None:
            frame = frame.set_crs("EPSG:4326")
        return frame

    full_path = quarter_dir / "india_grw.geojson"
    if full_path.exists():
        return _clusters_from_full(full_path, summary, mw_per_km2)

    return gpd.GeoDataFrame()


def _latest_payload(
    cfg: dict, outputs_dir: Path, quarter: str, summary: pd.DataFrame
) -> dict:
    timeseries_path = outputs_dir / "timeseries.csv"
    row = {}
    if timeseries_path.exists():
        frame = pd.read_csv(timeseries_path)
        match = frame[frame["quarter"] == quarter]
        if not match.empty:
            row = match.iloc[-1].to_dict()

    state_totals = []
    if not summary.empty:
        grouped = (
            summary.groupby("state", dropna=False)
            .agg(capacity_gw=("capacity_gw", "sum"), clusters=("cluster_id", "count"))
            .reset_index()
            .sort_values("capacity_gw", ascending=False)
        )
        state_totals = [
            {
                "state": str(item["state"]),
                "capacity_gw": round(float(item["capacity_gw"]), 4),
                "clusters": int(item["clusters"]),
            }
            for _, item in grouped.iterrows()
        ]

    top_n = int(cfgmod.get(cfg, "site.top_n", 20))
    top_clusters = []
    if not summary.empty:
        top = summary.sort_values("capacity_gw", ascending=False).head(top_n)
        top_clusters = [
            {
                "cluster_id": int(item["cluster_id"]),
                "state": str(item["state"]),
                "capacity_gw": round(float(item["capacity_gw"]), 4),
                "area_sq_km": round(float(item["area_sq_km"]), 4),
                "latitude": round(float(item["latitude"]), 5),
                "longitude": round(float(item["longitude"]), 5),
            }
            for _, item in top.iterrows()
        ]

    history_frame = history.load_history(cfgmod.repo_root())
    history_rows = [
        {
            "date": item["date"].strftime("%Y-%m-%d"),
            "quarter": item["quarter"],
            "gw": round(float(item["gw"]), 4),
            "series": item["series"],
            "note": item["note"],
        }
        for _, item in history_frame.iterrows()
    ]

    area = row.get("area_sq_km", 0)
    if pd.isna(area) or not area:
        area = summary["area_sq_km"].sum() if not summary.empty else 0
    validation = row.get("validation_passed", False)
    if isinstance(validation, str):
        validation = validation.strip().lower() == "true"

    return {
        "quarter": quarter,
        "total_gw_large_scale": round(float(row.get("total_gw_large_scale", 0) or 0), 4),
        "clusters": int(row.get("clusters", len(summary)) or 0),
        "area_sq_km": round(float(area), 4),
        "run_date": str(row.get("run_date", "")),
        "pbf": str(row.get("pbf", "")),
        "mosaic": str(row.get("mosaic", "")),
        "config_hash": str(row.get("config_hash", "")),
        "validation_passed": bool(validation),
        "state_totals": state_totals,
        "top_clusters": top_clusters,
        "history": history_rows,
    }


def build(cfg: dict, quarter: str | None = "latest") -> dict:
    log = get_logger()
    outputs_dir = cfgmod.root_path(cfg, "paths.outputs_dir")
    site_dir = ensure_dir(cfgmod.root_path(cfg, "site.output_dir"))
    quarter = _resolve_quarter(cfg, quarter)
    quarter_dir = outputs_dir / quarter
    if not quarter_dir.exists():
        raise RuntimeError(f"No published outputs for {quarter} at {quarter_dir}")

    summary = _summary_frame(outputs_dir, quarter)
    payload = _latest_payload(cfg, outputs_dir, quarter, summary)
    (site_dir / "latest.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    timeseries = outputs_dir / "timeseries.csv"
    if timeseries.exists():
        (site_dir / "timeseries.csv").write_text(
            timeseries.read_text(encoding="utf-8"), encoding="utf-8"
        )

    clusters = _load_clusters(cfg, outputs_dir, quarter)
    exact_path = site_dir / "solar_clusters.geojson"
    preview_path = site_dir / "solar_clusters_simplified.geojson"
    if not clusters.empty:
        decimals = int(cfgmod.get(cfg, "site.exact_decimals", 5))
        simplify_m = float(cfgmod.get(cfg, "site.simplify_m", 250))
        exact = clusters.to_crs("EPSG:4326")
        _write_geojson(exact, exact_path, decimals)
        preview = clusters.to_crs("EPSG:3857")
        preview["geometry"] = preview.geometry.simplify(simplify_m, preserve_topology=True)
        preview = preview[~preview.geometry.is_empty].to_crs("EPSG:4326")
        _write_geojson(preview, preview_path, decimals)
        log.info(
            "Wrote %d clusters to %s (exact %.1f MB, preview %.1f MB)",
            len(clusters),
            site_dir,
            exact_path.stat().st_size / 1e6,
            preview_path.stat().st_size / 1e6,
        )
    else:
        log.warning("No cluster polygons found for %s; map data not rebuilt", quarter)

    return {
        "quarter": quarter,
        "site_dir": str(site_dir),
        "latest": str(site_dir / "latest.json"),
        "exact": str(exact_path),
        "preview": str(preview_path),
    }
