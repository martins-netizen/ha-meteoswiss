"""Optional PV power correction using a Faiman module-temperature estimate."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite, pow
from typing import Any

from .weather_data import forecast_datetime, weather_number

_HOUR = timedelta(hours=1)
CONF_PANEL_TEMPERATURE_ENABLED = "panel_temperature_enabled"
CONF_PANEL_TEMPERATURE_COEFFICIENT = "panel_temperature_coefficient"
CONF_PANEL_TEMPERATURE_HEIGHT = "panel_temperature_height"
CONF_PANEL_TEMPERATURE_VENTILATED = "panel_temperature_ventilated"
CONF_PANEL_TEMPERATURE_LOSS_PERCENT = "panel_temperature_loss_percent"


@dataclass(frozen=True, slots=True)
class PanelTemperature:
    """Set the module Pmax coefficient in %/K and the height above ground in m."""

    gamma: float
    height: float
    ventilated: bool
    loss_percent: float

    def __post_init__(self) -> None:
        if (
            isinstance(self.gamma, bool)
            or isinstance(self.height, bool)
            or isinstance(self.loss_percent, bool)
            or not -1.0 <= self.gamma < 0.0
            or not 0 < self.height <= 500
            or not 0 <= self.loss_percent <= 100
            or not isinstance(self.ventilated, bool)
        ):
            raise ValueError("Invalid temperature settings")

    def module_c(self, gti: float, air_c: float, wind_10m_ms: float) -> float:
        """PVGIS crystalline silicon parameters with a wind-height approximation."""
        u0, u1 = (26.9, 6.2) if self.ventilated else (20.0, 3.2)
        wind = wind_10m_ms * pow(self.height / 10.0, 0.2)
        return air_c + gti / (u0 + u1 * wind)

    def factor(self, gti: float, air_c: float, wind_10m_ms: float) -> float:
        """Return a dimensionless multiplier for power, keeping cold-weather gains."""
        module_c = self.module_c(gti, air_c, wind_10m_ms)
        return max(0.0, 1 + self.gamma * (module_c - 25.0) / 100.0)


def temperature_model(options: Mapping[str, Any]) -> PanelTemperature | None:
    """Keep static losses intact and require a separate residual loss when enabled."""
    if options.get(CONF_PANEL_TEMPERATURE_ENABLED) is not True:
        return None
    gamma = weather_number(options.get(CONF_PANEL_TEMPERATURE_COEFFICIENT))
    height = weather_number(options.get(CONF_PANEL_TEMPERATURE_HEIGHT))
    losses = weather_number(options.get(CONF_PANEL_TEMPERATURE_LOSS_PERCENT))
    ventilated = options.get(CONF_PANEL_TEMPERATURE_VENTILATED, True)
    if gamma is None or height is None or losses is None:
        raise ValueError("Missing temperature settings")
    return PanelTemperature(gamma, height, ventilated, losses)


def hourly_weather(payload: Any) -> dict[datetime, tuple[float, float]]:
    """Read instant °C and m/s weather from explicitly requested provider units."""
    values = payload.get("hourly") if isinstance(payload, dict) else None
    units = payload.get("hourly_units") if isinstance(payload, dict) else None
    if not isinstance(values, dict) or not isinstance(units, dict):
        return {}
    if units.get("temperature_2m") != "°C" or units.get("wind_speed_10m") != "m/s":
        return {}
    times = values.get("time")
    temps = values.get("temperature_2m")
    winds = values.get("wind_speed_10m")
    if not isinstance(times, list) or not isinstance(temps, list) or not isinstance(winds, list):
        return {}
    seen = set()
    samples: dict[datetime, tuple[float, float]] = {}
    for raw, temp, wind in zip(times, temps, winds):
        stamp = forecast_datetime(raw)
        if stamp is None or stamp.minute or stamp.second or stamp.microsecond:
            continue
        if stamp in seen:
            samples.pop(stamp, None)
            continue
        seen.add(stamp)
        air_c = weather_number(temp, -100, 80)
        wind_ms = weather_number(wind, 0, 150)
        if air_c is not None and wind_ms is not None:
            samples[stamp] = (air_c, wind_ms)
    return samples


def thermal_factors(
    irradiance: dict[datetime, float], payload: Any, model: PanelTemperature
) -> dict[datetime, float]:
    """Use exact hour bounds for each preceding-hour GTI. Keep daytime gaps."""
    samples = hourly_weather(payload)
    factors: dict[datetime, float] = {}
    for end, gti in irradiance.items():
        if gti == 0:
            factors[end] = 1.0
            continue
        left = samples.get(end - _HOUR)
        right = samples.get(end)
        if left is not None and right is not None and isfinite(gti) and gti > 0:
            factors[end] = model.factor(
                gti, (left[0] + right[0]) / 2, (left[1] + right[1]) / 2
            )
    return factors
