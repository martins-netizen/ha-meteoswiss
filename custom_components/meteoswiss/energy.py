"""Provide the photovoltaic forecast to the Home Assistant Energy dashboard."""

from datetime import timedelta

from homeassistant.core import HomeAssistant

from .runtime_data import MeteoSwissRuntimeData


async def async_get_solar_forecast(
    hass: HomeAssistant, config_entry_id: str
) -> dict[str, dict[str, float]] | None:
    """Return complete plant forecast hours in Wh, keyed by interval start."""
    entry = hass.config_entries.async_get_entry(config_entry_id)
    runtime_data = getattr(entry, "runtime_data", None)
    if not isinstance(runtime_data, MeteoSwissRuntimeData):
        return None
    if (coordinator := runtime_data.panel_forecast_coordinator) is None:
        return None
    values = coordinator.energy_wh()
    if not values:
        return None
    hour = timedelta(hours=1)
    return {"wh_hours": {(end - hour).isoformat(): value for end, value in values.items()}}
