"""Estimate apparent temperature outdoors in the shade from one current reading."""

from __future__ import annotations

import math

from .weather_data import weather_number


def calculate_apparent_temperature(
    temperature_c: object, relative_humidity: object, wind_speed_kmh: object
) -> float | None:
    """Return °C using the Bureau of Meteorology's Steadman shade equation.

    https://www.bom.gov.au/info/thermal_stress/

    Broad input bounds reject corrupt surface observations before evaluating
    the exponential. The wind term uses mean speed at 10 m, in m/s.
    """
    temperature = weather_number(temperature_c, -100, 100)
    humidity = weather_number(relative_humidity, 0, 100)
    wind = weather_number(wind_speed_kmh, 0, 500)
    if temperature is None or humidity is None or wind is None:
        return None

    vapour_pressure_hpa = (
        humidity / 100 * 6.105 * math.exp(17.27 * temperature / (237.7 + temperature))
    )
    return temperature + 0.33 * vapour_pressure_hpa - 0.70 * (wind / 3.6) - 4.0
