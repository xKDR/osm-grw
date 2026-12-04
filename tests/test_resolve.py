import unittest
from datetime import date

from osm_grw import resolve


class QuarterTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(resolve.parse_quarter("2026q3"), (2026, 3))
        self.assertEqual(resolve.parse_quarter("2026-Q4"), (2026, 4))

    def test_bounds(self):
        self.assertEqual(
            resolve.quarter_bounds(2026, 3),
            (date(2026, 7, 1), date(2026, 9, 30)),
        )
        self.assertEqual(
            resolve.quarter_bounds(2026, 4),
            (date(2026, 10, 1), date(2026, 12, 31)),
        )

    def test_latest_complete(self):
        self.assertEqual(resolve.latest_complete_quarter(date(2026, 12, 3)), (2026, 3))
        self.assertEqual(resolve.latest_complete_quarter(date(2027, 1, 1)), (2026, 4))
        self.assertEqual(resolve.latest_complete_quarter(date(2026, 1, 1)), (2025, 4))
        self.assertEqual(resolve.latest_complete_quarter(date(2026, 3, 31)), (2025, 4))
        self.assertEqual(resolve.latest_complete_quarter(date(2026, 4, 1)), (2026, 1))

    def test_resolve_latest(self):
        self.assertEqual(resolve.resolve_quarter("latest", date(2026, 12, 3)), (2026, 3))

    def test_mosaic_window_grace(self):
        start, end = resolve.quarter_bounds(2026, 3)
        # Planet's 2026q3 mosaic ends on 1 October, one day after the quarter.
        self.assertTrue(
            resolve._window_ok(date(2026, 7, 1), date(2026, 10, 1), start, end, 7)
        )
        self.assertFalse(
            resolve._window_ok(date(2026, 7, 1), date(2026, 10, 8), start, end, 7)
        )
        self.assertFalse(
            resolve._window_ok(date(2026, 6, 23), date(2026, 9, 30), start, end, 7)
        )


if __name__ == "__main__":
    unittest.main()
