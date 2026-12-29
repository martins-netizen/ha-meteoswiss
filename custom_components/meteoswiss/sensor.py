"""Sensor platform for meteoswiss integration."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from functools import partial
from typing import Any, Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .app_temperature import APP_SOURCE
from .apparent_temperature import calculate_apparent_temperature
from .cache import get_all_cache_stats
from .diagnostic_lifecycle import async_register_shared_diagnostics
from .calc import (
    HEATING_REFERENCE_TEMPERATURE,
    HEATING_THRESHOLD,
    calculate_heating_degree_days,
)
from .const import (
    CONF_DATA_SOURCE,
    CONF_POLLEN_STATION,
    CONF_STATION_NAME,
    DATA_SOURCE_OPENMETEO,
    DATA_SOURCE_METEOSWISS,
    DEFAULT_POLLEN_STATION,
    DOMAIN,
    LEGACY_PRECIPITATION_CURRENT_HOUR,
    OPENMETEO_AIR_QUALITY_ATTRIBUTION,
    POLLEN_STATIONS,
    SENSOR_APPARENT_TEMPERATURE,
    SENSOR_DEW_POINT,
    SENSOR_FOEHN_INDEX,
    SENSOR_GLOBAL_RADIATION,
    SENSOR_HUMIDITY,
    SENSOR_NITROGEN_DIOXIDE,
    SENSOR_OZONE,
    SENSOR_PM10,
    SENSOR_PM25,
    SENSOR_PRECIPITATION,
    SENSOR_PRESSURE,
    SENSOR_SNOW_DEPTH,
    SENSOR_SUNSHINE,
    SENSOR_TEMPERATURE,
    SENSOR_UV_INDEX,
    SENSOR_WIND_DIRECTION,
    SENSOR_WIND_GUST,
    SENSOR_WIND_SPEED,
)
from .coordinator import (
    MeteoSwissDataUpdateCoordinator,
    MeteoSwissForecastCoordinator,
    MeteoSwissPollenCoordinator,
    OpenMeteoDataUpdateCoordinator,
    OpenMeteoPollenCoordinator,
)
from .entity import (
    forecast_device_info,
    MeteoSwissCoordinatorEntity,
    MeteoSwissEntity,
    air_quality_device_info,
    current_weather_attribution,
    weather_device_info,
)
from .forecast_location_config import resolve_forecast_target
from .hgt_ogd_coordinator import MeteoSwissHgtCoordinator
from .forecast_summary import (
    FORECAST_ATTRIBUTION,
    FORECAST_MAX_AGE,
    ForecastMetric,
    forecast_is_fresh,
    forecast_snapshot_time,
    summarize_forecast,
)
from .panel_sensor import PanelForecastSensor
from .runtime_data import MeteoSwissConfigEntry
from .stations_map import MeteoSwissStationsMap
from .weather_data import FORECAST_TIME_ZONE, forecast_datetime, weather_number

# Retain the existing unit spelling and Recorder metadata. The supported HA
# baseline (2026.8.3) provides UnitOfIrradiance and UnitOfTime directly.
_CONCENTRATION_MICROGRAMS_PER_CUBIC_METER = "µg/m³"

# Coordinators centralize refreshes; sensor diagnostics use bounded polling.
PARALLEL_UPDATES = 1

_LOGGER = logging.getLogger(__name__)


# HA FrozenOrThawed supports mutable dataclasses at runtime.
@dataclass
class MeteoSwissSensorEntityDescription(SensorEntityDescription):  # type: ignore[misc]
    """Describes meteoswiss sensor entity."""

    value_key: str | None = None


SENSOR_DESCRIPTIONS: Final[tuple[MeteoSwissSensorEntityDescription, ...]] = (
    MeteoSwissSensorEntityDescription(
        key=SENSOR_TEMPERATURE,
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_key=SENSOR_TEMPERATURE,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_APPARENT_TEMPERATURE,
        translation_key="apparent_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_HUMIDITY,
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        value_key=SENSOR_HUMIDITY,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_WIND_SPEED,
        translation_key="wind_speed",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        value_key=SENSOR_WIND_SPEED,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_WIND_DIRECTION,
        translation_key="wind_direction",
        device_class=SensorDeviceClass.WIND_DIRECTION,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        native_unit_of_measurement="°",
        value_key=SENSOR_WIND_DIRECTION,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_PRESSURE,
        translation_key="pressure",
        device_class=SensorDeviceClass.PRESSURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPressure.HPA,
        value_key=SENSOR_PRESSURE,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_PRECIPITATION,
        translation_key="precipitation",
        device_class=SensorDeviceClass.PRECIPITATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        value_key=SENSOR_PRECIPITATION,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_WIND_GUST,
        translation_key="wind_gust",
        device_class=SensorDeviceClass.WIND_SPEED,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        value_key=SENSOR_WIND_GUST,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_DEW_POINT,
        translation_key="dew_point",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_key=SENSOR_DEW_POINT,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_SUNSHINE,
        translation_key="sunshine_duration",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_key=SENSOR_SUNSHINE,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_GLOBAL_RADIATION,
        translation_key="global_radiation",
        device_class=SensorDeviceClass.IRRADIANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfIrradiance.WATTS_PER_SQUARE_METER,
        value_key=SENSOR_GLOBAL_RADIATION,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_SNOW_DEPTH,
        translation_key="snow_depth",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        value_key=SENSOR_SNOW_DEPTH,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_FOEHN_INDEX,
        translation_key="foehn_index",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="Code",
        value_key=SENSOR_FOEHN_INDEX,
    ),
    # Soil temperature sensors removed — most SwissMetNet stations
    # (including LUZ) don't measure soil temperatures. Only a few stations
    # have probes at 5/10/20 cm depth. If needed, add back manually.
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteoSwissConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensor platform."""
    _LOGGER.debug("Setting up MeteoSwiss sensor platform")

    _remove_legacy_current_hour_precipitation_entity(hass, entry)
    coordinator = entry.runtime_data.coordinator
    station_name = entry.data.get(CONF_STATION_NAME, "Unknown")

    entities: list[SensorEntity] = [
        (MeteoSwissWindDirectionSensor if description.key == SENSOR_WIND_DIRECTION
         else MeteoSwissSensor)(coordinator, entry, description, station_name)
        for description in SENSOR_DESCRIPTIONS
    ]

    # Add pollen sensors
    pollen_coordinator = entry.runtime_data.pollen_coordinator
    if pollen_coordinator:
        from .pollen_sensor import POLLEN_SENSOR_DESCRIPTIONS, MeteoSwissPollenSensor

        for description in POLLEN_SENSOR_DESCRIPTIONS:
            entities.append(
                MeteoSwissPollenSensor(
                    pollen_coordinator, entry, description, station_name
                )
            )
        _LOGGER.debug("Added %d pollen sensors", len(POLLEN_SENSOR_DESCRIPTIONS))

    # Add air quality sensors (from pollen/AQ coordinator)
    if pollen_coordinator:
        entities.extend(
            MeteoSwissAirQualitySensor(
                pollen_coordinator, entry, description, station_name
            )
            for description in AIR_QUALITY_SENSOR_DESCRIPTIONS
        )
        _LOGGER.debug(
            "Added %d air quality sensors", len(AIR_QUALITY_SENSOR_DESCRIPTIONS)
        )

    # Add the calculated daily HGT 12/20 forecast sensor.
    if entry.runtime_data.hgt_ogd_coordinator is not None:
        entities.append(MeteoSwissMeasuredHgtSensor(entry.runtime_data.hgt_ogd_coordinator, entry, station_name))
    forecast_coordinator = entry.runtime_data.forecast_coordinator
    if forecast_coordinator:
        entities.append(MeteoSwissHeatingDegreeDaysSensor(forecast_coordinator, entry))
        entities.extend(
            MeteoSwissForecastSensor(
                forecast_coordinator, entry, description, station_name
            )
            for description in FORECAST_SENSOR_DESCRIPTIONS
        )
        _remove_legacy_season_hgt_entity(hass, entry)
        _LOGGER.debug("Added calculated HGT 12/20 forecast sensor")

    if panel_coordinator := entry.runtime_data.panel_forecast_coordinator:
        entities.extend(
            PanelForecastSensor(panel_coordinator, entry, slot, daily=daily)
            for slot in panel_coordinator.geometries
            for daily in (False, True)
        )
        energy_slots = [
            slot
            for slot, geometry in panel_coordinator.geometries.items()
            if geometry.peak_power_kwp is not None
        ]
        if energy_slots:
            entities.extend(
                PanelForecastSensor(panel_coordinator, entry, slot, daily=daily, energy=True)
                for slot in (*energy_slots, None)
                for daily in (False, True)
            )

    # Add MeteoSwiss measured pollen sensors
    ms_pollen_coordinator = entry.runtime_data.meteoswiss_pollen_coordinator
    if ms_pollen_coordinator:
        pollen_station_code = entry.options.get(
            CONF_POLLEN_STATION, DEFAULT_POLLEN_STATION
        )
        pollen_station_label = POLLEN_STATIONS.get(
            pollen_station_code, pollen_station_code
        )
        for measured_description in MS_POLLEN_SENSOR_DESCRIPTIONS:
            entities.append(
                MeteoSwissMeasuredPollenSensor(
                    ms_pollen_coordinator,
                    entry,
                    measured_description,
                    pollen_station_label,
                )
            )
        _LOGGER.debug(
            "Added %d MeteoSwiss measured pollen sensors",
            len(MS_POLLEN_SENSOR_DESCRIPTIONS),
        )

    from .stations_map import get_stations_map

    stations_map = await get_stations_map(load=False)
    async_register_shared_diagnostics(
        hass, entry, async_add_entities,
        lambda: (MeteoSwissStationsMapSensor(stations_map), MeteoSwissCacheStatsSensor()),
    )
    async_add_entities(entities)


class MeteoSwissMeasuredHgtSensor(MeteoSwissCoordinatorEntity[MeteoSwissHgtCoordinator], SensorEntity):
    """Latest official UTC-day amount; native LTS live in station-specific IDs."""

    _attr_translation_key = "hgt_measured"
    _attr_native_unit_of_measurement = "°C·d"
    _attr_suggested_display_precision = 1
    _attr_attribution = "Source: MeteoSwiss SwissMetNet OGD"

    def __init__(self, coordinator: MeteoSwissHgtCoordinator, entry: MeteoSwissConfigEntry, station_name: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_heating_degree_days_observed"
        self._attr_device_info = weather_device_info(entry.entry_id, station_name)

    @property
    def available(self) -> bool:
        return (super().available and self.coordinator.data is not None
                and 1 <= (datetime.now(UTC).date() - date.fromisoformat(self.coordinator.data["source_day"])).days <= 2)

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data["latest_value"] if self.available else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data: Mapping[str, object] = self.coordinator.data or {}
        status = ("unavailable" if not self.coordinator.last_update_success else
                  "delayed" if data and not self.available else data.get("statistics_status", "initializing"))
        return {"source": "MeteoSwiss SwissMetNet OGD", "parameter": "xno000d0", "method": "HGT 12/20",
                "value_type": "observation", "reference_time_zone": "UTC", "statistics_status": status,
                **{k: data[k] for k in ["source_day", "statistic_ids", "imported_points", "missing_points"] if k in data}}


@dataclass
class MeteoSwissForecastSensorDescription(SensorEntityDescription):  # type: ignore[misc]
    """A stable scalar prediction, not a measured historical total."""

    day_offset: int = 0
    metric: ForecastMetric = "maximum_temperature"


_FORECAST_METRICS: Final[
    tuple[tuple[ForecastMetric, SensorDeviceClass | None, str, int], ...]
] = (
    (
        "maximum_temperature",
        SensorDeviceClass.TEMPERATURE,
        UnitOfTemperature.CELSIUS,
        1,
    ),
    (
        "minimum_temperature",
        SensorDeviceClass.TEMPERATURE,
        UnitOfTemperature.CELSIUS,
        1,
    ),
    (
        "precipitation",
        SensorDeviceClass.PRECIPITATION,
        UnitOfPrecipitationDepth.MILLIMETERS,
        1,
    ),
    ("probability", None, PERCENTAGE, 0),
    ("sunshine_duration", SensorDeviceClass.DURATION, UnitOfTime.HOURS, 1),
)

_DAILY_FORECAST_DESCRIPTIONS = tuple(
    MeteoSwissForecastSensorDescription(
        key=f"forecast_{metric}_{day}",
        translation_key=f"forecast_{metric}_{day}",
        device_class=device_class,
        native_unit_of_measurement=unit,
        suggested_display_precision=precision,
        day_offset=offset,
        metric=metric,
    )
    for offset, day in ((0, "today"), (1, "tomorrow"))
    for metric, device_class, unit, precision in _FORECAST_METRICS
)


_FORECAST_OUTLOOKS: Final[tuple[tuple[str, ForecastMetric, SensorDeviceClass, str, int], ...]] = (
    (
        "forecast_global_radiation_next_hour", "shortwave_radiation",
        SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, 0,
    ),
    (
        "forecast_diffuse_radiation_next_hour", "diffuse_radiation",
        SensorDeviceClass.IRRADIANCE, UnitOfIrradiance.WATTS_PER_SQUARE_METER, 0,
    ),
    (
        "forecast_peak_wind_gust_24h", "wind_gust_speed",
        SensorDeviceClass.WIND_SPEED, UnitOfSpeed.KILOMETERS_PER_HOUR, 1,
    ),
)
FORECAST_SENSOR_DESCRIPTIONS = _DAILY_FORECAST_DESCRIPTIONS + tuple(
    MeteoSwissForecastSensorDescription(
        key=key,
        translation_key=key,
        device_class=device_class,
        native_unit_of_measurement=unit,
        suggested_display_precision=precision,
        metric=metric,
    )
    for key, metric, device_class, unit, precision in _FORECAST_OUTLOOKS
)


class MeteoSwissForecastSensor(
    MeteoSwissCoordinatorEntity[MeteoSwissForecastCoordinator], SensorEntity
):
    """Expose a forecast scalar and keep calendar/freshness boundaries current."""

    _attr_attribution = FORECAST_ATTRIBUTION
    _unrecorded_attributes = frozenset({"hourly_forecast", "daily_forecast"})
    entity_description: MeteoSwissForecastSensorDescription

    def __init__(
        self,
        coordinator: MeteoSwissForecastCoordinator,
        entry: MeteoSwissConfigEntry,
        description: MeteoSwissForecastSensorDescription,
        station_name: str,
    ) -> None:
        """Attach to the existing forecast coordinator and its named forecast device."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_{description.key}"
        self._forecast_target = resolve_forecast_target(entry.data, None, None)
        self._attr_device_info = forecast_device_info(entry.entry_id, self._forecast_target)
        self._cancel_timer: Callable[[], None] | None = None

    @property
    def available(self) -> bool:
        return super().available and forecast_is_fresh(
            self.coordinator.data, dt_util.utcnow()
        )

    @property
    def native_value(self) -> float | None:
        if not self.available:
            return None
        return summarize_forecast(
            self.coordinator.data,
            dt_util.utcnow(),
            self.entity_description.day_offset,
            self.entity_description.metric,
        )[0]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attributes = summarize_forecast(
            self.coordinator.data if self.available else [],
            dt_util.utcnow(),
            self.entity_description.day_offset,
            self.entity_description.metric,
        )[1]
        return {**attributes, **self._forecast_target.state_attributes()}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._cancel_clock)
        self._schedule_clock()

    @callback
    def _cancel_clock(self) -> None:
        if self._cancel_timer is not None:
            self._cancel_timer()
            self._cancel_timer = None

    @callback
    def _schedule_clock(self) -> None:
        """Only recompute local state; never fetch or refresh the coordinator."""
        self._cancel_clock()
        now = dt_util.utcnow()
        deadline = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        fetched = forecast_snapshot_time(self.coordinator.data)
        if fetched is not None:
            expires = fetched + FORECAST_MAX_AGE + timedelta(microseconds=1)
            if expires > now:
                deadline = min(deadline, expires)
        self._cancel_timer = async_track_point_in_utc_time(
            self.hass, self._handle_clock, deadline
        )

    @callback
    def _handle_clock(self, _now: datetime) -> None:
        self._cancel_timer = None
        self.async_write_ha_state()
        self._schedule_clock()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._schedule_clock()
        super()._handle_coordinator_update()


type _CurrentCoordinator = MeteoSwissDataUpdateCoordinator | OpenMeteoDataUpdateCoordinator


class MeteoSwissSensor(MeteoSwissCoordinatorEntity[_CurrentCoordinator], SensorEntity):
    """Representation of a meteoswiss sensor."""

    entity_description: MeteoSwissSensorEntityDescription

    def __init__(
        self,
        coordinator: _CurrentCoordinator,
        entry: MeteoSwissConfigEntry,
        description: MeteoSwissSensorEntityDescription,
        station_name: str,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        # Keep the existing description/unique key and user entity ID. Only the
        # display label differs: Open-Meteo supplies a modelled provider interval.
        self.entity_description = (
            replace(description, translation_key="precipitation_modelled")
            if description.key == SENSOR_PRECIPITATION
            and entry.data.get(CONF_DATA_SOURCE) == DATA_SOURCE_OPENMETEO
            else description
        )
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_{description.key}"
        data_source = entry.data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS)
        self._attr_device_info = weather_device_info(
            entry.entry_id, station_name, data_source=data_source
        )
        self._attr_attribution = current_weather_attribution(data_source)
        if description.key == SENSOR_APPARENT_TEMPERATURE:
            self._attr_attribution = f"Calculated locally (Steadman, shade). {self._attr_attribution}"
        self._set_current_value()

    def _current_reading(self) -> dict[str, Any] | None:
        """Keep the selected value and its measurement metadata together."""
        data = self.coordinator.data or {}
        key = self.entity_description.key
        if data.get("temperature_expired") and key in (
            SENSOR_TEMPERATURE, SENSOR_APPARENT_TEMPERATURE,
        ):
            return None
        if key == SENSOR_TEMPERATURE:
            reading: dict[str, Any] = data.get("temperature_override", data)
            return reading
        if data.get("observation_source") == APP_SOURCE:
            return None
        if key == SENSOR_APPARENT_TEMPERATURE and "temperature_override" in data:
            # A newer temperature has no matching wind and humidity yet.
            return None
        return data

    @property
    def available(self) -> bool:
        """An App temperature cannot supply an unrelated measurement."""
        return super().available and self._current_reading() is not None

    def _set_current_value(self) -> None:
        """Read one snapshot on setup and each update, including partial rows."""
        data = self._current_reading() or {}
        if self.entity_description.key == SENSOR_APPARENT_TEMPERATURE:
            self._attr_native_value = calculate_apparent_temperature(
                data.get(SENSOR_TEMPERATURE),
                data.get(SENSOR_HUMIDITY),
                data.get(SENSOR_WIND_SPEED),
            )
            return
        key = self.entity_description.value_key
        self._attr_native_value = data.get(key) if key is not None else None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from coordinator."""
        self._set_current_value()
        super()._handle_coordinator_update()

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the selected observation time and source status for diagnosis."""
        data = self._current_reading()
        if data is None:
            return {}
        source = data.get("observation_source")
        attributes = {
            "measurement_time": data.get("last_update"),
            "source_status": "current" if source == APP_SOURCE else data.get("source_status"),
            "pending_rows": data.get("pending_rows", 0),
        }
        if (
            source in ("ogd_station", "ogd_aggregate", APP_SOURCE)
            and self.coordinator.last_update_success
        ):
            attributes["observation_source"] = source
        if self.entity_description.key == SENSOR_APPARENT_TEMPERATURE:
            attributes.update(calculated=True, method="steadman_shade")
        if (
            self.entity_description.key == SENSOR_PRECIPITATION
            and "precipitation_interval_seconds" in data
        ):
            attributes["measurement_interval_seconds"] = data[
                "precipitation_interval_seconds"
            ]
        return attributes


def _statistics_owner_id(sensor: SensorEntity, entity_id: str) -> str | None:
    """Return the registry ID while this sensor still owns the inspected name."""
    registered = sensor.registry_entry
    if registered is None or registered.entity_id != entity_id:
        return None
    current = er.async_get(sensor.hass).async_get(entity_id)
    return registered.id if current is not None and current.id == registered.id else None


class MeteoSwissWindDirectionSensor(MeteoSwissSensor):
    """Keep the existing sensor ID and separate incompatible old averages."""

    def __init__(
        self,
        coordinator: _CurrentCoordinator,
        entry: MeteoSwissConfigEntry,
        description: MeteoSwissSensorEntityDescription,
        station_name: str,
    ) -> None:
        super().__init__(coordinator, entry, description, station_name)
        self._entry = entry
        self.entity_description = replace(description, state_class=None)
        self._wind_statistics_status = "pending"
        self._wind_statistics_archive: str | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        from .repair_issues import async_sync_wind_statistics_issue

        self.async_on_remove(
            lambda: async_sync_wind_statistics_issue(self.hass, self._entry, False)
        )
        self.async_on_remove(async_at_started(self.hass, self._start_statistics))

    @property
    def state_class(self) -> SensorStateClass | None:
        """The preparation transition must not cache the initial None value."""
        return self.entity_description.state_class

    @property
    def native_value(self) -> float | None:
        """Calm wind has no direction; do not turn invalid values into north."""
        if weather_number((self.coordinator.data or {}).get(SENSOR_WIND_SPEED), 0) == 0:
            return None
        return weather_number(self._attr_native_value, 0, 360)

    @callback
    def _start_statistics(self, hass: HomeAssistant) -> None:
        self._statistics_task = self._entry.async_create_background_task(
            hass, self._prepare_statistics(), "MeteoSwiss wind statistics"
        )

    async def _prepare_statistics(self) -> None:
        from .repair_issues import async_sync_wind_statistics_issue
        from .wind_statistics import async_prepare_wind_statistics

        entity_id = self.entity_id
        owner_id = _statistics_owner_id(self, entity_id)
        if owner_id is None:
            return
        self.entity_description = replace(self.entity_description, state_class=None)
        self._wind_statistics_status = "pending"
        self.async_write_ha_state()
        try:
            result = await async_prepare_wind_statistics(
                self.hass, entity_id, owner_id
            )
        except Exception as err:
            # Cancellation propagates; error details may contain private paths.
            _LOGGER.warning("Wind statistics preparation failed (%s)", type(err).__name__)
            result = None
        if _statistics_owner_id(self, entity_id) != owner_id:
            return
        if result is None:
            self._wind_statistics_status = "blocked"
        else:
            self._wind_statistics_archive = result.archive_id
            self._wind_statistics_status = "ready" if result.ready else "blocked"
            if result.ready:
                self.entity_description = replace(
                    self.entity_description, state_class=SensorStateClass.MEASUREMENT_ANGLE
                )
        async_sync_wind_statistics_issue(
            self.hass, self._entry, self._wind_statistics_status == "blocked"
        )
        er.async_get(self.hass).async_update_entity(
            self.entity_id, capabilities=self.capability_attributes
        )
        self.async_write_ha_state()

        if self._wind_statistics_status == "ready":
            from .forecast_statistics import async_refresh_statistics_issues

            try:
                await async_refresh_statistics_issues(self.hass)
            except Exception as err:
                _LOGGER.warning("Statistics issue refresh failed (%s)", type(err).__name__)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            **super().extra_state_attributes,
            "wind_statistics_status": self._wind_statistics_status,
            "arithmetic_statistics_archive": self._wind_statistics_archive,
        }


class MeteoSwissStationsMapSensor(MeteoSwissEntity, SensorEntity):
    """Representation of a meteoswiss stations map sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "stations_map"

    def __init__(self, stations_map: MeteoSwissStationsMap) -> None:
        """Initialize stations map sensor."""
        self._stations_map = stations_map
        self._attr_unique_id = f"{DOMAIN}_stations_map"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, "stations_map")},
            translation_key="stations_map",
            manufacturer="MeteoSwiss",
            model="SwissMetNet",
        )
        self._attr_native_value = None
        self._attr_available = False

    @property
    def available(self) -> bool:
        """Retained metadata must not imply a current reachable catalogue."""
        return self._attr_available and self._stations_map.data_status == "current"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Evaluate freshness on read, including expiry between polls."""
        return {
            **(self._attr_extra_state_attributes or {}),
            "catalogue_status": self._stations_map.get_status(),
        }

    async def async_update(self) -> None:
        """Update stations map."""
        _LOGGER.debug("Updating stations map")

        await self._stations_map.load_stations(
            session=async_get_clientsession(self.hass)
        )
        stations = self._stations_map.get_all_stations()
        self._attr_available = self._stations_map.data_status == "current"

        # Update native value with station count
        self._attr_native_value = f"{len(stations)} stations" if stations else None
        self._attr_extra_state_attributes = {
            "station_count": len(stations),
            "stations": [s.to_dict() for s in stations[:20]],  # Limit to first 20
            "geojson": self._stations_map.to_geojson(),
            "picture_elements_config": self._stations_map.to_picture_elements_config(),
        }

        _LOGGER.debug("Stations map updated: %d stations", len(stations))


class MeteoSwissCacheStatsSensor(MeteoSwissEntity, SensorEntity):
    """Representation of cache statistics sensor."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_translation_key = "cache_stats"

    def __init__(self) -> None:
        """Initialize cache stats sensor."""
        self._attr_unique_id = f"{DOMAIN}_cache_stats"
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, "cache_stats")},
            translation_key="cache_stats",
            manufacturer="MeteoSwiss",
            model="Intelligent Caching",
        )
        self._attr_native_value = "Running"

    async def async_update(self) -> None:
        """Update cache statistics."""
        _LOGGER.debug("Updating cache statistics")

        stats = get_all_cache_stats()

        # Calculate overall hit rate
        total_hits = sum(values["hits"] for values in stats.values())
        total_misses = sum(values["misses"] for values in stats.values())
        total_requests = total_hits + total_misses
        overall_hit_rate = (
            (total_hits / total_requests * 100) if total_requests > 0 else 0.0
        )

        self._attr_native_value = f"{overall_hit_rate:.1f}% hit rate"
        self._attr_extra_state_attributes = {
            "overall_hit_rate": round(overall_hit_rate, 2),
            "current_weather": stats["current_weather"],
            "forecast": stats["forecast"],
            "stations": stats["stations"],
        }


# --------------------------------------------------------------------------- #
# Air Quality Sensors (from Open-Meteo Air Quality API)                       #
# --------------------------------------------------------------------------- #

AIR_QUALITY_SENSOR_DESCRIPTIONS: Final[
    tuple[MeteoSwissSensorEntityDescription, ...]
] = (
    MeteoSwissSensorEntityDescription(
        key=SENSOR_PM25,
        translation_key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=_CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        value_key=SENSOR_PM25,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_PM10,
        translation_key="pm10",
        device_class=SensorDeviceClass.PM10,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=_CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        value_key=SENSOR_PM10,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_NITROGEN_DIOXIDE,
        translation_key="nitrogen_dioxide",
        device_class=SensorDeviceClass.NITROGEN_DIOXIDE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=_CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        value_key=SENSOR_NITROGEN_DIOXIDE,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_OZONE,
        translation_key="ozone",
        device_class=SensorDeviceClass.OZONE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=_CONCENTRATION_MICROGRAMS_PER_CUBIC_METER,
        value_key=SENSOR_OZONE,
    ),
    MeteoSwissSensorEntityDescription(
        key=SENSOR_UV_INDEX,
        translation_key="uv_index",
        device_class=None,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement="UV Index",
        value_key="uv_index",
    ),
)


class MeteoSwissAirQualitySensor(
    MeteoSwissCoordinatorEntity[OpenMeteoPollenCoordinator], SensorEntity
):
    """Representation of a MeteoSwiss air quality sensor."""

    entity_description: MeteoSwissSensorEntityDescription

    def __init__(
        self,
        coordinator: OpenMeteoPollenCoordinator,
        entry: MeteoSwissConfigEntry,
        description: MeteoSwissSensorEntityDescription,
        station_name: str,
    ) -> None:
        """Initialize air quality sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_{description.key}"
        self._attr_device_info = air_quality_device_info(entry.entry_id)
        self._attr_attribution = OPENMETEO_AIR_QUALITY_ATTRIBUTION

    @property
    def available(self) -> bool:
        """A separate UV failure must not change healthy AQ availability."""
        return super().available and (
            self.entity_description.value_key != "uv_index"
            or (self.coordinator.data or {}).get("uv_available", True)
        )

    @property
    def native_value(self) -> float | None:
        """Read the current value on initial add as well as later updates."""
        value_key = self.entity_description.value_key
        if self.coordinator.data is None or value_key is None:
            return None
        return self.coordinator.data.get(value_key)


# --------------------------------------------------------------------------- #
# Heating Degree Days (Heizgradtage)                                          #
# --------------------------------------------------------------------------- #

HGT_ATTRIBUTION = "Calculated from MeteoSwiss ICON Seamless forecast via Open-Meteo"


def _daily_mean_for_date(
    forecast_data: list[dict[str, Any]],
    day: str,
) -> float | None:
    # Return Open-Meteo's native full-calendar-day mean for a date.
    for entry_data in forecast_data:
        timestamp = forecast_datetime(entry_data.get("datetime"))
        local_day = entry_data.get("local_date") or (
            timestamp.astimezone(FORECAST_TIME_ZONE).date().isoformat()
            if timestamp
            else None
        )
        if local_day != day:
            continue
        daily_mean = weather_number(entry_data.get("daily_temperature_mean"))
        if daily_mean is not None:
            return daily_mean
    return None


def _remove_legacy_current_hour_precipitation_entity(
    hass: HomeAssistant,
    entry: MeteoSwissConfigEntry,
) -> None:
    """Retire only this entry's unsupported derived sum; never purge statistics."""
    registry = er.async_get(hass)
    unique_id = f"{DOMAIN}_{entry.entry_id}_{LEGACY_PRECIPITATION_CURRENT_HOUR}"
    if entity_id := registry.async_get_entity_id("sensor", DOMAIN, unique_id):
        registry.async_remove(entity_id)
        _LOGGER.info("Removed retired derived current-hour precipitation entity")


def _remove_legacy_season_hgt_entity(
    hass: HomeAssistant,
    entry: MeteoSwissConfigEntry,
) -> None:
    # Remove the old forecast-only season value because it was not a true total.
    registry = er.async_get(hass)
    unique_id = f"{DOMAIN}_{entry.entry_id}_season_hgt"
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    if entity_id is not None:
        registry.async_remove(entity_id)
        _LOGGER.info("Removed legacy forecast-only season HGT entity")


class MeteoSwissHeatingDegreeDaysSensor(
    MeteoSwissCoordinatorEntity[MeteoSwissForecastCoordinator], SensorEntity
):
    """Calculated HGT 12/20 for today from the location-based forecast."""

    def __init__(
        self,
        forecast_coordinator: MeteoSwissForecastCoordinator,
        entry: MeteoSwissConfigEntry,
    ) -> None:
        super().__init__(forecast_coordinator)
        self._entry = entry
        self._hgt_statistics_status = "pending"
        self._hgt_statistics_archive: str | None = None
        self._hgt_clock_active = False
        self._hgt_clock_generation = 0
        self._hgt_clock_cancel: Callable[[], None] | None = None
        self._forecast_target = resolve_forecast_target(entry.data, None, None)
        self._attr_unique_id = f"{DOMAIN}_{entry.entry_id}_heating_degree_days"
        self._attr_device_info = forecast_device_info(entry.entry_id, self._forecast_target)
        self._attr_attribution = HGT_ATTRIBUTION
        self.entity_description = SensorEntityDescription(
            key="heating_degree_days",
            translation_key="heating_degree_days",
            # A full-day prediction is neither a temperature nor a measurement.
            # Keep its existing unit/identity, without generating measured LTS.
            device_class=None,
            state_class=None,
            native_unit_of_measurement="°C·d",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._hgt_clock_active = True
        self.async_on_remove(self._stop_hgt_clock)
        self._schedule_hgt_clock()
        from .repair_issues import async_sync_hgt_statistics_issue
        from .hgt_cleanup import SIGNAL
        from homeassistant.helpers.dispatcher import async_dispatcher_connect

        @callback
        def cleaned(entry_id: str) -> None:
            if entry_id == self._entry.entry_id:
                # Cleanup has already verified absence and refreshed Core issues.
                # Cancel only this entity's old waiter so it cannot restore stale
                # cached diagnostics after the confirmed deletion.
                if task := getattr(self, "_hgt_statistics_task", None):
                    task.cancel()
                self._hgt_statistics_archive = None
                self._hgt_statistics_status = "ready"
                async_sync_hgt_statistics_issue(self.hass, self._entry, False)
                self.async_write_ha_state()

        self.async_on_remove(async_dispatcher_connect(self.hass, SIGNAL, cleaned))

        self.async_on_remove(
            lambda: async_sync_hgt_statistics_issue(self.hass, self._entry, False)
        )
        self.async_on_remove(async_at_started(self.hass, self._start_hgt_statistics))

    @callback
    def _cancel_hgt_clock(self) -> None:
        """Cancel the entity's local calendar callback and invalidate old work."""
        self._hgt_clock_generation += 1
        if self._hgt_clock_cancel is not None:
            self._hgt_clock_cancel()
            self._hgt_clock_cancel = None

    @callback
    def _stop_hgt_clock(self) -> None:
        self._hgt_clock_active = False
        self._cancel_hgt_clock()

    @callback
    def _schedule_hgt_clock(self) -> None:
        """Publish the retained forecast's new Swiss date without fetching data."""
        self._cancel_hgt_clock()
        if (
            not self._hgt_clock_active
            or not self.coordinator.last_update_success
            or not self.coordinator.data
        ):
            return
        local_now = dt_util.utcnow().astimezone(FORECAST_TIME_ZONE)
        midnight = (local_now + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        self._hgt_clock_cancel = async_track_point_in_utc_time(
            self.hass,
            partial(self._handle_hgt_clock, self._hgt_clock_generation),
            midnight,
        )

    @callback
    def _handle_hgt_clock(self, generation: int, _now: datetime) -> None:
        if not self._hgt_clock_active or generation != self._hgt_clock_generation:
            return
        self._hgt_clock_cancel = None
        self.async_write_ha_state()
        self._schedule_hgt_clock()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._schedule_hgt_clock()
        super()._handle_coordinator_update()

    @callback
    def _start_hgt_statistics(self, hass: HomeAssistant) -> None:
        self._hgt_statistics_task = self._entry.async_create_background_task(
            hass, self._prepare_hgt_statistics(), "MeteoSwiss HGT statistics archive"
        )

    async def _prepare_hgt_statistics(self) -> None:
        from .forecast_statistics import (
            async_prepare_hgt_statistics, async_refresh_statistics_issues,
        )
        from .repair_issues import async_sync_hgt_statistics_issue

        entity_id = self.entity_id
        owner_id = _statistics_owner_id(self, entity_id)
        if owner_id is None:
            return
        self._hgt_statistics_status = "pending"
        self.async_write_ha_state()
        try:
            result = await async_prepare_hgt_statistics(
                self.hass, entity_id, owner_id
            )
            if _statistics_owner_id(self, entity_id) != owner_id:
                return
            self._hgt_statistics_archive = result.archive_id
            if result.ready:
                await async_refresh_statistics_issues(self.hass)
            self._hgt_statistics_status = "ready" if result.ready else "blocked"
        except Exception as err:
            _LOGGER.warning("HGT statistics archival failed (%s)", type(err).__name__)
            self._hgt_statistics_status = "blocked"
        if _statistics_owner_id(self, entity_id) != owner_id:
            return
        async_sync_hgt_statistics_issue(
            self.hass, self._entry, self._hgt_statistics_status == "blocked"
        )
        self.async_write_ha_state()

    def _daily_mean(self) -> float | None:
        today = dt_util.utcnow().astimezone(FORECAST_TIME_ZONE).date().isoformat()
        return _daily_mean_for_date(self.coordinator.data or [], today)

    @property
    def native_value(self) -> float | None:
        """Read today's full-day mean on initial add and every state write."""
        hgt = calculate_heating_degree_days(self._daily_mean())
        return round(hgt, 1) if hgt is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        diagnostics = {
            "hgt_statistics_status": self._hgt_statistics_status,
            "hgt_legacy_cleanup_required": self._hgt_statistics_archive is not None,
            "forecast_statistics_archive": self._hgt_statistics_archive,
        }
        if not self.coordinator.data:
            return {**self._forecast_target.state_attributes(), **diagnostics}
        attributes = {
            "method": "HGT 12/20",
            "source": "MeteoSwiss ICON Seamless via Open-Meteo",
            **self._forecast_target.state_attributes(),
            **diagnostics,
        }
        daily_mean = self._daily_mean()
        if daily_mean is not None:
            attributes.update(
                daily_mean_temperature=round(daily_mean, 1),
                heating_day_threshold=HEATING_THRESHOLD,
                reference_indoor_temperature=HEATING_REFERENCE_TEMPERATURE,
                value_type="forecast",
            )
        return attributes


# --------------------------------------------------------------------------- #
# MeteoSwiss Measured Pollen Sensors                                          #
# --------------------------------------------------------------------------- #


@dataclass
class MS_PollenSensorDescription(SensorEntityDescription):  # type: ignore[misc]
    """Describes a MeteoSwiss measured pollen sensor."""

    pollen_type: str = ""
    pollen_type_name: str = ""


MS_POLLEN_SENSOR_DESCRIPTIONS: Final[tuple[MS_PollenSensorDescription, ...]] = (
    MS_PollenSensorDescription(
        key="ms_pollen_birch",
        translation_key="ms_pollen_birch",
        name="Birch Pollen (Measured)",
        pollen_type="birch",
        pollen_type_name="Birch",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_alder",
        translation_key="ms_pollen_alder",
        name="Alder Pollen (Measured)",
        pollen_type="alder",
        pollen_type_name="Alder",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_hazel",
        translation_key="ms_pollen_hazel",
        name="Hazel Pollen (Measured)",
        pollen_type="hazel",
        pollen_type_name="Hazel",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_grass",
        translation_key="ms_pollen_grass",
        name="Grass Pollen (Measured)",
        pollen_type="grass",
        pollen_type_name="Grass",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_beech",
        translation_key="ms_pollen_beech",
        name="Beech Pollen (Measured)",
        pollen_type="beech",
        pollen_type_name="Beech",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_ash",
        translation_key="ms_pollen_ash",
        name="Ash Pollen (Measured)",
        pollen_type="ash",
        pollen_type_name="Ash",
    ),
    MS_PollenSensorDescription(
        key="ms_pollen_oak",
        translation_key="ms_pollen_oak",
        name="Oak Pollen (Measured)",
        pollen_type="oak",
        pollen_type_name="Oak",
    ),
)


class MeteoSwissMeasuredPollenSensor(
    MeteoSwissCoordinatorEntity[MeteoSwissPollenCoordinator], SensorEntity
):
    """Representation of a MeteoSwiss measured pollen sensor."""

    def __init__(
        self,
        coordinator: MeteoSwissPollenCoordinator,
        entry: MeteoSwissConfigEntry,
        description: MS_PollenSensorDescription,
        pollen_station_label: str,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = (
            f"{DOMAIN}_{entry.entry_id}_ms_pollen_{description.pollen_type}"
        )
        self._attr_device_info = DeviceInfo(
            entry_type=DeviceEntryType.SERVICE,
            identifiers={(DOMAIN, f"ms_pollen_{entry.entry_id}")},
            translation_key="measured_pollen",
            translation_placeholders={"station": str(pollen_station_label)},
            manufacturer="MeteoSwiss",
            model="Pollen Station",
        )
        self._attr_attribution = "Source: MeteoSwiss ogd-pollen"
        self._pollen_type = description.pollen_type
        self._pollen_type_name = description.pollen_type_name

    @property
    def native_value(self) -> int | None:
        """Read measured counts without waiting for a second refresh."""
        pollen_data = (self.coordinator.data or {}).get(self._pollen_type)
        return pollen_data.get("current") if isinstance(pollen_data, dict) else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Keep attributes aligned with the current source response."""
        data = self.coordinator.data or {}
        attributes = {
            "pollen_type": self._pollen_type,
            "pollen_type_name": self._pollen_type_name,
            "station": data.get("station_id", ""),
        }
        pollen_data = data.get(self._pollen_type)
        if isinstance(pollen_data, dict):
            attributes.update(
                {
                    "unit": pollen_data.get("unit", "No/m³"),
                    "source": pollen_data.get("source", "MeteoSwiss measured"),
                    "history_24h": pollen_data.get("history_24h", []),
                    "last_update": data.get("last_update", ""),
                }
            )
        return attributes
