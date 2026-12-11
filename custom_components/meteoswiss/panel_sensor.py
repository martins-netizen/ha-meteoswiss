"""Forecast entities for the configured photovoltaic module planes."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfIrradiance
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import PanelForecastCoordinator
from .entity import MeteoSwissCoordinatorEntity, forecast_device_info
from .forecast_summary import FORECAST_ATTRIBUTION
from .panel_forecast import panel_day_totals, panel_window
from .runtime_data import MeteoSwissConfigEntry

IRRADIATION_UNIT = "kWh/m²"


class PanelForecastSensor(MeteoSwissCoordinatorEntity[PanelForecastCoordinator], SensorEntity):
    """Expose one physical quantity and its corresponding forecast series."""

    _attr_attribution = FORECAST_ATTRIBUTION
    _unrecorded_attributes = frozenset({"daily_forecast", "hourly_forecast"})

    def __init__(
        self, coordinator: PanelForecastCoordinator, entry: MeteoSwissConfigEntry,
        slot: str, *, daily: bool,
    ) -> None:
        super().__init__(coordinator)
        self._slot = slot
        self._daily = daily
        self._geometry = coordinator.geometries[slot]
        field = "irradiation_today" if daily else "irradiance_next_hour"
        key = f"forecast_panel_{slot}_{field}"
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = forecast_device_info(entry.entry_id, coordinator.target)
        if daily:
            self._attr_native_unit_of_measurement = IRRADIATION_UNIT
            self._attr_suggested_display_precision = 2
        else:
            self._attr_device_class = SensorDeviceClass.IRRADIANCE
            self._attr_native_unit_of_measurement = UnitOfIrradiance.WATTS_PER_SQUARE_METER
            self._attr_suggested_display_precision = 0

    @property
    def available(self) -> bool:
        return super().available and bool(
            (self.coordinator.data or {}).get(self._slot)
        )

    def _series(self) -> list[dict[str, Any]]:
        values = (self.coordinator.data or {}).get(self._slot, {})
        now = dt_util.utcnow()
        if self._daily:
            return panel_day_totals(values, now)
        return panel_window(values, now)

    @property
    def native_value(self) -> float | None:
        return self._series()[0]["value"] if self.available else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        key = "daily_forecast" if self._daily else "hourly_forecast"
        return {
            "tilt": self._geometry.tilt,
            "azimuth": self._geometry.azimuth,
            f"{key}_unit": self.native_unit_of_measurement,
            key: self._series() if self.available else [],
            **self.coordinator.target.state_attributes(),
        }

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_utc_time_change(self.hass, self._handle_hour, minute=0, second=0)
        )

    @callback
    def _handle_hour(self, _now: datetime) -> None:
        self.async_write_ha_state()
