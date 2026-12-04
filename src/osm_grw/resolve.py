"""Resolve the target quarter, the Planet mosaic and the OSM snapshot."""

from __future__ import annotations

import re
from datetime import date, timedelta

from . import config as cfgmod
from .utils import get_logger

QUARTER_PATTERN = re.compile(r"^(\d{4})[-_ ]?q([1-4])$", re.IGNORECASE)
NAME_QUARTER_PATTERN = re.compile(r"(20\d{2})[-_ ]?q([1-4])", re.IGNORECASE)


class QuarterNotPublished(RuntimeError):
    """Raised when the target quarter has no published Planet basemap yet."""

    exit_code = 3


def parse_quarter(value: str) -> tuple[int, int]:
    match = QUARTER_PATTERN.match(str(value).strip())
    if not match:
        raise ValueError(f"Quarter must look like 2026q3, got: {value!r}")
    return int(match.group(1)), int(match.group(2))


def quarter_label(year: int, quarter: int) -> str:
    return f"{year}q{quarter}"


def quarter_bounds(year: int, quarter: int) -> tuple[date, date]:
    start_month = (quarter - 1) * 3 + 1
    start = date(year, start_month, 1)
    if quarter == 4:
        next_start = date(year + 1, 1, 1)
    else:
        next_start = date(year, start_month + 3, 1)
    return start, next_start - timedelta(days=1)


def quarter_from_date(value: date) -> tuple[int, int]:
    return value.year, (value.month - 1) // 3 + 1


def latest_complete_quarter(today: date | None = None) -> tuple[int, int]:
    """Return the most recent quarter whose last day has passed."""
    today = today or date.today()
    year, quarter = quarter_from_date(today)
    _, end = quarter_bounds(year, quarter)
    if today > end:
        return year, quarter
    if quarter == 1:
        return year - 1, 4
    return year, quarter - 1


def resolve_quarter(value: str | None, today: date | None = None) -> tuple[int, int]:
    if value is None or str(value).lower() == "latest":
        return latest_complete_quarter(today)
    return parse_quarter(value)


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value.replace("Z", "+00:00")[:10])
    except ValueError:
        return None


def _window_ok(first, last, target_start, target_end, grace_days: int) -> bool:
    """Allow a small grace window around the quarter boundary."""
    if not first or not last:
        return True
    grace = timedelta(days=grace_days)
    return target_start - grace <= first <= last <= target_end + grace


def _mosaic_quarter(mosaic: dict) -> tuple[int, int] | None:
    match = NAME_QUARTER_PATTERN.search(mosaic.get("name", ""))
    if match:
        return int(match.group(1)), int(match.group(2))
    first = _parse_date(mosaic.get("first_acquired"))
    if first:
        return quarter_from_date(first)
    return None


def list_mosaics(session, cfg: dict, log=None) -> list[dict]:
    """Page through the Planet basemaps catalogue."""
    log = log or get_logger()
    url = cfgmod.get(cfg, "planet.basemaps_url")
    params = {"name__contains": "quarter", "_page_size": 100}
    timeout = cfgmod.get(cfg, "planet.request_timeout", 60)
    mosaics: list[dict] = []
    while url:
        response = session.get(url, params=params, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
        mosaics.extend(payload.get("mosaics", []))
        url = payload.get("_links", {}).get("_next")
        params = None
    log.info("Planet catalogue returned %d quarterly mosaics", len(mosaics))
    return mosaics


def discover_mosaic(session, cfg: dict, quarter: tuple[int, int], log=None) -> dict:
    """Find the Planet quarterly mosaic that belongs to the target quarter."""
    log = log or get_logger()
    year, qnum = quarter
    target_start, target_end = quarter_bounds(year, qnum)
    grace_days = int(cfgmod.get(cfg, "planet.mosaic_grace_days", 7) or 0)

    candidates = []
    for mosaic in list_mosaics(session, cfg, log=log):
        derived = _mosaic_quarter(mosaic)
        if derived != (year, qnum):
            continue
        first = _parse_date(mosaic.get("first_acquired"))
        last = _parse_date(mosaic.get("last_acquired"))
        if not _window_ok(first, last, target_start, target_end, grace_days):
            log.warning(
                "Skipping %s: acquisition window %s to %s falls outside %s (+/-%d days)",
                mosaic.get("name"),
                first,
                last,
                quarter_label(year, qnum),
                grace_days,
            )
            continue
        candidates.append(mosaic)

    if not candidates:
        raise QuarterNotPublished(
            f"No Planet quarterly basemap found for {quarter_label(year, qnum)}. "
            "The quarter may not be published yet; rerun later."
        )

    candidates.sort(key=lambda item: item.get("first_acquired") or "", reverse=True)
    chosen = candidates[0]
    log.info(
        "Selected mosaic %s (%s), acquired %s to %s",
        chosen.get("name"),
        chosen.get("id"),
        chosen.get("first_acquired"),
        chosen.get("last_acquired"),
    )
    return {
        "id": chosen["id"],
        "name": chosen.get("name"),
        "first_acquired": chosen.get("first_acquired"),
        "last_acquired": chosen.get("last_acquired"),
        "quarter": quarter_label(year, qnum),
    }


def _month_starts(year: int, quarter: int) -> list[date]:
    """First day of each month in the quarter, most recent first.

    Geofabrik publishes dated extracts at month starts, not at arbitrary days,
    so 2026q3 resolves to india-260901.osm.pbf.
    """
    first_month = (quarter - 1) * 3 + 1
    return [date(year, month, 1) for month in range(first_month + 2, first_month - 1, -1)]


def pbf_candidates(cfg: dict, quarter: tuple[int, int]) -> list[dict]:
    """Candidate OSM snapshots, preferring the latest month start in the quarter."""
    year, qnum = quarter
    template = cfgmod.get(cfg, "pbf.url_template")
    candidates = [
        {
            "url": template.format(date=start.strftime("%y%m%d")),
            "label": start.isoformat(),
            "fallback": False,
        }
        for start in _month_starts(year, qnum)
    ]
    fallback = cfgmod.get(cfg, "pbf.fallback_url")
    if fallback and cfgmod.get(cfg, "pbf.allow_fallback", True):
        candidates.append({"url": fallback, "label": "latest", "fallback": True})
    return candidates


def resolve_pbf(cfg: dict, quarter: tuple[int, int], session=None, log=None) -> dict:
    """Return the first candidate URL that responds successfully."""
    import requests

    log = log or get_logger()
    timeout = cfgmod.get(cfg, "planet.request_timeout", 60)
    owned = session is None
    session = session or requests.Session()
    try:
        for candidate in pbf_candidates(cfg, quarter):
            try:
                response = session.head(
                    candidate["url"], allow_redirects=True, timeout=timeout
                )
                if response.status_code == 200:
                    if candidate["fallback"]:
                        log.warning(
                            "Dated OSM extract unavailable; using india-latest. "
                            "Record the download date in the manifest."
                        )
                    log.info("Using OSM snapshot: %s", candidate["url"])
                    return candidate
                log.info(
                    "Skipping OSM candidate %s (HTTP %s)",
                    candidate["url"],
                    response.status_code,
                )
            except requests.RequestException as exc:
                log.info("Skipping OSM candidate %s (%s)", candidate["url"], exc)
    finally:
        if owned:
            session.close()
    raise RuntimeError(f"No OSM extract available for {quarter_label(*quarter)}")
