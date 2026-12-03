import geopandas as gpd
import matplotlib.pyplot as plt


def plot_rajasthan(file_path, output_image):
    gdf = gpd.read_file(file_path)

    # Check if the GeoJSON is wrapped in a single row or already exploded
    if gdf.shape[0] == 1:
        # Some files pack multiple states as sub-features inside one row
        # Attempt to read directly with json to filter by property if standard explode fails
        import json

        with open(file_path, "r") as f:
            data = json.load(f)

        # Filter features where STNAME is RAJASTHAN
        rajasthan_features = [
            feat
            for feat in data["features"]
            if feat["properties"].get("STNAME", "").upper() == "RAJASTHAN"
        ]

        if rajasthan_features:
            # Reconstruct a temporary GeoDataFrame for Rajasthan
            rajasthan_gdf = gpd.GeoDataFrame.from_features(
                rajasthan_features, crs=gdf.crs
            )
        else:
            # Fallback: Explode the single row and hope attributes align
            exploded = gdf.explode(index_parts=False).reset_index(drop=True)
            rajasthan_gdf = exploded[exploded["STNAME"].str.upper() == "RAJASTHAN"]
    else:
        rajasthan_gdf = gdf[gdf["STNAME"].str.upper() == "RAJASTHAN"]

    if rajasthan_gdf.empty:
        print("Rajasthan not found. Available states:")
        print(
            gdf["STNAME"].unique()
            if "STNAME" in gdf.columns
            else "No STNAME column found."
        )
        return

    # Plotting configured to target sizing guidelines
    fig, ax = plt.subplots(figsize=(5.6, 2.4))
    rajasthan_gdf.plot(ax=ax, facecolor="skyblue", edgecolor="black", linewidth=0.5)

    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    plt.savefig(output_image, dpi=300)
    print(f"Map successfully saved to {output_image}")


if __name__ == "__main__":
    GEOJSON_PATH = "/home/rounak.hande/Downloads/india.geojson"
    OUTPUT_IMAGE = "rajasthan_map.png"
    plot_rajasthan(GEOJSON_PATH, OUTPUT_IMAGE)
