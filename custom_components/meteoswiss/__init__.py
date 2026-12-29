"""The meteoswiss integration."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Coroutine
from typing import Any

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import AnyDeviceEntry
from homeassistant.helpers.typing import ConfigType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .alerts import MeteoSwissAlertsAPI
from .const import (
    CONF_DATA_SOURCE,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_POLLEN_STATION,
    CONF_POSTAL_CODE,
    CONF_STATION_ID,
    CONF_UPDATE_INTERVAL,
    DATA_SOURCE_METEOSWISS,
    DATA_SOURCE_OPENMETEO,
    DEFAULT_POLLEN_STATION,
    DEFAULT_UPDATE_INTERVAL_SEC,
    DOMAIN,
)
from .coordinator import (
    MeteoSwissAlertsCoordinator,
    MeteoSwissDataUpdateCoordinator,
    MeteoSwissForecastCoordinator,
    MeteoSwissHourlyPrecipitationCoordinator,
    MeteoSwissPollenCoordinator,
    MeteoSwissStationConditionCoordinator,
    OpenMeteoDataUpdateCoordinator,
    OpenMeteoPollenCoordinator,
    PanelForecastCoordinator,
)
from .device_removal import DeviceRemovalStatus, async_device_removal_status
from .forecast_location_config import resolve_forecast_target
from .hgt_cleanup import async_clear_cleanup_issue, async_setup_cleanup
from .hgt_ogd import HgtError
from .hgt_ogd_coordinator import MeteoSwissHgtCoordinator
from .hgt_ogd_manager import async_clear_retired_issue_placeholders, get_hgt_manager
from .localization import async_load_warning_labels
from .panel_forecast import (
    CONF_PANEL_INVERTER_POWER,
    CONF_PANEL_LOSS_PERCENT,
    DEFAULT_PANEL_LOSS_PERCENT,
    panel_geometries,
)
from .panel_shading import CONF_PANEL_SHADING_PROFILE
from .panel_temperature import temperature_model
from .precipitation import (
    ARCHIVE_LOOKBACK_MONTHS,
    ARCHIVE_UPDATE_INTERVAL,
    InvalidPrecipitationConfiguration,
)
from .repair_issues import (
    async_clear_forecast_location_issue,
    async_sync_forecast_location_issue,
)
from .runtime_data import MeteoSwissConfigEntry, MeteoSwissRuntimeData
from .http import OGD_HOST, async_get_bytes
from .station_reserve import (
    AGGREGATE_URL,
    APP_HOST,
    APP_URL,
    CONF_STATION_RESERVE_APP_TEMPERATURE,
    MAX_APP_BYTES,
    CONF_STATION_RESERVE_FALLBACK,
    CONF_STATION_RESERVE_SHADOW,
    MAX_AGGREGATE_BYTES,
    AggregateReading,
    SharedAggregate,
    parse_aggregate,
    parse_app_temperatures,
)
from .weather_data import weather_number

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.WEATHER,
    Platform.BINARY_SENSOR,
]


def _get_base_coordinates(
    hass: HomeAssistant,
    entry: MeteoSwissConfigEntry,
    data_source: str,
) -> tuple[float, float]:
    """Retain legacy current/AQ/pollen coordinates independently of new forecasts."""
    if data_source == DATA_SOURCE_METEOSWISS:
        # Observations are station-based. Legacy forecast and modelled AQ/pollen
        # base coordinates come from the Home Assistant installation location.
        return hass.config.latitude, hass.config.longitude

    latitude = entry.data.get(CONF_LATITUDE)
    longitude = entry.data.get(CONF_LONGITUDE)

    # Open-Meteo entries are explicitly location-based. Fall back to the
    # Home Assistant location only for older/incomplete entries.
    if latitude is None:
        latitude = hass.config.latitude
    if longitude is None:
        longitude = hass.config.longitude

    return latitude, longitude


async def _async_refresh_optional_coordinators(
    *coordinators: DataUpdateCoordinator[Any],
) -> None:
    """Refresh optional coordinators without delaying config entry setup."""
    await asyncio.gather(
        *(coordinator.async_refresh() for coordinator in coordinators),
        return_exceptions=True,
    )


async def _async_refresh_current_weather(coordinator: DataUpdateCoordinator[Any]) -> None:
    """Allow independent sources to start during a current-weather data failure."""
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady as err:
        failure = err.__cause__
        if not isinstance(failure, UpdateFailed) or failure.translation_domain != DOMAIN:
            raise
        _LOGGER.warning(
            "Current weather is temporarily unavailable during setup. "
            "Starting the other data sources. %s",
            failure,
        )


def _keep_coordinator_polling[T](
    entry: MeteoSwissConfigEntry,
    coordinator: DataUpdateCoordinator[T],
) -> None:
    """Keep a coordinator without entity listeners polling until unload."""
    entry.async_on_unload(coordinator.async_add_listener(lambda: None))


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Minimize old notice metadata before HA exposes this domain's diagnostics."""
    async_clear_retired_issue_placeholders(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MeteoSwissConfigEntry) -> bool:
    """Set up MeteoSwiss integration from a config entry."""
    _LOGGER.info("Setting up MeteoSwiss integration")

    hass.data.setdefault(DOMAIN, {})
    # HA owns this verified-TLS session, including when initial setup fails.
    # Coordinators borrow it and must never close it themselves.
    shared_session = async_get_clientsession(hass)

    # Create coordinator based on data source
    update_interval = entry.options.get(
        CONF_UPDATE_INTERVAL,
        entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_SEC),
    )
    data_source = entry.data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS)
    post_code = entry.data.get(CONF_POSTAL_CODE)
    lat, lon = _get_base_coordinates(hass, entry, data_source)
    forecast_target = resolve_forecast_target(entry.data, lat, lon)
    async_sync_forecast_location_issue(hass, entry)
    station_condition_coordinator = None
    if forecast_target.status == "invalid":
        _LOGGER.error(
            "Saved forecast location is invalid; forecast disabled until reconfigured"
        )

    coordinator: MeteoSwissDataUpdateCoordinator | OpenMeteoDataUpdateCoordinator
    station_id: str | None = None
    if data_source == DATA_SOURCE_OPENMETEO:
        # Alternative modelled current conditions; ICON forecasts stay separate.
        coordinator = OpenMeteoDataUpdateCoordinator(
            hass,
            latitude=lat,
            longitude=lon,
            update_interval=update_interval,
            session=shared_session,
        )
        _LOGGER.debug("Using Open-Meteo current conditions")

        forecast_coordinator = MeteoSwissForecastCoordinator(
            hass,
            latitude=forecast_target.latitude,
            longitude=forecast_target.longitude,
            elevation=forecast_target.elevation,
            post_code=post_code,
            update_interval=3600,
            session=shared_session,
        )
        hourly_precipitation_coordinator = None
        precipitation_archive_coordinator = None

    else:
        # Use MeteoSwiss API for current weather
        station_id = entry.data[CONF_STATION_ID]
        reserve: SharedAggregate | None = None
        reserve_task: Callable[[Coroutine[Any, Any, None]], asyncio.Task[None]] | None = None
        regular_station = data_source == DATA_SOURCE_METEOSWISS and update_interval == 600
        reserve_fallback = (
            regular_station and entry.options.get(CONF_STATION_RESERVE_FALLBACK) is True
        )
        shadow = regular_station and entry.options.get(CONF_STATION_RESERVE_SHADOW) is True
        if reserve_fallback or shadow:
            async def fetch_aggregate() -> dict[str, AggregateReading]:
                body = await async_get_bytes(
                    shared_session, AGGREGATE_URL, host=OGD_HOST,
                    max_bytes=MAX_AGGREGATE_BYTES,
                )
                return await hass.async_add_executor_job(parse_aggregate, body)

            reserve = hass.data[DOMAIN].setdefault(
                "station_reserve_aggregate", SharedAggregate(fetch_aggregate)
            )

            def create_reserve_task(coro: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
                return entry.async_create_background_task(
                    hass, coro, "MeteoSwiss station reserve shadow"
                )

            if not reserve_fallback:
                reserve_task = create_reserve_task

        app_reserve: SharedAggregate | None = None
        if reserve_fallback and entry.options.get(CONF_STATION_RESERVE_APP_TEMPERATURE) is True:
            async def fetch_app() -> dict[str, AggregateReading]:
                body = await async_get_bytes(
                    shared_session, APP_URL, host=APP_HOST, max_bytes=MAX_APP_BYTES,
                )
                return await hass.async_add_executor_job(parse_app_temperatures, body)

            app_reserve = hass.data[DOMAIN].setdefault(
                "station_reserve_app", SharedAggregate(fetch_app)
            )

        coordinator = MeteoSwissDataUpdateCoordinator(
            hass,
            station_id=station_id,
            update_interval=update_interval,
            session=shared_session,
            reserve=reserve,
            reserve_task=reserve_task,
            reserve_fallback=reserve_fallback,
            app_reserve=app_reserve,
        )
        _LOGGER.debug("Using MeteoSwiss station observations")
        station_condition_coordinator = MeteoSwissStationConditionCoordinator(
            hass, station_id=station_id, session=shared_session
        )

        # Forecasts are location-based and intentionally independent from
        # the selected observation station.
        forecast_coordinator = MeteoSwissForecastCoordinator(
            hass,
            station_id=station_id,
            latitude=forecast_target.latitude,
            longitude=forecast_target.longitude,
            elevation=forecast_target.elevation,
            post_code=post_code,
            update_interval=3600,
            session=shared_session,
        )
        _LOGGER.debug("Forecast coordinator configured independently of observations")
        hourly_precipitation_coordinator = None
        precipitation_archive_coordinator = None
        if "recorder" in hass.config.components:
            try:
                hourly_precipitation_coordinator = MeteoSwissHourlyPrecipitationCoordinator(
                    hass,
                    station_id=station_id,
                    session=shared_session,
                )
                precipitation_archive_coordinator = (
                    MeteoSwissHourlyPrecipitationCoordinator(
                        hass,
                        station_id=station_id,
                        session=shared_session,
                        asset_periods=("historical", "recent"),
                        update_interval=ARCHIVE_UPDATE_INTERVAL,
                        lookback_months=ARCHIVE_LOOKBACK_MONTHS,
                    )
                )
            except InvalidPrecipitationConfiguration:
                hourly_precipitation_coordinator = None
                precipitation_archive_coordinator = None
                _LOGGER.warning(
                    "Official hourly precipitation source configuration is invalid; "
                    "optional imports are unavailable"
                )

    await _async_refresh_current_weather(coordinator)

    hgt_ogd_coordinator = None
    if station_id is not None and "recorder" in hass.config.components:
        try:
            hgt_ogd_coordinator = MeteoSwissHgtCoordinator(hass, entry, station_id, shared_session)
        except HgtError:
            _LOGGER.warning("Official HGT needs a valid observation-station identity")

    # Create alerts API and coordinator
    alerts_api = MeteoSwissAlertsAPI(session=shared_session, postal_code=post_code)

    alerts_coordinator = MeteoSwissAlertsCoordinator(
        hass,
        alerts_api=alerts_api,
        update_interval=600,  # 10 minutes
        warning_labels=await async_load_warning_labels(hass),
    )

    # Create pollen API and coordinator (using Open-Meteo Air Quality API)

    # AQ/pollen retain their existing base coordinates, independent of a new POI.
    pollen_coordinator = OpenMeteoPollenCoordinator(
        hass,
        latitude=lat,
        longitude=lon,
        update_interval=1800,  # 30 minutes
        session=shared_session,
    )

    # Create MeteoSwiss measured pollen coordinator
    pollen_station = entry.options.get(CONF_POLLEN_STATION, DEFAULT_POLLEN_STATION)
    meteoswiss_pollen_coordinator = MeteoSwissPollenCoordinator(
        hass,
        station_id=pollen_station,
        update_interval=3600,  # 1 hour
        session=shared_session,
    )
    panels = panel_geometries(entry.options)
    panel_losses = weather_number(entry.options.get(CONF_PANEL_LOSS_PERCENT), 0, 100)
    panel_forecast_coordinator = (
        PanelForecastCoordinator(
            hass,
            shared_session,
            forecast_target,
            panels,
            loss_percent=DEFAULT_PANEL_LOSS_PERCENT if panel_losses is None else panel_losses,
            shading_profile=entry.options.get(CONF_PANEL_SHADING_PROFILE),
            temperature=temperature_model(entry.options),
            inverter_power_kw=weather_number(
                entry.options.get(CONF_PANEL_INVERTER_POWER), 0
            ) or None,
        )
        if panels and forecast_target.status != "invalid"
        else None
    )

    entry.runtime_data = MeteoSwissRuntimeData(
        coordinator=coordinator,
        forecast_coordinator=forecast_coordinator,
        station_condition_coordinator=station_condition_coordinator,
        alerts_coordinator=alerts_coordinator,
        pollen_coordinator=pollen_coordinator,
        meteoswiss_pollen_coordinator=meteoswiss_pollen_coordinator,
        hourly_precipitation_coordinator=hourly_precipitation_coordinator,
        precipitation_archive_coordinator=precipitation_archive_coordinator,
        hgt_ogd_coordinator=hgt_ogd_coordinator,
        data_source=data_source,
        session=shared_session,
        forecast_target=forecast_target,
        panel_forecast_coordinator=panel_forecast_coordinator,
    )

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    async_setup_cleanup(hass, entry)

    # Refresh optional data in parallel after entities are registered
    optional_coordinators: list[DataUpdateCoordinator[Any]] = [
        forecast_coordinator,
        alerts_coordinator,
        pollen_coordinator,
        meteoswiss_pollen_coordinator,
    ]
    if station_condition_coordinator is not None:
        optional_coordinators.append(station_condition_coordinator)
    if panel_forecast_coordinator is not None:
        optional_coordinators.append(panel_forecast_coordinator)
        # The Energy dashboard can use forecasts with all panel sensors disabled.
        if any(plane.peak_power_kwp is not None for plane in panels.values()):
            _keep_coordinator_polling(entry, panel_forecast_coordinator)
    if hourly_precipitation_coordinator is not None:
        optional_coordinators.append(hourly_precipitation_coordinator)
        # External Recorder statistics have no CoordinatorEntity listener.
        # DataUpdateCoordinator only schedules periodic refreshes while at
        # least one listener is registered.
        _keep_coordinator_polling(entry, hourly_precipitation_coordinator)
    if precipitation_archive_coordinator is not None:
        optional_coordinators.append(precipitation_archive_coordinator)
        _keep_coordinator_polling(entry, precipitation_archive_coordinator)
    if hgt_ogd_coordinator is not None:
        optional_coordinators.append(hgt_ogd_coordinator)
        _keep_coordinator_polling(entry, hgt_ogd_coordinator)

    entry.async_create_background_task(
        hass,
        _async_refresh_optional_coordinators(*optional_coordinators),
        "MeteoSwiss optional initial refresh",
    )

    # Update listeners for reload
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_migrate_entry(
    hass: HomeAssistant, entry: MeteoSwissConfigEntry
) -> bool:
    """Move the legacy polling setting to options without changing its value.

    Schema 1.2 remains readable by 8.2.0: its runtime already prefers options.
    New entries need no saved interval and use the developer-selected default.
    """
    if entry.version != 1:
        return False
    if entry.minor_version < 2:
        data = dict(entry.data)
        options = dict(entry.options)
        if CONF_UPDATE_INTERVAL in data:
            options.setdefault(CONF_UPDATE_INTERVAL, data.pop(CONF_UPDATE_INTERVAL))
        hass.config_entries.async_update_entry(
            entry, data=data, options=options, minor_version=2
        )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MeteoSwissConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.debug("Unloading MeteoSwiss integration")

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok and entry.disabled_by is not None:
        async_clear_forecast_location_issue(hass, entry)

    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: MeteoSwissConfigEntry) -> None:
    """Remove an obsolete repair even when the entry never finished setup."""
    async_clear_forecast_location_issue(hass, entry)
    async_clear_cleanup_issue(hass, entry.entry_id)
    await get_hgt_manager(hass).async_entry_removed(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: MeteoSwissConfigEntry, device_entry: AnyDeviceEntry
) -> bool:
    """Allow only a user-confirmed, empty group for an entry that no longer exists."""
    return (
        async_device_removal_status(hass, entry, device_entry)
        is DeviceRemovalStatus.EMPTY_RETIRED_GROUP
    )


async def async_reload_entry(hass: HomeAssistant, entry: MeteoSwissConfigEntry) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)
