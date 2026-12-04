"""Historical solar capacity series used by the public website.

The GRW series is read from ``data/grw_mw_cap.csv`` (MW).  The OSM-GRW
extension is seeded with the point estimates used in the paper and the
published quarterly releases.  Published values in ``outputs/timeseries.csv``
take precedence over the seed constants.  The April 2026 seed is not an
interpolation.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import config as cfgmod

# Point estimates from the OSM-GRW runs.  Values are GW of large-scale solar.
OSM_GRW_JAN24 = 69.57275  # 2023q4, dated Jan 2024
OSM_GRW_APR26 = 106.6  # 2026q2, Apr 2026
OSM_GRW_LATEST = 130.748  # 2026q3, Sep 2026

_OSM_GRW_SEED = [
    {
        "quarter": "2023q4",
        "date": "2024-01-01",
        "gw": OSM_GRW_JAN24,
        "note": "Calibration against GRW, Q4 2023 (dated Jan 2024)",
    },
    {
        "quarter": "2026q2",
        "date": "2026-04-01",
        "gw": OSM_GRW_APR26,
        "note": "Point estimate, Apr 2026",
    },
    {
        "quarter": "2026q3",
        "date": "2026-09-30",
        "gw": OSM_GRW_LATEST,
        "note": "Published release, Sep 2026",
    },
]


def _quarter_end_date(quarter: str) -> str:
    year, qnum = quarter.lower().split("q")
    month = int(qnum) * 3
    day = 30 if month in (6, 9) else 31
    if month == 3:
        day = 31
    return f"{year}-{month:02d}-{day:02d}"


def _grw_frame(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["date", "quarter", "gw", "series", "note"])
    frame = pd.read_csv(path)
    frame["date"] = pd.to_datetime(frame["Date"], format="%Y-%m")
    frame["gw"] = frame["Solar"].astype(float) / 1000.0
    frame["quarter"] = ""
    frame["series"] = "GRW"
    frame["note"] = "GRW published quarterly series"
    return frame[["date", "quarter", "gw", "series", "note"]]


def _seed_frame() -> pd.DataFrame:
    frame = pd.DataFrame(_OSM_GRW_SEED)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["series"] = "OSM-GRW"
    return frame[["date", "quarter", "gw", "series", "note"]]


def _published_frame(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=["date", "quarter", "gw", "series", "note"])
    frame = pd.read_csv(path)
    if frame.empty or "quarter" not in frame.columns:
        return pd.DataFrame(columns=["date", "quarter", "gw", "series", "note"])
    frame = frame.dropna(subset=["quarter", "total_gw_large_scale"]).copy()
    frame["date"] = pd.to_datetime(frame["quarter"].map(_quarter_end_date))
    frame["gw"] = frame["total_gw_large_scale"].astype(float)
    frame["series"] = "OSM-GRW"
    frame["note"] = "Published quarterly release"
    return frame[["date", "quarter", "gw", "series", "note"]]


def load_history(root: Path | None = None) -> pd.DataFrame:
    """Return a tidy history table with GRW and OSM-GRW rows.

    Columns: ``date``, ``quarter``, ``gw``, ``series``, ``note``.
    Published OSM-GRW rows replace the seed rows for the same quarter.
    """
    root = Path(root) if root else cfgmod.repo_root()
    grw = _grw_frame(root / "data" / "grw_mw_cap.csv")
    published = _published_frame(root / "outputs" / "timeseries.csv")
    seed = _seed_frame()

    if not published.empty:
        seed = seed[~seed["quarter"].isin(published["quarter"])]
    frame = pd.concat([grw, seed, published], ignore_index=True)
    frame = frame.sort_values(["date", "series"]).reset_index(drop=True)
    return frame


def combined_frame(history: pd.DataFrame) -> pd.DataFrame:
    """Return one continuous GRW + OSM-GRW line for charting.

    GRW is used through its last observation.  The OSM-GRW extension starts at
    the first OSM-GRW point after that date.  The gap is left for the chart to
    render as a dashed segment.
    """
    grw = history[history["series"] == "GRW"].sort_values("date")
    osm = history[history["series"] == "OSM-GRW"].sort_values("date")
    if grw.empty:
        return osm.copy()
    last_grw = grw.iloc[-1]["date"]
    extension = osm[osm["date"] > last_grw]
    combined = pd.concat([grw, extension], ignore_index=True)
    combined["series"] = "GRW + OSM-GRW"
    return combined
