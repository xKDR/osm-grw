import os
import sys
import geopandas as gpd
import rasterio
import requests
from shapely.geometry import shape

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BASEMAPS_URL = "https://api.planet.com/basemaps/v1/mosaics"
OSM_FILE = os.path.join(BASE_DIR, "global-renewables-watch", "vectors", "india_osm_solar.geojson")
TARGET_CRS = "EPSG:3857"
REQ_TIMEOUT = 60
TEST_OUTPUT = os.path.join(BASE_DIR, "test_raw_quad.tif")

API_KEY = os.getenv("PLANET_API_KEY")
if not API_KEY:
    sys.exit("Error: PLANET_API_KEY is not set.")

def inspect_single_quad():
    session = requests.Session()
    session.auth = (API_KEY, "")

    res = session.get(BASEMAPS_URL, params={"name__contains": "quarter", "_page_size": 50}, timeout=REQ_TIMEOUT)
    res.raise_for_status()
    mosaics = res.json().get("mosaics", [])

    candidates = [m for m in mosaics if "2026q3" in m.get("name", "").lower() or "2026_q3" in m.get("name", "").lower()]
    target_mosaic = candidates[0] if candidates else mosaics[0]
    mosaic_id = target_mosaic["id"]
    print(f"Target mosaic: {target_mosaic.get('name')} (ID: {mosaic_id})")

    osm_gdf = gpd.read_file(OSM_FILE)
    osm_gdf_3857 = osm_gdf.to_crs(TARGET_CRS)
    osm_gdf_4326 = osm_gdf.to_crs("EPSG:4326")

    dl_url = None
    target_qid = None

    # Iterate through solar clusters to find the first quad with a download link
    for _, row in osm_gdf_4326.iloc[::5].iterrows():
        b = row.geometry.bounds
        pad = 0.05
        local_bbox = f"{b[0] - pad},{b[1] - pad},{b[2] + pad},{b[3] + pad}"

        quads_res = session.get(
            f"{BASEMAPS_URL}/{mosaic_id}/quads",
            params={"bbox": local_bbox, "_page_size": 10},
            timeout=REQ_TIMEOUT,
        )
        if not quads_res.ok:
            continue

        quads = quads_res.json().get("items", [])
        for quad in quads:
            geom = shape(quad["geometry"]) if quad.get("geometry") else None
            if not geom and "bbox" in quad:
                qb = quad["bbox"]
                geom = shape({"type": "Polygon", "coordinates": [[(qb[0], qb[1]), (qb[2], qb[1]), (qb[2], qb[3]), (qb[0], qb[3]), (qb[0], qb[1])]]})

            if geom:
                q_gdf = gpd.GeoDataFrame(geometry=[geom], crs="EPSG:4326").to_crs(TARGET_CRS)
                if not gpd.sjoin(q_gdf, osm_gdf_3857, predicate="intersects").empty:
                    link = quad.get("_links", {}).get("download")
                    if link:
                        dl_url = link
                        target_qid = quad["id"]
                        break
        if dl_url:
            break

    if not dl_url:
        sys.exit("Error: No intersecting quad download URL found.")

    print(f"Downloading quad {target_qid}...")
    with session.get(dl_url, stream=True, timeout=REQ_TIMEOUT) as r, open(TEST_OUTPUT, "wb") as f:
        r.raise_for_status()
        for chunk in r.iter_content(chunk_size=65536):
            f.write(chunk)

    with rasterio.open(TEST_OUTPUT) as src:
        arr = src.read()
        print(f"File: {TEST_OUTPUT}")
        print(f"Band count: {src.count}")
        print(f"Data types: {src.dtypes}")
        print(f"Dimensions: {src.width}x{src.height}")
        print(f"CRS: {src.crs}")
        print(f"Descriptions: {src.descriptions}")
        print(f"Array min: {arr.min()}, max: {arr.max()}")

if __name__ == "__main__":
    inspect_single_quad()