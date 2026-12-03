import glob
import os
import subprocess
import sys

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

# ── Constants & Paths ───────────────────────────────────────────────────────
MW_PER_M2 = 0.0000659
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "global-renewables-watch", "vectors")

PBF_PATH = os.path.join(BASE_DIR, "india-latest.osm.pbf")
GRID_DIR = os.path.join(BASE_DIR, "osm_chunks_india")
INDIA_GEOJSON = os.path.join(BASE_DIR, "india.geojson")

MASTER_OSM_FILE = os.path.join(OUTPUT_DIR, "india_osm_solar.geojson")
SUMMARY_CSV_FILE = os.path.join(BASE_DIR, "india_osm_solar_summary.csv")


def extract_india_solar_polygons():
    print(
        "Processing local OSM data for the whole of India via polygon stream-export..."
    )
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(GRID_DIR, exist_ok=True)

    if not os.path.exists(PBF_PATH):
        print(f"CRITICAL ERROR: {PBF_PATH} not found.")
        print(
            "Please run: wget -nc -O india-latest.osm.pbf https://download.geofabrik.de/asia/india-latest.osm.pbf"
        )
        sys.exit(1)

    if not os.path.exists(INDIA_GEOJSON):
        print(f"CRITICAL ERROR: {INDIA_GEOJSON} not found.")
        sys.exit(1)

    try:
        india_gdf = gpd.read_file(INDIA_GEOJSON)

        # Dissolve into a single country footprint boundary to handle grid matching cleanly
        india_unified = india_gdf.dissolve()

        bounds = india_unified.total_bounds  # [minx, miny, maxx, maxy]
        lon_steps = range(int(bounds[0]) - 1, int(bounds[2]) + 2)
        lat_steps = range(int(bounds[1]) - 1, int(bounds[3]) + 2)

        chunk_gdfs = []
        chunk_idx = 0

        for i in range(len(lon_steps) - 1):
            for j in range(len(lat_steps) - 1):
                minx, maxx = lon_steps[i], lon_steps[i + 1]
                miny, maxy = lat_steps[j], lat_steps[j + 1]

                bbox_geom = box(minx, miny, maxx, maxy)
                bbox_poly = gpd.GeoSeries([bbox_geom], crs="EPSG:4326")

                if not bbox_poly.intersects(india_unified.geometry.iloc[0]).any():
                    continue

                chunk_idx += 1
                chunk_pbf = os.path.join(GRID_DIR, f"chunk_{chunk_idx}.pbf")

                # Step 1: Spatial extract
                extract_cmd = [
                    "osmium",
                    "extract",
                    "-b",
                    f"{minx},{miny},{maxx},{maxy}",
                    PBF_PATH,
                    "-o",
                    chunk_pbf,
                    "--overwrite",
                ]
                subprocess.run(extract_cmd, capture_output=True, text=True)

                if not os.path.exists(chunk_pbf) or os.path.getsize(chunk_pbf) < 100:
                    continue

                # Step 2: Native Tag Filtering
                filtered_chunk_pbf = os.path.join(GRID_DIR, f"filtered_{chunk_idx}.pbf")
                filter_cmd = [
                    "osmium",
                    "tags-filter",
                    chunk_pbf,
                    "power=plant",
                    "power=generator",
                    "plant:source=solar",
                    "generator:source=solar",
                    "generator:method=photovoltaic",
                    "generator:type=solar_photovoltaic_panel",
                    "-o",
                    filtered_chunk_pbf,
                    "--overwrite",
                ]
                subprocess.run(filter_cmd, capture_output=True)

                if (
                    not os.path.exists(filtered_chunk_pbf)
                    or os.path.getsize(filtered_chunk_pbf) < 100
                ):
                    if os.path.exists(chunk_pbf):
                        os.remove(chunk_pbf)
                    continue

                # Step 3: Direct native C++ conversion to GeoJSON text (Polygon structures exclusively)
                chunk_json = os.path.join(GRID_DIR, f"chunk_{chunk_idx}.geojson")
                export_cmd = [
                    "osmium",
                    "export",
                    "--geometry-types=polygon",
                    filtered_chunk_pbf,
                    "-o",
                    chunk_json,
                    "--overwrite",
                ]
                subprocess.run(export_cmd, capture_output=True)

                # Step 4: Strict filtering logic and pan-India intersection clip
                if os.path.exists(chunk_json) and os.path.getsize(chunk_json) > 100:
                    try:
                        gdf = gpd.read_file(chunk_json)
                        if not gdf.empty:
                            mask_solar = pd.Series(False, index=gdf.index)
                            mask_wind = pd.Series(False, index=gdf.index)

                            for col in gdf.columns:
                                if col not in ["geometry", "id", "@id"]:
                                    col_str = gdf[col].astype(str).str.lower()
                                    mask_solar |= col_str.str.contains(
                                        "solar|photovoltaic"
                                    )
                                    mask_wind |= col_str.str.contains("wind")

                            gdf = gdf[mask_solar & ~mask_wind]
                            gdf = gdf[
                                gdf.geometry.type.isin(["Polygon", "MultiPolygon"])
                            ]

                            if not gdf.empty:
                                gdf = gdf.to_crs(india_unified.crs)
                                clipped_gdf = gpd.clip(gdf, india_unified)
                                if not clipped_gdf.empty:
                                    chunk_gdfs.append(clipped_gdf)
                    except Exception:
                        pass

                for temp_file in [chunk_pbf, filtered_chunk_pbf, chunk_json]:
                    if os.path.exists(temp_file):
                        os.remove(temp_file)

        if not chunk_gdfs:
            raise RuntimeError(
                "No valid solar polygon features identified across India."
            )

        master_gdf = gpd.GeoDataFrame(
            pd.concat(chunk_gdfs, ignore_index=True), crs=india_unified.crs
        )

        if "@id" in master_gdf.columns:
            master_gdf = master_gdf.drop_duplicates(subset=["@id"])
        elif "id" in master_gdf.columns:
            master_gdf = master_gdf.drop_duplicates(subset=["id"])

        master_gdf = master_gdf.reset_index(drop=True).to_crs("EPSG:3857")
        master_gdf.to_file(MASTER_OSM_FILE, driver="GeoJSON")
        print(f"Saved pan-India raw solar vectors to {MASTER_OSM_FILE}")
        return master_gdf

    except Exception as e:
        print(f"CRITICAL ERROR during extraction: {e}")
        sys.exit(1)
    finally:
        if os.path.exists(GRID_DIR):
            for f in glob.glob(os.path.join(GRID_DIR, "*")):
                os.remove(f)
            os.rmdir(GRID_DIR)


def compute_india_capacity(gdf):
    print(
        "Computing non-overlapping cluster geometries and true operational capacity..."
    )
    if gdf.empty:
        return

    # 1. Break multi-polygons down to their true internal panel sub-polygons
    sub_polygons = gdf.explode(index_parts=False).reset_index(drop=True)

    # 2. Dissolve touching/overlapping geometries to handle exact physical footprints
    unified_gdf = sub_polygons.dissolve()

    # 3. Separate distinct spatial clusters back out to continuous rows
    clusters = unified_gdf.explode(index_parts=False).reset_index(drop=True)

    # 4. Filter by the 10,000 square meter operational threshold
    clusters["area_m2"] = clusters.geometry.area
    clusters = clusters[clusters["area_m2"] >= 10000].reset_index(drop=True)

    if clusters.empty:
        print("No solar footprint clusters met the 10,000 sq meter threshold.")
        return

    clusters["capacity_mw"] = clusters["area_m2"] * MW_PER_M2

    records = []
    for idx, row in enumerate(clusters.itertuples(), 1):
        centroid_3857 = row.geometry.centroid
        centroid_4326 = (
            gpd.GeoSeries([centroid_3857], crs="EPSG:3857").to_crs("EPSG:4326").iloc[0]
        )

        records.append(
            {
                "cluster_id": idx,
                "area_sq_km": row.area_m2 / 1e6,
                "capacity_gw": row.capacity_mw / 1000,
                "latitude": centroid_4326.y,
                "longitude": centroid_4326.x,
                "source": "OSM",
            }
        )

    df_out = pd.DataFrame(records)
    df_out.to_csv(SUMMARY_CSV_FILE, index=False)

    print("\n--- OSM Solar Summary Compiled for India ---")
    print(f"Total Footprint Clusters Identified (>= 10k m2): {len(df_out)}")
    print(f"Total Combined Area: {df_out['area_sq_km'].sum():,.2f} sq km")
    print(f"Total Estimated Capacity: {df_out['capacity_gw'].sum():,.4f} GW")
    print(f"Summary metrics saved successfully to: {SUMMARY_CSV_FILE}")


if __name__ == "__main__":
    raw_india_gdf = extract_india_solar_polygons()
    compute_india_capacity(raw_india_gdf)
