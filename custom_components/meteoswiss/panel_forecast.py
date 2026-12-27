"""Read and aggregate hourly irradiance on selected module planes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from math import fsum
from typing import Any

from .forecast import CALENDAR_PAST_HOURS, FORECAST_HOURS
from .weather_data import FORECAST_TIME_ZONE, forecast_datetime, weather_number

_HOUR = timedelta(hours=1)
_FORECAST_DAYS = 5
CONF_PANEL_FORECAST_ENABLED = "panel_forecast_enabled"
CONF_PANEL_INVERTER_POWER = "panel_inverter_power"
CONF_PANEL_LOSS_PERCENT = "panel_loss_percent"
DEFAULT_PANEL_LOSS_PERCENT = 14.0
PANEL_SLOTS = ("a", "b")
PANEL_DEFAULTS = {"a": (10, 90), "b": (10, 270)}


@dataclass(frozen=True, slots=True)
class PanelGeometry:
    """Module tilt from horizontal and compass bearing clockwise from north."""

    tilt: float
    azimuth: float
    # Capacity does not affect the upstream request or geometry deduplication.
    peak_power_kwp: float | None = field(default=None, compare=False)

    @property
    def provider_azimuth(self) -> float:
        """Open-Meteo uses south as zero and east as negative."""
        return self.azimuth - 180


def panel_geometries(options: Mapping[str, Any]) -> dict[str, PanelGeometry]:
    """Read valid opt-in geometry without inventing absent values."""
    if options.get(CONF_PANEL_FORECAST_ENABLED) is not True:
        return {}
    result = {}
    for slot in PANEL_SLOTS:
        tilt = weather_number(options.get(f"panel_{slot}_tilt"), 0, 90)
        azimuth = weather_number(options.get(f"panel_{slot}_azimuth"), 0, 360)
        if tilt is not None and azimuth is not None:
            peak_power = weather_number(options.get(f"panel_{slot}_peak_power"), 0)
            result[slot] = PanelGeometry(tilt, azimuth % 360, peak_power or None)
    return result


def parse_panel_forecast(
    payload: Any, variable: str = "global_tilted_irradiance"
) -> dict[datetime, float]:
    """Take valid preceding-hour averages keyed by their UTC end time."""
    hourly = payload.get("hourly") if isinstance(payload, dict) else None
    if not isinstance(hourly, dict):
        return {}
    times = hourly.get("time")
    values = hourly.get(variable)
    if not isinstance(times, list) or not isinstance(values, list):
        return {}

    result = {}
    for raw_time, raw_value in zip(
        times[: FORECAST_HOURS + CALENDAR_PAST_HOURS], values
    ):
        end = forecast_datetime(raw_time)
        value = weather_number(raw_value, 0)
        if end is not None and end == end.replace(minute=0, second=0, microsecond=0):
            if value is not None:
                result[end] = value
    return result


def _hourly_rows(
    values: Mapping[datetime, float], start: datetime, hours: int, *, energy: bool
) -> list[dict[str, Any]]:
    """Walk UTC intervals, label in Swiss time and convert electrical Wh to kWh."""
    outlook = []
    for index in range(hours):
        end = start + (index + 1) * _HOUR
        value = values.get(end)
        outlook.append(
            {
                "start": (end - _HOUR).astimezone(FORECAST_TIME_ZONE).isoformat(),
                "end": end.astimezone(FORECAST_TIME_ZONE).isoformat(),
                "value": value / 1000 if energy and value is not None else value,
            }
        )
    return outlook


def panel_window(
    values: Mapping[datetime, float], now: datetime, *, energy: bool = False
) -> list[dict[str, Any]]:
    """Return 24 actual hour intervals, including both repeated fall hours."""
    start = now.astimezone(UTC).replace(minute=0, second=0, microsecond=0)
    return _hourly_rows(values, start, 24, energy=energy)


def plant_hourly_forecast(
    values: Mapping[datetime, float], now: datetime
) -> list[dict[str, Any]]:
    """Expose the same five Swiss dates as the plant's daily energy totals."""
    today = now.astimezone(FORECAST_TIME_ZONE).date()
    start = datetime.combine(today, time.min, FORECAST_TIME_ZONE).astimezone(UTC)
    stop = datetime.combine(
        today + timedelta(days=_FORECAST_DAYS), time.min, FORECAST_TIME_ZONE
    ).astimezone(UTC)
    return _hourly_rows(values, start, (stop - start) // _HOUR, energy=True)


def panel_day_totals(
    values: Mapping[datetime, float], now: datetime
) -> list[dict[str, Any]]:
    """Integrate hourly power over complete Swiss days into kWh per m²."""
    today = now.astimezone(FORECAST_TIME_ZONE).date()
    outlook = []
    for offset in range(_FORECAST_DAYS):
        day = today + timedelta(days=offset)
        start = datetime.combine(day, time.min, FORECAST_TIME_ZONE).astimezone(UTC)
        end = datetime.combine(
            day + timedelta(days=1), time.min, FORECAST_TIME_ZONE
        ).astimezone(UTC)
        hours = int((end - start) / _HOUR)
        readings = [values.get(start + i * _HOUR) for i in range(1, hours + 1)]
        complete = [value for value in readings if value is not None]
        outlook.append(
            {
                "date": day.isoformat(),
                "value": fsum(value / 1000 for value in complete)
                if len(complete) == hours
                else None,
            }
        )
    return outlook
