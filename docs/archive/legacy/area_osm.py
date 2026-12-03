import os
import geopandas as gpd
import pandas as pd

MW_PER_M2 = 0.0000659
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VECTORS_DIR = os.path.join(BASE_DIR, "global-renewables-watch", "vectors")
OSM_FILE = os.path.join(VECTORS_DIR, "india_osm_solar.geojson")
INDIA_GEOJSON = os.path.join(BASE_DIR, "india.geojson")

def compute_osm_capacity():
    conda_prefix = os.environ.get("CONDA_PREFIX")
    if conda_prefix:
        os.environ["PROJ_DATA"] = os.path.join(conda_prefix, "share", "proj")

    if not os.path.exists(OSM_FILE):
        return

    india_gdf_4326 = gpd.read_file(INDIA_GEOJSON)
    osm_gdf = gpd.read_file(OSM_FILE)

    if osm_gdf.crs != "EPSG:3857":
        osm_gdf = osm_gdf.to_crs("EPSG:3857")

    osm_gdf["indiv_area"] = osm_gdf.geometry.area
    osm_gdf = osm_gdf[osm_gdf["indiv_area"] >= 10000]

    if osm_gdf.empty:
        return

    unified_gdf = osm_gdf.dissolve()
    clusters = unified_gdf.explode(index_parts=False).reset_index(drop=True)
    
    clusters["area_m2"] = clusters.geometry.area
    clusters["capacity_mw"] = clusters["area_m2"] * MW_PER_M2

    centroids_3857 = clusters.copy()
    centroids_3857.geometry = centroids_3857.geometry.centroid
    centroids_4326 = centroids_3857.to_crs("EPSG:4326")

    centroids_with_state = gpd.sjoin(centroids_4326, india_gdf_4326[["geometry", "STNAME"]], how="left", predicate="intersects")
    centroids_with_state = centroids_with_state[centroids_with_state["STNAME"].notna()]

    records = []
    for row in centroids_with_state.itertuples():
        records.append({
            "cluster_id": row.Index + 1,
            "state": row.STNAME,
            "area_sq_km": row.area_m2 / 1e6,
            "capacity_gw": row.capacity_mw / 1000,
            "latitude": row.geometry.y,
            "longitude": row.geometry.x,
        })

    df_out = pd.DataFrame(records)
    df_out.to_csv("india_osm_solar_summary.csv", index=False)

if __name__ == "__main__":
    compute_osm_capacity()