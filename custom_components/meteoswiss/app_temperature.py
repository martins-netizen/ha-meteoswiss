"""Keep the optional App temperature independent from the OGD station clock."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .station_reserve import MAX_AGE, MAX_TEMPERATURE, MIN_TEMPERATURE, PERIOD, AggregateReading
from .weather_data import forecast_datetime

APP_SOURCE = "app_station"


def stamp(row: dict[str, Any]) -> int:
    """Use the source publication's observation time, never the fetch time."""
    measured = forecast_datetime(row.get("last_update"))
    return int(measured.timestamp()) if measured else 0


def lifetime(row: dict[str, Any]) -> int:
    """Individual observations keep the existing one-hour validity."""
    return 3600 if row.get("observation_source") == "ogd_station" else MAX_AGE


def app_row(
    reading: AggregateReading | None, target: int, now: float, floor: int,
) -> dict[str, Any]:
    """Accept a strictly newer temperature, including a genuine zero."""
    if reading is None or not (
        floor < reading.timestamp <= target
        and reading.timestamp % PERIOD == 0
        and 0 <= now - reading.timestamp < MAX_AGE
    ):
        return {}
    value = dict(reading.values).get("tre200s0")
    if value is None or not MIN_TEMPERATURE <= value <= MAX_TEMPERATURE:
        return {}
    return {
        "temperature": value,
        "last_update": datetime.fromtimestamp(reading.timestamp, UTC).isoformat(),
        "observation_source": APP_SOURCE,
        "source_status": "current",
        "pending_rows": 0,
    }


def combine(
    ogd: dict[str, Any], app: dict[str, Any], floor: int, now: float,
) -> dict[str, Any]:
    """Choose temperature independently. Never rewind it or re-date other fields."""
    ogd_stamp, app_stamp = stamp(ogd), stamp(app)
    valid_ogd = bool(ogd) and 0 <= now - ogd_stamp < lifetime(ogd)
    if app and app_stamp >= floor and 0 <= now - app_stamp < MAX_AGE:
        if not valid_ogd:
            return app
        if app_stamp > ogd_stamp or ogd.get("temperature") is None:
            return {**ogd, "temperature_override": app}
    if not valid_ogd:
        return {}
    if ogd_stamp < floor or (floor and ogd.get("temperature") is None):
        # A longer-lived OGD observation may still supply wind and humidity.
        return {**ogd, "temperature": None, "temperature_expired": True}
    return ogd
