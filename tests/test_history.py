import tempfile
import unittest
from pathlib import Path

import pandas as pd

from osm_grw import history


class HistoryTests(unittest.TestCase):
    def test_load_history_merges_grw_and_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "outputs").mkdir()
            (root / "data" / "grw_mw_cap.csv").write_text(
                "Date,Solar,Wind,Total\n2024-01,70742.92,55052,125794.92\n",
                encoding="utf-8",
            )
            (root / "outputs" / "timeseries.csv").write_text(
                "quarter,total_gw_large_scale,clusters,area_sq_km,run_date,"
                "pbf,mosaic,config_hash,validation_passed\n"
                "2026q3,130.7478,4425,1900,2026-12-03,,,test,True\n",
                encoding="utf-8",
            )
            frame = history.load_history(root)
            self.assertEqual(set(frame["series"]), {"GRW", "OSM-GRW"})
            grw = frame[frame["series"] == "GRW"].iloc[0]
            self.assertAlmostEqual(grw["gw"], 70.74292)
            osm = frame[frame["series"] == "OSM-GRW"]
            self.assertAlmostEqual(osm[osm["quarter"] == "2023q4"]["gw"].iloc[0], 69.57275)
            self.assertAlmostEqual(osm[osm["quarter"] == "2026q2"]["gw"].iloc[0], 106.6)
            # The published 2026q3 value replaces the seed constant.
            self.assertAlmostEqual(osm[osm["quarter"] == "2026q3"]["gw"].iloc[0], 130.7478)

    def test_combined_frame_uses_grw_until_last_observation(self):
        frame = pd.DataFrame(
            {
                "date": pd.to_datetime(
                    ["2024-01-01", "2024-04-01", "2026-04-01", "2026-09-30"]
                ),
                "quarter": ["2023q4", "2024q1", "2026q2", "2026q3"],
                "gw": [70.0, 74.0, 106.6, 130.7],
                "series": ["GRW", "GRW", "OSM-GRW", "OSM-GRW"],
                "note": ["", "", "", ""],
            }
        )
        combined = history.combined_frame(frame)
        self.assertEqual(combined["series"].unique().tolist(), ["GRW + OSM-GRW"])
        self.assertEqual(len(combined), 4)
        self.assertAlmostEqual(combined["gw"].iloc[-1], 130.7)


if __name__ == "__main__":
    unittest.main()