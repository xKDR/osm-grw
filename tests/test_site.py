import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from osm_grw import site


class SiteTests(unittest.TestCase):
    def test_round_coords(self):
        value = {"coordinates": [[80.123456789, 22.987654321]]}
        rounded = site._round_coords(value, 3)
        self.assertEqual(rounded["coordinates"][0][0], 80.123)
        self.assertEqual(rounded["coordinates"][0][1], 22.988)

    def test_resolve_latest_from_timeseries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outputs = root / "outputs"
            outputs.mkdir()
            (outputs / "timeseries.csv").write_text(
                "quarter,total_gw_large_scale\n2026q2,106.6\n2026q3,130.7\n",
                encoding="utf-8",
            )
            cfg = {"_root": str(root), "paths": {"outputs_dir": "outputs"}}
            self.assertEqual(site._resolve_quarter(cfg, "latest"), "2026q3")
            self.assertEqual(site._resolve_quarter(cfg, "2026q2"), "2026q2")

    def test_clusters_from_full_join_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "india_grw.geojson"
            frame = gpd.GeoDataFrame(
                {
                    "area": [1000.0, 2000.0],
                    "geometry": [
                        box(80.0, 22.0, 80.01, 22.01),
                        box(80.01, 22.0, 80.02, 22.01),
                    ],
                },
                crs="EPSG:4326",
            )
            frame.to_file(path, driver="GeoJSON")
            summary = pd.DataFrame(
                [
                    {
                        "cluster_id": 7,
                        "state": "Test State",
                        "area_sq_km": 2.0,
                        "capacity_gw": 0.13738,
                        "latitude": 22.005,
                        "longitude": 80.01,
                        "vector_file": "crop.geojson",
                    }
                ]
            )
            clusters = site._clusters_from_full(path, summary, 68.69)
            self.assertEqual(len(clusters), 1)
            self.assertEqual(int(clusters.iloc[0]["cluster_id"]), 7)
            self.assertEqual(clusters.iloc[0]["state"], "Test State")
            self.assertAlmostEqual(float(clusters.iloc[0]["capacity_gw"]), 0.13738)


if __name__ == "__main__":
    unittest.main()