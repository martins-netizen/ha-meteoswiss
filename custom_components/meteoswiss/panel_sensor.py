"""Forecast entities for the configured photovoltaic module planes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfEnergy, UnitOfIrradiance
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_utc_time_change
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import PanelForecastCoordinator
from .entity import MeteoSwissCoordinatorEntity, forecast_device_info
from .forecast_summary import FORECAST_ATTRIBUTION
from .panel_forecast import panel_day_totals, panel_window, plant_hourly_forecast
from .runtime_data import MeteoSwissConfigEntry

IRRADIATION_UNIT = "kWh/m²"


class PanelForecastSensor(MeteoSwissCoordinatorEntity[PanelForecastCoordinator], SensorEntity):
    """Expose one physical quantity and its corresponding forecast series."""

    _attr_attribution = FORECAST_ATTRIBUTION
    _unrecorded_attributes = frozenset(
        {"daily_forecast", "hourly_forecast", "plant_hourly_forecast"}
    )

    def __init__(
        self,
        coordinator: PanelForecastCoordinator,
        entry: MeteoSwissConfigEntry,
        slot: str | None,
        *,
        daily: bool,
        energy: bool = False,
    ) -> None:
        super().__init__(coordinator)
        self._slot = slot
        self._daily = daily
        self._energy = energy
        self._geometry = coordinator.geometries[slot] if slot is not None else None
        prefix = "forecast_pv" if slot is None else f"forecast_panel_{slot}"
        if energy:
            field = "energy_today" if daily else "energy_next_hour"
        else:
            field = "irradiation_today" if daily else "irradiance_next_hour"
        key = f"{prefix}_{field}"
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = forecast_device_info(entry.entry_id, coordinator.target)
        if energy:
            self._attr_device_class = SensorDeviceClass.ENERGY
            self._attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
            self._attr_suggested_display_precision = 2
        elif daily:
            self._attr_native_unit_of_measurement = IRRADIATION_UNIT
            self._attr_suggested_display_precision = 2
        else:
            self._attr_device_class = SensorDeviceClass.IRRADIANCE
            self._attr_native_unit_of_measurement = UnitOfIrradiance.WATTS_PER_SQUARE_METER
            self._attr_suggested_display_precision = 0

    @property
    def available(self) -> bool:
        return bool(self._values())

    def _values(self) -> dict[datetime, float]:
        if not super().available:
            return {}
        if self._energy:
            return self.coordinator.energy_wh(self._slot)
        if self._slot is None:
            return {}
        return (self.coordinator.data or {}).get(self._slot, {})

    def _series(
        self, values: dict[datetime, float], now: datetime
    ) -> list[dict[str, Any]]:
        if not values:
            return []
        if self._daily:
            return panel_day_totals(values, now)
        return panel_window(values, now, energy=self._energy)

    @property
    def native_value(self) -> float | None:
        if not (series := self._series(self._values(), dt_util.utcnow())):
            return None
        # Energy for the next full clock hour follows the current hour in the series.
        index = 1 if self._energy and not self._daily else 0
        return cast("float | None", series[index]["value"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        key = "daily_forecast" if self._daily else "hourly_forecast"
        values, now = self._values(), dt_util.utcnow()
        attributes = {
            f"{key}_unit": self.native_unit_of_measurement,
            key: self._series(values, now),
            **self.coordinator.target.state_attributes(),
        }
        if self._energy and self._slot is None and not self._daily:
            attributes["plant_hourly_forecast_unit"] = UnitOfEnergy.KILO_WATT_HOUR
            attributes["plant_hourly_forecast"] = (
                plant_hourly_forecast(values, now) if values else []
            )
        if self._geometry is not None:
            attributes["tilt"] = self._geometry.tilt
            attributes["azimuth"] = self._geometry.azimuth
        if self._energy:
            attributes["loss_percent"] = self.coordinator.loss_percent
            if self.coordinator.temperature is not None:
                attributes["temperature_correction"] = True
            if self._geometry is not None:
                attributes["peak_power_kwp"] = self._geometry.peak_power_kwp
            elif self.coordinator.inverter_power_kw is not None:
                attributes["inverter_power_kw"] = self.coordinator.inverter_power_kw
        return attributes

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_utc_time_change(self.hass, self._handle_hour, minute=0, second=0)
        )

    @callback
    def _handle_hour(self, _now: datetime) -> None:
        self.async_write_ha_state()
