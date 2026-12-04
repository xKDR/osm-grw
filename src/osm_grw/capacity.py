"""Year-specific multiplication factors for converting panel area to capacity.

Detected panel area is multiplied by a nameplate density expressed in MW per
km2. The density is not a single flat number: it rises as modules become more
efficient. The official Global Renewables Watch FAQ gives this schedule:

    2018  51.5
    2019  55.8
    2020  60.09
    2021  64.4
    2022  68.69
    2023  68.69
    2024  68.69

Source: https://www.globalrenewableswatch.org/faq ("How is solar and wind
capacity measured?"). The FAQ scales linearly from 30 MW/km2 in 2013 to
69 MW/km2 in 2022, about 4.33 MW/km2 per year, and assumes that the first year
a solar farm is detected equals its construction year.

These are multiplication factors applied to detected area, not capacity
utilisation factors, plant load factors or generation estimates. Years before
2019 use 51.5 MW/km2, and years after 2024 use 68.69 MW/km2. A 2026 quarter
therefore uses 68.69 MW/km2.

The GRW method assigns the density by the first year a farm is detected, which
it treats as construction year. OSM-GRW does not track first detection, so it
uses the calendar year of the quarter as a proxy. For 2022 and later quarters
this is 68.69 MW/km2.

The arXiv paper's text (arXiv:2503.14860v1) reports 65.9 MW/km2 for 2022-2024.
The official FAQ gives 68.69 MW/km2, which is the value used here and in the
published 130.7 GW estimate. Where the two differ, this project follows the FAQ.
"""

from __future__ import annotations

from . import config as cfgmod

DEFAULT_YEAR_FACTORS = {
    2018: 51.5,
    2019: 55.8,
    2020: 60.09,
    2021: 64.4,
    2022: 68.69,
    2023: 68.69,
    2024: 68.69,
}

SCHEDULE_TEXT = (
    "51.5 (2018 and earlier), 55.8 (2019), 60.09 (2020), 64.4 (2021), "
    "and 68.69 (2022, 2023 and 2024)"
)


def year_factors(cfg: dict | None = None) -> dict[int, float]:
    """Return the year-to-factor table, preferring ``capacity.year_factors``."""
    configured = cfgmod.get(cfg or {}, "capacity.year_factors")
    if configured:
        source = configured
    else:
        fallback = cfgmod.get(cfg or {}, "capacity.mw_per_km2")
        source = {2018: fallback} if fallback is not None else DEFAULT_YEAR_FACTORS
    factors: dict[int, float] = {}
    for year, value in source.items():
        try:
            factors[int(year)] = float(value)
        except (TypeError, ValueError):
            continue
    return factors or dict(DEFAULT_YEAR_FACTORS)


def factor_for_year(year: int | str | None, cfg: dict | None = None) -> float:
    """Return the MW/km2 multiplication factor for a calendar year.

    The schedule is clamped at both ends: years before the first entry use the
    first factor, and years after the last entry use the last factor.
    """
    factors = year_factors(cfg)
    years = sorted(factors)
    if year is None:
        return factors[years[-1]]
    year = int(year)
    if year <= years[0]:
        return factors[years[0]]
    if year >= years[-1]:
        return factors[years[-1]]
    if year in factors:
        return factors[year]
    previous = max(item for item in years if item <= year)
    return factors[previous]


def factor_for_quarter(quarter: str, cfg: dict | None = None) -> float:
    """Return the factor for a quarter label such as ``2026q3``.

    This is a proxy for first detection year: OSM-GRW does not track when a
    farm was first detected, so it uses the quarter's calendar year.
    """
    return factor_for_year(int(str(quarter)[:4]), cfg)
