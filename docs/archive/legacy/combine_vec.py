from pathlib import Path

import geopandas as gpd

VECTORS_DIR = Path("global-renewables-watch/vectors").expanduser()


def combine_geojson_files(input_dir: Path):
    geojson_files = [f for f in input_dir.glob("crop_*.geojson") if "osm" not in f.name.lower()]
    
    if not geojson_files:
        print("No matching tile GeoJSON files found.")
        return

    output_path = input_dir / "india_grw.geojson"

    combined_gdf = gpd.pd.concat(
        (gpd.read_file(f) for f in geojson_files), ignore_index=True
    )

    combined_gdf.to_file(output_path, driver="GeoJSON")
    print(f"Merged {len(geojson_files)} files into {output_path.name}")

if __name__ == "__main__":
    combine_geojson_files(VECTORS_DIR)
