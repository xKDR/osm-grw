import unittest

from osm_grw import capacity


class CapacityFactorTests(unittest.TestCase):
    def test_default_schedule_matches_published_table(self):
        self.assertEqual(
            capacity.DEFAULT_YEAR_FACTORS,
            {
                2018: 51.5,
                2019: 55.8,
                2020: 60.09,
                2021: 64.4,
                2022: 68.69,
                2023: 68.69,
                2024: 68.69,
            },
        )

    def test_factor_for_year_uses_exact_values(self):
        self.assertAlmostEqual(capacity.factor_for_year(2018), 51.5)
        self.assertAlmostEqual(capacity.factor_for_year(2019), 55.8)
        self.assertAlmostEqual(capacity.factor_for_year(2020), 60.09)
        self.assertAlmostEqual(capacity.factor_for_year(2021), 64.4)
        self.assertAlmostEqual(capacity.factor_for_year(2022), 68.69)
        self.assertAlmostEqual(capacity.factor_for_year(2024), 68.69)

    def test_factor_is_clamped_outside_schedule(self):
        self.assertAlmostEqual(capacity.factor_for_year(2015), 51.5)
        self.assertAlmostEqual(capacity.factor_for_year(2026), 68.69)
        self.assertAlmostEqual(capacity.factor_for_year(None), 68.69)

    def test_factor_for_quarter_reads_calendar_year(self):
        self.assertAlmostEqual(capacity.factor_for_quarter("2020q3"), 60.09)
        self.assertAlmostEqual(capacity.factor_for_quarter("2026q3"), 68.69)

    def test_config_can_override_schedule(self):
        cfg = {"capacity": {"year_factors": {2020: 1.0, 2021: 2.0}}}
        self.assertAlmostEqual(capacity.factor_for_year(2020, cfg), 1.0)
        self.assertAlmostEqual(capacity.factor_for_year(2023, cfg), 2.0)

    def test_flat_fallback_when_schedule_absent(self):
        cfg = {"capacity": {"mw_per_km2": 65.9}}
        self.assertAlmostEqual(capacity.factor_for_year(2020, cfg), 65.9)


if __name__ == "__main__":
    unittest.main()
