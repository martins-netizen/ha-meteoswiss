"""Data update coordinator for MeteoSwiss."""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import math
from datetime import UTC, datetime, timedelta
from collections.abc import Callable, Coroutine
from typing import Any
from urllib.parse import urlencode

import aiohttp
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from . import app_temperature as app_temp
from .alerts import MeteoSwissAlertsAPI, WeatherAlert
from .cache import get_current_weather_cache, get_forecast_cache
from .const import (
    API_BASE,
    DOMAIN,
    MIN_UPDATE_INTERVAL,
    SENSOR_DEW_POINT,
    SENSOR_FOEHN_INDEX,
    SENSOR_GLOBAL_RADIATION,
    SENSOR_HUMIDITY,
    SENSOR_PRECIPITATION,
    SENSOR_PRESSURE,
    SENSOR_SNOW_DEPTH,
    SENSOR_SUNSHINE,
    SENSOR_TEMPERATURE,
    SENSOR_WIND_DIRECTION,
    SENSOR_WIND_GUST,
    SENSOR_WIND_SPEED,
    STAC_COLLECTION,
)
from .forecast import (
    CALENDAR_PAST_HOURS,
    FORECAST_HOURS,
    OPEN_METEO_BASE_URL,
    IconForecastClient,
    IconForecastError,
)
from .forecast_location_config import ForecastTarget
from .hgt_ogd import HgtError, station_code
from .hgt_ogd import REFRESH_INTERVAL as HGT_REFRESH_INTERVAL
from .hgt_ogd_manager import get_hgt_manager
from .hgt_ogd_recorder import HgtImportResult
from .http import FORECAST_HOST, MAX_CSV_BYTES, OGD_HOST, async_get_bytes, async_get_json
from .localization import WarningLabels
from .openmeteo import OpenMeteoCurrentClient, OpenMeteoCurrentError
from .panel_forecast import (
    DEFAULT_PANEL_LOSS_PERCENT,
    PanelGeometry,
    parse_panel_forecast,
)
from .panel_shading import Horizon, load_shading_profile, shaded_forecast
from .panel_temperature import PanelTemperature, thermal_factors
from .pollen_meteoswiss import (
    InvalidMeasuredPollenData,
    MeasuredPollenUnavailable,
    MeteoSwissPollenClient,
)
from .pollen_openmeteo import OpenMeteoPollenClient, OpenMeteoPollenError
from .pollen_openmeteo import _has_current_values as _pollen_has_current_values
from .pollen_openmeteo import _is_current_hour as _pollen_is_current_hour
from .precipitation import HOURLY_UPDATE_INTERVAL, MeteoSwissHourlyPrecipitationClient
from .precipitation_recorder import (
    HourlyPrecipitationDataMissing,
    HourlyPrecipitationMetadataError,
    HourlyPrecipitationQueueError,
    HourlyPrecipitationURLsMissing,
    MeteoSwissPrecipitationImporter,
)
from .retry import async_retry_with_backoff
from .runtime_data import MeteoSwissConfigEntry
from .station_condition import (
    STATION_CONDITION_INTERVAL,
    StationConditionClient,
    StationConditionError,
    current_station_condition,
)
from .station_recheck import StationRechecks
from .station_reserve import (
    MAX_AGE as RESERVE_MAX_AGE,
    MAX_TEMPERATURE,
    MIN_TEMPERATURE,
    SharedAggregate,
    aligned_target,
    latest_due_target,
    select_reserve,
)
from .stations_map import get_stations_map
from .weather_data import StaleObservationError, forecast_datetime, validate_observation_time
from .weather_data import parse_reference_timestamp as _parse_reference_timestamp

_LOGGER = logging.getLogger(__name__)
# Keep the established HGT log namespace while its class uses the common module.
_HGT_LOGGER = logging.getLogger(f"{__package__}.hgt_ogd_coordinator")
_HGT_INITIAL_RETRY_SECONDS = 60
_HGT_MAX_RETRY_SECONDS = 15 * 60

# MeteoSwiss recommends minute xx:x9 for automated station queries.
# https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations
_STATION_PERIOD = 600
_STATION_PHASE = 540
_STATION_MARGIN = 10  # seconds inside the minute, allowing for HA timer rounding

# MeteoSwiss CSV parameter IDs (10-minute granularity)
# These are the column headers in the CSV files from data.geo.admin.ch
PARAM_TEMPERATURE = "tre200s0"  # Lufttemperatur 2m über Boden; Momentanwert (°C)
PARAM_HUMIDITY = "ure200s0"  # Relative Luftfeuchtigkeit 2m über Boden (%)
PARAM_WIND_SPEED = "fu3010z0"  # Windgeschwindigkeit; Zehnminutenmittel (km/h)
PARAM_WIND_DIR = "dkl010z0"  # Windrichtung; Zehnminutenmittel (°)
PARAM_PRESSURE = "pp0qffs0"  # Luftdruck reduziert auf Meeresniveau QFF (hPa)
PARAM_PRECIPITATION = "rre150z0"  # Niederschlag; Zehnminutensumme (mm)
PARAM_GUST_1S = "fu3010z1"  # Böenspitze (Sekundenböe); Maximum (km/h)
PARAM_GUST_3S = "fu3010z3"  # Böenspitze (3-Sekundenböe); Maximum (km/h)
PARAM_SUNSHINE = "sre000z0"  # Sonnenscheindauer; Zehnminutensumme (min)
PARAM_GLOBAL_RAD = "gre000z0"  # Globalstrahlung; Zehnminutenmittel (W/m²)
PARAM_SNOW_DEPTH = "htoauts0"  # Gesamtschneehöhe; Momentanwert (cm)
PARAM_DEW_POINT = "tde200s0"  # Taupunkt 2m über Boden; Momentanwert (°C)
PARAM_FOEHN_INDEX = "wcc006s0"  # Föhnindex; Momentanwert (Code)


def _next_station_window(now: float) -> float:
    """Return the next UTC station window boundary in epoch seconds."""
    return now + (_STATION_PERIOD - (now - _STATION_PHASE) % _STATION_PERIOD)


def _stale_station_failure(err: StaleObservationError) -> UpdateFailed:
    """Report only the elapsed minutes for both scheduled and detected expiry."""
    return UpdateFailed(
        translation_domain=DOMAIN,
        translation_key="station_observations_stale",
        translation_placeholders={"age_minutes": str(err.age_minutes)},
    )


class MeteoSwissDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching data from MeteoSwiss API."""

    def __init__(
        self,
        hass: HomeAssistant,
        station_id: str,
        update_interval: int,
        session: aiohttp.ClientSession | None = None,
        *,
        reserve: SharedAggregate | None = None,
        reserve_fallback: bool = False,
        app_reserve: SharedAggregate | None = None,
        reserve_task: Callable[[Coroutine[Any, Any, None]], Any] | None = None,
    ) -> None:
        """Initialize."""
        self._reserve = reserve
        self._live_reserve = reserve if reserve_fallback and update_interval == _STATION_PERIOD else None
        self._temperature_floor = 0
        self._ogd_floor = 0
        self._app_reserve = app_reserve if self._live_reserve else None
        self._reserve_task = None if self._live_reserve is not None else reserve_task
        self.station_rechecks = StationRechecks(self)
        self._first_read = True
        self._scheduled_task: asyncio.Task[Any] | None = None
        self._cancel_expiry: Callable[[], None] | None = None
        self._reserve_previous: int | None = None
        self.reserve_shadow: dict[str, Any] = {"status": "waiting"} if reserve and not self._live_reserve else {}
        self.station_id = station_id.lower()  # STAC API uses lowercase
        self._session = session

        # Circuit breaker state
        self._consecutive_failures = 0
        self._circuit_open_until: datetime | None = None

        # Ensure minimum update interval
        if update_interval < MIN_UPDATE_INTERVAL:
            _LOGGER.warning(
                "Update interval %s is below minimum %s, using minimum",
                update_interval,
                MIN_UPDATE_INTERVAL,
            )
            update_interval = MIN_UPDATE_INTERVAL

        self._align_station_polls = update_interval == _STATION_PERIOD
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=update_interval),
        )

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, max_delay=10.0)
    async def _async_get_station_data_url(self) -> str | None:
        """Fetch the 10-minute CSV URL for the station."""
        if self._session is None:
            raise RuntimeError("No session provided")

        try:
            url = f"{API_BASE}/collections/{STAC_COLLECTION}/items/{self.station_id}"
            _LOGGER.debug("Fetching station metadata")
            data = await async_get_json(self._session, url, host=OGD_HOST)

            # Find the t_now.csv asset (most recent 10-min data)
            if not isinstance(data, dict) or not isinstance(
                data.get("assets", {}), dict
            ):
                raise TypeError("Invalid station metadata")
            assets = data.get("assets", {})
            for period in ("now", "recent"):
                asset_key = f"ogd-smn_{self.station_id}_t_{period}.csv"
                if asset_key not in assets:
                    continue
                asset = assets[asset_key]
                href = asset.get("href") if isinstance(asset, dict) else None
                if not isinstance(href, str) or not href.strip():
                    raise ValueError("Invalid station asset")
                _LOGGER.debug("Selected station measurement asset")
                return href

            _LOGGER.debug("Station metadata has no current or recent asset")
            return None

        except (aiohttp.ClientError, TimeoutError):
            raise
        except (ValueError, TypeError, csv.Error):
            _LOGGER.debug("Station source decoding failed")
            return None

    @async_retry_with_backoff(max_attempts=4, base_delay=1.0, max_delay=10.0)
    async def _async_download_and_parse_csv(
        self, csv_url: str
    ) -> dict[str, Any] | None:
        """Download CSV and parse the latest values."""
        if self._session is None:
            raise RuntimeError("No session provided")

        try:
            _LOGGER.debug("Fetching station measurements")
            content = await async_get_bytes(
                self._session, csv_url, host=OGD_HOST, max_bytes=MAX_CSV_BYTES
            )
            return await self.hass.async_add_executor_job(self._parse_station_csv, content)

        except (UpdateFailed, aiohttp.ClientError, TimeoutError):
            raise
        except (ValueError, TypeError, csv.Error):
            _LOGGER.debug("Station source decoding failed")
            return None

    def _parse_station_csv(self, content: bytes) -> dict[str, Any] | None:
        """Decode and select bounded station rows outside HA's event loop."""
        text = content.decode("cp1252")
        _LOGGER.debug("CSV content length: %d chars", len(text))

        # Select the latest complete observation from all published rows;
        # sparse optional values can still use the bounded recent history.
        all_rows = list(csv.DictReader(io.StringIO(text), delimiter=";"))

        if not all_rows:
            _LOGGER.debug("CSV has no data rows")
            return None

        if any(
            (row.get("station_abbr") or "").strip().lower() != self.station_id
            for row in all_rows
        ):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="station_mismatch",
            )

        # The provider may publish a final partial row (often rain=0
        # with all instantaneous observations still blank).
        # Select the newest *measured* row as a whole: never mix current
        # and older individual values to conceal a real missing field.
        measured_parameters = (
            PARAM_TEMPERATURE,
            PARAM_HUMIDITY,
            PARAM_WIND_SPEED,
            PARAM_WIND_DIR,
            PARAM_PRESSURE,
            PARAM_PRECIPITATION,
            PARAM_GUST_1S,
            PARAM_GUST_3S,
            PARAM_SUNSHINE,
            PARAM_GLOBAL_RAD,
            PARAM_SNOW_DEPTH,
            PARAM_DEW_POINT,
            PARAM_FOEHN_INDEX,
        )
        instantaneous_parameters = (
            PARAM_TEMPERATURE,
            PARAM_HUMIDITY,
            PARAM_WIND_SPEED,
            PARAM_WIND_DIR,
            PARAM_PRESSURE,
            PARAM_GUST_1S,
            PARAM_GUST_3S,
            PARAM_GLOBAL_RAD,
            PARAM_DEW_POINT,
        )
        # Rain-only stations must still work. Prefer instantaneous
        # columns only if this file actually reports any of them.
        anchor_parameters = (
            instantaneous_parameters
            if any(
                (row.get(key) or "").strip()
                for row in all_rows
                for key in instantaneous_parameters
            )
            else measured_parameters
        )
        newest_first = list(reversed(all_rows))
        observation_index = next(
            (
                index
                for index, row in enumerate(newest_first)
                if any((row.get(key) or "").strip() for key in anchor_parameters)
            ),
            None,
        )
        if observation_index is None:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="station_no_observations",
            )
        recent_rows = newest_first[observation_index : observation_index + 5]
        # In live mode a timestamp must describe the whole published row.
        result = (self._parse_csv_row(recent_rows[0]) if self._live_reserve
                  else self._parse_csv_row_with_fallback(recent_rows))
        measured_keys = (
            SENSOR_TEMPERATURE,
            SENSOR_HUMIDITY,
            SENSOR_WIND_SPEED,
            SENSOR_WIND_DIRECTION,
            SENSOR_PRESSURE,
            SENSOR_PRECIPITATION,
            SENSOR_WIND_GUST,
            SENSOR_SUNSHINE,
            SENSOR_GLOBAL_RADIATION,
            SENSOR_SNOW_DEPTH,
            SENSOR_DEW_POINT,
            SENSOR_FOEHN_INDEX,
        )
        # Use the same limits on regular polls and rechecks. A corrupt
        # temperature must not suppress a valid backup for this time.
        temperature = result.get(SENSOR_TEMPERATURE)
        if not any(result.get(key) is not None for key in measured_keys) or (
            self._live_reserve is not None and temperature is not None
            and not MIN_TEMPERATURE <= temperature <= MAX_TEMPERATURE
        ):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="station_invalid_observations",
            )
        result["source_status"] = (
            "partial_update" if observation_index else "current"
        )
        if self._live_reserve and not any(
            (row.get(PARAM_TEMPERATURE) or "").strip() for row in all_rows
        ):
            result["station_without_temperature"] = True
        result["pending_rows"] = observation_index
        _LOGGER.debug("Decoded %d station CSV rows", len(all_rows))
        return result

    def _parse_csv_row_with_fallback(
        self, row_dicts: list[dict[str, str]]
    ) -> dict[str, Any]:
        """Parse CSV rows into normalized data, using fallback for empty values."""
        if not row_dicts:
            return {}
        # Parse newest row first, then fill missing values from older rows
        result = self._parse_csv_row(row_dicts[0])

        # Parameters that might be empty in newest row but available in older rows
        fallback_params = [
            PARAM_FOEHN_INDEX,
            PARAM_SNOW_DEPTH,
        ]
        param_to_sensor = {
            PARAM_FOEHN_INDEX: SENSOR_FOEHN_INDEX,
            PARAM_SNOW_DEPTH: SENSOR_SNOW_DEPTH,
        }

        for param_key in fallback_params:
            sensor_key = param_to_sensor[param_key]
            if result.get(sensor_key) is None:
                for older_row in row_dicts[1:]:
                    val = (older_row.get(param_key) or "").strip()
                    if val:
                        try:
                            number = float(val)
                            if not math.isfinite(number):
                                continue
                            if sensor_key == SENSOR_FOEHN_INDEX:
                                result[sensor_key] = int(float(val))
                            else:
                                result[sensor_key] = float(val)
                            _LOGGER.debug(
                                "Optional measurement fallback used for %s", sensor_key
                            )
                            break
                        except (ValueError, TypeError, OverflowError):
                            pass

        return result

    def _parse_csv_row(self, row: dict[str, str]) -> dict[str, Any]:
        """Parse a CSV row into normalized data."""
        if not isinstance(row, dict) or any(
            value is not None and not isinstance(value, str) for value in row.values()
        ):
            _LOGGER.debug("Invalid station CSV row shape")
            return {}
        result: dict[str, float | None] = {
            SENSOR_TEMPERATURE: None,
            SENSOR_HUMIDITY: None,
            SENSOR_WIND_SPEED: None,
            SENSOR_WIND_DIRECTION: None,
            SENSOR_PRECIPITATION: None,
            "precipitation_interval_seconds": 600,
            SENSOR_PRESSURE: None,
            SENSOR_WIND_GUST: None,
            SENSOR_DEW_POINT: None,
            SENSOR_SUNSHINE: None,
            SENSOR_GLOBAL_RADIATION: None,
            SENSOR_SNOW_DEPTH: None,
            SENSOR_FOEHN_INDEX: None,
        }

        # Parse temperature (in °C)
        temp_value = row.get(PARAM_TEMPERATURE)
        if temp_value and temp_value.strip():
            try:
                result[SENSOR_TEMPERATURE] = float(temp_value)
                _LOGGER.debug("Parsed temperature")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse temperature")

        # Parse humidity (in %)
        hum_value = row.get(PARAM_HUMIDITY)
        if hum_value and hum_value.strip():
            try:
                result[SENSOR_HUMIDITY] = float(hum_value)
                _LOGGER.debug("Parsed humidity")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse humidity")

        # Parse wind speed (in km/h)
        wind_value = row.get(PARAM_WIND_SPEED)
        if wind_value and wind_value.strip():
            try:
                result[SENSOR_WIND_SPEED] = float(wind_value)
                _LOGGER.debug("Parsed wind speed")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse wind speed")

        # Parse wind direction (in degrees)
        dir_value = row.get(PARAM_WIND_DIR)
        if dir_value and dir_value.strip():
            try:
                result[SENSOR_WIND_DIRECTION] = int(float(dir_value))
                _LOGGER.debug("Parsed wind direction")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse wind direction")

        # Parse pressure (in hPa)
        press_value = row.get(PARAM_PRESSURE)
        if press_value and press_value.strip():
            try:
                result[SENSOR_PRESSURE] = float(press_value)
                _LOGGER.debug("Parsed pressure")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse pressure")

        # Parse precipitation (in mm)
        precip_value = row.get(PARAM_PRECIPITATION)
        if precip_value and precip_value.strip():
            try:
                result[SENSOR_PRECIPITATION] = float(precip_value)
                _LOGGER.debug("Parsed precipitation")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse precipitation")

        # Parse wind gust (1-second, in km/h)
        gust_value = row.get(PARAM_GUST_1S)
        if gust_value and gust_value.strip():
            try:
                result[SENSOR_WIND_GUST] = float(gust_value)
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse wind gust")

        # Parse sunshine duration (10-min sum, in minutes)
        sun_value = row.get(PARAM_SUNSHINE)
        if sun_value and sun_value.strip():
            try:
                result[SENSOR_SUNSHINE] = float(sun_value)
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse sunshine")

        # Parse global radiation (W/m²)
        rad_value = row.get(PARAM_GLOBAL_RAD)
        if rad_value and rad_value.strip():
            try:
                result[SENSOR_GLOBAL_RADIATION] = float(rad_value)
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse global radiation")

        # Parse snow depth (cm)
        snow_value = row.get(PARAM_SNOW_DEPTH)
        if snow_value and snow_value.strip():
            try:
                result[SENSOR_SNOW_DEPTH] = float(snow_value)
                _LOGGER.debug("Parsed snow depth")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse snow depth")

        # Parse foehn index (code)
        foehn_value = row.get(PARAM_FOEHN_INDEX)
        if foehn_value and foehn_value.strip():
            try:
                result[SENSOR_FOEHN_INDEX] = int(float(foehn_value))
                _LOGGER.debug("Parsed foehn index")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse foehn index")

        # Parse soil temperatures — removed (most stations don't measure)
        # (parsing block removed)

        # Dew point: use measured value if available, otherwise calculate via Magnus formula
        dew_measured = row.get(PARAM_DEW_POINT)
        if dew_measured and dew_measured.strip():
            try:
                result[SENSOR_DEW_POINT] = round(float(dew_measured), 1)
                _LOGGER.debug("Using measured dew point")
            except (ValueError, TypeError, OverflowError):
                _LOGGER.debug("Could not parse measured dew point")

        # Non-finite values must not leak into HA or poison derived values.
        for key, value in result.items():
            if isinstance(value, (int, float)) and not math.isfinite(value):
                result[key] = None

        # Fallback: calculate dew point from temperature and humidity using Magnus formula
        if result[SENSOR_DEW_POINT] is None:
            temp = result.get(SENSOR_TEMPERATURE)
            hum = result.get(SENSOR_HUMIDITY)
            if temp is not None and hum is not None:
                try:
                    # Magnus formula
                    a = 17.625
                    b = 243.04
                    alpha = ((a * temp) / (b + temp)) + math.log(max(hum, 1.0) / 100.0)
                    dew = (b * alpha) / (a - alpha)
                    if math.isfinite(dew):
                        result[SENSOR_DEW_POINT] = round(dew, 1)
                    _LOGGER.debug("Calculated dew point (Magnus)")
                except (ValueError, ZeroDivisionError, OverflowError):
                    _LOGGER.debug("Dew point cannot be derived from this measurement")

        # Preserve measurement time. A malformed timestamp must never
        # be replaced with "now", which would hide stale source data.
        reference = _parse_reference_timestamp(row.get("reference_timestamp"))

        # Log final result
        _LOGGER.debug("Station measurements decoded")

        return {**result, "last_update": reference.isoformat() if reference else None}

    async def _handle_refresh_interval(self, _now: datetime | None = None) -> None:
        """Observe only HA's scheduled refresh path, never a manual/service refresh."""
        start = datetime.now(UTC).timestamp()
        self.station_rechecks.cancel()
        self._scheduled_task = asyncio.current_task()
        try:
            await super()._handle_refresh_interval(_now)
        finally:
            self._scheduled_task = None
        if self._live_reserve is not None:
            self.station_rechecks.plan(start)
            return
        if (
            not self._align_station_polls
            or self._reserve is None
            or self._reserve_task is None
            or self.hass.is_stopping
        ):
            return
        target = aligned_target(start)
        if target is None:
            return
        primary = forecast_datetime((self.data or {}).get("last_update"))
        if primary is not None and primary.timestamp() >= target:
            self._reserve_previous = max(
                int(primary.timestamp()), self._reserve_previous or 0
            )
            self._record_reserve_result(target, primary, "primary_current")
            return
        # Entry owns this work: do not delay HA publication or extend its polling
        # interval. The scheduler remains entirely under DataUpdateCoordinator.
        self._reserve_task(self._async_compare_reserve(target, primary))

    def _record_reserve_result(
        self, target: int, primary: datetime | None, status: str, **metadata: Any
    ) -> None:
        """Record the evaluated slot, not an assertion of current sensor freshness."""
        self.reserve_shadow = {
            "status": status,
            "target_time": datetime.fromtimestamp(target, UTC).isoformat(),
            "comparison_time": datetime.now(UTC).isoformat(),
            "primary_measurement_time": primary.isoformat() if primary is not None else None,
            **metadata,
        }

    async def _async_compare_reserve(
        self, target: int, primary: datetime | None
    ) -> None:
        """Record a separate, bounded shadow result; never assign self.data."""
        now = datetime.now(UTC).timestamp()
        if self._reserve is None or not 0 <= now - target - 540 < 600:
            return
        reading = await self._reserve.read(target, self.station_id)
        now = datetime.now(UTC).timestamp()
        if not 0 <= now - target - 540 < 600:
            return
        candidate = select_reserve(
            reading, primary=primary, previous=self._reserve_previous,
            target=target, now=now,
        )
        if candidate is None:
            self._record_reserve_result(
                target, primary, "reserve_unavailable" if self._reserve.failed
                else "no_newer_valid_candidate",
            )
            return
        # The exact same normalization is used for compatible measured fields,
        # but a separate one-row result cannot claim historical accumulation.
        data = self._parse_csv_row(candidate.as_station_row())
        self._reserve_previous = candidate.timestamp
        self._record_reserve_result(
            target, primary, "newer_candidate",
            measurement_time=data["last_update"],
            measured_fields=len(candidate.values),
        )

    async def _async_live_observation(
        self, expires: float, reserve: SharedAggregate,
    ) -> dict[str, Any]:
        """Finish all eligible source choices before publishing to HA."""
        can_fetch = self._first_read or self._scheduled_task is asyncio.current_task()
        self._first_read = False
        if self._app_reserve is not None:
            return await self._async_with_app(expires, reserve, self._app_reserve, can_fetch)
        row = await self._async_pick_ogd(expires, reserve, can_fetch)
        if row is self.data:
            return row
        return self._live_row(row, app_temp.stamp(row), app_temp.lifetime(row))

    async def _async_pick_ogd(
        self, expires: float, reserve: SharedAggregate, can_fetch: bool,
    ) -> dict[str, Any]:
        """Choose the newest usable OGD station row, independent of the App."""
        primary: dict[str, Any] = {}
        failure = UpdateFailed(translation_domain=DOMAIN, translation_key="observations_unavailable")
        try:
            primary = await self._async_station_observation(expires)
        except UpdateFailed as error:
            failure = error

        now = datetime.now(UTC).timestamp()
        target = latest_due_target(now)
        stamp = forecast_datetime(primary.get("last_update"))
        if stamp is not None and (stamp.timestamp() % _STATION_PERIOD or stamp.timestamp() > now):
            stamp = None
        previous: dict[str, Any] = self.data or {}
        if previous.get("observation_source") == app_temp.APP_SOURCE:
            previous = {}
        previous_time = app_temp.stamp(previous)
        floor = max(previous_time, self._ogd_floor)
        primary_time = int(stamp.timestamp()) if stamp is not None else 0
        # A wind-only update is current for wind, but not for temperature.
        # Let a complete aggregate *row* win a tie without mixing OGD rows.
        missing_temperature = (
            primary.get(SENSOR_TEMPERATURE) is None
            and not primary.get("station_without_temperature")
        )
        # A manual refresh can use the existing row, but must never start a probe.
        if can_fetch and (primary_time < target or (primary_time == target and missing_temperature)):
            reading = await reserve.read(target, self.station_id)
            now = datetime.now(UTC).timestamp()
            candidate = select_reserve(
                reading, primary=None if missing_temperature else stamp,
                previous=max(floor, primary_time), target=target, now=now,
            )
            if (
                candidate is not None and latest_due_target(now) == target
                and PARAM_TEMPERATURE in dict(candidate.values)
                and now - candidate.timestamp < RESERVE_MAX_AGE
            ):
                if candidate.timestamp == previous_time and previous.get(SENSOR_TEMPERATURE) is not None:
                    # A repeated slot may not relabel or overwrite the last measurement.
                    return previous
                row = self._parse_csv_row(candidate.as_station_row())
                # An absent dew point is not a measured value in this publication.
                if PARAM_DEW_POINT not in dict(candidate.values):
                    row[SENSOR_DEW_POINT] = None
                row.update(observation_source="ogd_aggregate", source_status="current", pending_rows=0)
                return row

        # A manual refresh or a second incomplete publication must not drop
        # a still-valid OGD temperature for this very same observation.
        if (
            primary_time == previous_time and primary.get(SENSOR_TEMPERATURE) is None
            and previous.get(SENSOR_TEMPERATURE) is not None
            and 0 <= now - previous_time < app_temp.lifetime(previous)
        ):
            return previous
        # At identical timestamps prefer the individual station file again.
        if (
            stamp is not None and stamp.timestamp() >= floor
            and 0 <= now - stamp.timestamp() < 3600
        ):
            return {**primary, "observation_source": "ogd_station"}
        if previous.get("observation_source") == "ogd_aggregate" and 0 <= now - floor < RESERVE_MAX_AGE:
            # Retain a still-valid observation without renewing its lifetime.
            return previous
        raise failure

    async def _async_with_app(
        self, expires: float, reserve: SharedAggregate, app: SharedAggregate, can_fetch: bool,
    ) -> dict[str, Any]:
        """Keep separate observation times and deadlines for OGD and App data."""
        failure = UpdateFailed(translation_domain=DOMAIN, translation_key="observations_unavailable")
        target = latest_due_target(datetime.now(UTC).timestamp())
        try:
            selected = await self._async_pick_ogd(expires, reserve, can_fetch)
        except UpdateFailed as err:
            failure = err
            selected = {}
        previous = self.data or {}
        # A previous App-only snapshot has no wind or rain to carry forward.
        if not selected and previous.get("observation_source") in ("ogd_station", "ogd_aggregate"):
            selected = previous
        ogd = dict(selected)
        ogd.pop("temperature_override", None)
        ogd.pop("temperature_expired", None)
        observed = app_temp.stamp(ogd)
        saved = previous if previous.get("observation_source") == app_temp.APP_SOURCE else (
            previous.get("temperature_override") or {}
        )
        # A fresh wind-only row should not evict an unexpired App observation.
        measured = observed if ogd.get(SENSOR_TEMPERATURE) is not None else 0
        floor = max(self._temperature_floor, measured)
        now = datetime.now(UTC).timestamp()
        if (
            can_fetch and floor < target and latest_due_target(now) == target
            and (observed < target or (observed == target and not ogd.get("station_without_temperature")))
        ):
            reading = await app.read(target, self.station_id)
            now = datetime.now(UTC).timestamp()
            if latest_due_target(now) == target:
                saved = app_temp.app_row(reading, target, now, floor) or saved

        result = app_temp.combine(ogd, saved, self._temperature_floor, now)
        if not result:
            raise failure
        self._ogd_floor = max(self._ogd_floor, observed)
        self._temperature_floor = max(floor, app_temp.stamp(result.get("temperature_override") or {}))
        if result.get("observation_source") == app_temp.APP_SOURCE:
            self._temperature_floor = app_temp.stamp(result)
        return self._schedule_snapshot(result)

    def _schedule_snapshot(self, row: dict[str, Any]) -> dict[str, Any]:
        """Schedule the first absolute deadline without moving the polling window."""
        stamp = app_temp.stamp(row)
        override = row.get("temperature_override")
        if override and app_temp.stamp(override) + RESERVE_MAX_AGE < stamp + app_temp.lifetime(row):
            return self._live_row(row, app_temp.stamp(override), RESERVE_MAX_AGE)
        return self._live_row(row, stamp, app_temp.lifetime(row))

    def _live_row(self, row: dict[str, Any], stamp: float, max_age: int) -> dict[str, Any]:
        """Expire opt-in measurements at their original UTC deadline, even between polls."""
        if self._shutdown_requested or self.hass.is_stopping:
            raise asyncio.CancelledError
        if self._cancel_expiry is not None:
            self._cancel_expiry()

        @callback
        def expire(_now: datetime) -> None:
            self._cancel_expiry = None
            if self.data is row:
                if override := row.get("temperature_override"):
                    ogd = dict(row)
                    del ogd["temperature_override"]
                    # A delayed HA callback may carry the scheduled time even
                    # when both observations have already expired.
                    now = max(datetime.now(UTC).timestamp(), _now.timestamp(), stamp + max_age)
                    remaining = app_temp.combine(ogd, override, self._temperature_floor, now)
                    if remaining:
                        # async_set_updated_data would reset the regular station timer.
                        self.data = self._schedule_snapshot(remaining)
                        self.async_update_listeners()
                        return
                age = _now - datetime.fromtimestamp(stamp, UTC)
                self.async_set_update_error(_stale_station_failure(StaleObservationError(age)))

        self._cancel_expiry = async_track_point_in_utc_time(
            self.hass, expire, datetime.fromtimestamp(stamp + max_age, UTC)
        )
        return row

    async def async_shutdown(self) -> None:
        """Unsubscribe the live observation deadline on unload."""
        self.station_rechecks.cancel()
        if self._cancel_expiry is not None:
            self._cancel_expiry()
            self._cancel_expiry = None
        await super().async_shutdown()

    async def _async_update_data(self) -> dict[str, Any]:
        """Keep HA in charge of scheduling, listener lifetime and disabled polling."""
        expires = _next_station_window(datetime.now(UTC).timestamp())
        try:
            if self._live_reserve is not None:
                return await self._async_live_observation(expires, self._live_reserve)
            return await self._async_station_observation(expires)
        finally:
            if self._align_station_polls:
                now = datetime.now(UTC).timestamp()
                delay = expires + _STATION_MARGIN - now
                if delay < 1:
                    # Setup or a slow request crossed the next poll. Give the
                    # current window one chance without an immediate retry loop.
                    delay = _STATION_MARGIN
                elif delay > _STATION_PERIOD + _STATION_MARGIN:
                    # The system clock moved backwards during the request.
                    delay = _next_station_window(now) + _STATION_MARGIN - now
                self.update_interval = timedelta(seconds=delay)

    async def _async_station_observation(self, expires: float) -> dict[str, Any]:
        """Fetch an observation, reusing it only within its request window."""
        # Circuit breaker check
        if self._circuit_open_until and datetime.now(UTC) < self._circuit_open_until:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="source_temporarily_paused",
            )

        try:
            _LOGGER.debug("Fetching data for station observations")

            # Get cache
            cache = get_current_weather_cache()
            cache_key = f"station:{self.station_id}"
            if self._live_reserve:
                # Keep exact-row primary observations apart from the legacy sparse cache.
                cache_key += ":exact"

            # Try cache first
            # Only this coordinator writes decoded observations under station: keys.
            cached_data: dict[str, Any] | None = cache.get(cache_key)
            if cached_data is not None:
                _LOGGER.debug("Using cached data for station observations")
                validate_observation_time(cached_data)
                self._consecutive_failures = 0
                self._circuit_open_until = None
                return cached_data

            _LOGGER.debug("Cache miss, fetching fresh data for station observations")

            # Get CSV URL
            csv_url = await self._async_get_station_data_url()

            if csv_url is None:
                _LOGGER.debug("Failed to find station data URL")
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="station_download_missing",
                )

            _LOGGER.debug("Fetching station measurements")

            # Download and parse CSV
            parsed_data = await self._async_download_and_parse_csv(csv_url)

            if parsed_data is None:
                _LOGGER.debug("Parsed data is None!")
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="station_data_unreadable",
                )

            if not parsed_data:
                _LOGGER.debug("Parsed data is empty!")
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="station_data_empty",
                )

            _LOGGER.debug("Station measurements decoded")

            validate_observation_time(parsed_data)
            self._last_update = datetime.now(UTC)

            # Circuit breaker: reset on success
            self._consecutive_failures = 0
            self._circuit_open_until = None

            # A slow download must not extend the cache into the next window.
            completed = self._last_update.timestamp()
            ttl = min(expires, _next_station_window(completed)) - completed
            # Another entry may already have cached the new window.
            if ttl > 0:
                cache.set(cache_key, parsed_data, ttl=ttl)
                _LOGGER.debug("Cached station observations for %.1f seconds", ttl)

            return parsed_data

        except (UpdateFailed, aiohttp.ClientError, TimeoutError, ValueError) as err:
            self._consecutive_failures += 1
            if self._consecutive_failures >= 5:
                self._circuit_open_until = datetime.now(UTC) + timedelta(minutes=5)
                _LOGGER.debug(
                    "Station source circuit paused after %d failures",
                    self._consecutive_failures,
                )
            if isinstance(err, UpdateFailed):
                raise err from None
            if isinstance(err, StaleObservationError):
                raise _stale_station_failure(err) from None
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="observations_unavailable",
            ) from None

    async def async_close(self) -> None:
        """Close is handled centrally by the integration setup."""
        # Home Assistant owns and closes the borrowed shared session.


class MeteoSwissAlertsCoordinator(DataUpdateCoordinator[list[WeatherAlert]]):
    """Class to manage fetching MeteoSwiss alerts."""

    def __init__(
        self,
        hass: HomeAssistant,
        alerts_api: MeteoSwissAlertsAPI,
        update_interval: int = 600,
        warning_labels: WarningLabels | None = None,
    ) -> None:
        """Initialize."""
        self._alerts_api = alerts_api
        self.warning_labels = warning_labels or {}
        self.last_successful_update: datetime | None = None

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_alerts",
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> list[WeatherAlert]:
        """Fetch alerts from MeteoSwiss App API."""
        _LOGGER.debug("Fetching MeteoSwiss alerts")

        try:
            alerts = await self._alerts_api.get_alerts(self._alerts_api.postal_code)
        except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError):
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="warnings_unavailable",
            ) from None

        self.last_successful_update = dt_util.utcnow()

        _LOGGER.debug("Successfully fetched %d MeteoSwiss alerts", len(alerts))

        return alerts

    async def async_close(self) -> None:
        """Close alerts API session."""
        await self._alerts_api.close()


class MeteoSwissPollenCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Schedule measured pollen and translate source failures for HA."""

    def __init__(
        self,
        hass: HomeAssistant,
        station_id: str = "PBE",
        update_interval: int = 3600,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self.client = MeteoSwissPollenClient(station_id, session=session)
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_pollen_meteoswiss",
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Preserve HA source failure versus missing-value semantics."""
        try:
            return await self.client.async_get_data()
        except MeasuredPollenUnavailable:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="measured_pollen_unavailable",
            ) from None
        except InvalidMeasuredPollenData:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="measured_pollen_empty",
            ) from None


class OpenMeteoDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Schedule modelled current observations and preserve HA acceptance state."""

    def __init__(
        self,
        hass: HomeAssistant,
        latitude: float,
        longitude: float,
        update_interval: int,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize."""
        self.latitude = latitude
        self.longitude = longitude
        self._session = session
        self.client = OpenMeteoCurrentClient(latitude, longitude, session)
        self.weather_code = None

        # Circuit breaker state
        self._consecutive_failures = 0
        self._circuit_open_until: datetime | None = None

        # Ensure minimum update interval
        if update_interval < MIN_UPDATE_INTERVAL:
            _LOGGER.warning(
                "Update interval %s is below minimum %s, using minimum",
                update_interval,
                MIN_UPDATE_INTERVAL,
            )
            update_interval = MIN_UPDATE_INTERVAL

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_openmeteo",
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Commit only valid, current data; HA logs failure/recovery transitions."""
        if self._circuit_open_until and datetime.now(UTC) < self._circuit_open_until:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="source_temporarily_paused",
            )
        try:
            cache = get_current_weather_cache()
            cache_key = f"openmeteo:v2:{self.latitude},{self.longitude}"
            cached = cache.get(cache_key)
            data = cached if cached is not None else await self.client.async_get_data()
            if not isinstance(data, dict):
                raise TypeError("Invalid current weather data")
            validate_observation_time(data)
            self._consecutive_failures = 0
            self._circuit_open_until = None
            self.weather_code = data.get("weather_code")
            # Reusing a cache hit must not extend its original TTL.
            if cached is None:
                cache.set(cache_key, data)
            return data
        except (
            OpenMeteoCurrentError,
            aiohttp.ClientError,
            TimeoutError,
            ValueError,
            TypeError,
            UnicodeError,
            RuntimeError,
        ):
            self._consecutive_failures += 1
            if self._consecutive_failures >= 5:
                self._circuit_open_until = datetime.now(UTC) + timedelta(minutes=5)
            # Raw HTTP causes may contain coordinates, even in HA's debug log.
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="current_model_unavailable",
            ) from None

    async def async_close(self) -> None:
        """The borrowed session is owned and closed by Home Assistant."""


class MeteoSwissStationConditionCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Optional model condition at the observation station, never at the POI."""

    def __init__(
        self,
        hass: HomeAssistant,
        station_id: str,
        session: aiohttp.ClientSession,
    ) -> None:
        self._station_id = station_id
        self._session = session
        super().__init__(
            hass,
            _LOGGER,
            name="meteoswiss_station_condition",
            update_interval=timedelta(seconds=STATION_CONDITION_INTERVAL),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Resolve authoritative station metadata; an outage affects no readings."""
        try:
            stations = await get_stations_map(session=self._session)
            station = stations.get_station(self._station_id)
            if station is None or station.latitude is None or station.longitude is None:
                raise ValueError("Station coordinates unavailable")
            client = StationConditionClient(
                station.latitude,
                station.longitude,
                self._session,
                elevation=station.altitude,
            )
            cache = get_current_weather_cache()
            key = cache.make_key(
                "station-condition:v1:meteoswiss-icon-seamless",
                station.latitude,
                station.longitude,
                station.altitude,
            )
            # Only validated station-condition snapshots are written under this key.
            cached: dict[str, Any] | None = cache.get(key)
            if cached is not None and current_station_condition(cached) is not None:
                data = cached
                fetched = False
            else:
                data = await client.async_get_data()
                if current_station_condition(data) is None:
                    raise ValueError("Invalid station condition snapshot")
                fetched = True
            until = forecast_datetime(data["valid_until"])
            assert until is not None  # current_station_condition validated this timestamp.
            if fetched:
                cache.set(
                    key,
                    data,
                    ttl=min(
                        STATION_CONDITION_INTERVAL,
                        (until - datetime.now(UTC)).total_seconds(),
                    ),
                )
            # Refresh at the end of the valid interval, even when setup was at
            # xx:55 and the regular ten-minute schedule would otherwise lag.
            self.update_interval = timedelta(
                seconds=min(
                    STATION_CONDITION_INTERVAL,
                    max(1, (until - datetime.now(UTC)).total_seconds()),
                )
            )
            return data
        except (
            StationConditionError,
            aiohttp.ClientError,
            TimeoutError,
            TypeError,
            ValueError,
            UnicodeError,
            RuntimeError,
        ):
            self.update_interval = timedelta(seconds=STATION_CONDITION_INTERVAL)
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="station_condition_unavailable",
            ) from None


class MeteoSwissForecastCoordinator(DataUpdateCoordinator[list[dict[str, Any]]]):
    """Schedule ICON forecasts and retain HA cache/availability lifecycle."""

    def __init__(
        self,
        hass: HomeAssistant,
        station_id: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        post_code: str | None = None,
        update_interval: int = 3600,
        session: aiohttp.ClientSession | None = None,
        *,
        elevation: float | None = None,
    ) -> None:
        """Initialize."""
        self._station_id = station_id.lower() if station_id else None
        self._latitude = latitude
        self._longitude = longitude
        self._post_code = post_code
        self._session = session
        self.client = IconForecastClient(
            latitude, longitude, session, elevation=elevation
        )
        self._elevation = self.client.elevation

        # Circuit breaker state
        self._consecutive_failures = 0
        self._circuit_open_until: datetime | None = None

        if latitude is None or longitude is None:
            _LOGGER.warning(
                "No coordinates provided for Open-Meteo forecast. "
                "Forecast will not be available."
            )

        super().__init__(
            hass,
            _LOGGER,
            name="meteoswiss_forecast",
            update_interval=timedelta(seconds=update_interval),
        )

    async def _async_update_data(self) -> list[dict[str, Any]]:
        """Fetch forecast data from Open-Meteo API with caching."""
        # Circuit breaker check
        if self._circuit_open_until and datetime.now(UTC) < self._circuit_open_until:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="source_temporarily_paused",
            )

        _LOGGER.debug("Fetching forecast from Open-Meteo API")

        # Get cache
        cache = get_forecast_cache()
        cache_key = f"forecast:v3:icon-seamless:{self._latitude},{self._longitude}"
        if self._elevation is not None:
            cache_key = (
                f"forecast:v4:icon-seamless:{self._latitude},{self._longitude}"
                f":elevation={self._elevation}"
            )

        # Try cache first
        # The ICON client supplies every cached value in the forecast:v3/v4 namespace.
        cached_data: list[dict[str, Any]] | None = cache.get(cache_key)
        if cached_data:
            _LOGGER.debug("Using cached forecast data")
            self._consecutive_failures = 0
            self._circuit_open_until = None
            return cached_data

        try:
            data = await self.client.async_get_data()

            # Cache the result
            cache.set(cache_key, data)

            # Circuit breaker: reset on success
            self._consecutive_failures = 0
            self._circuit_open_until = None

            _LOGGER.debug("Successfully updated forecast from Open-Meteo")
            return data
        except (
            IconForecastError,
            aiohttp.ClientError,
            TimeoutError,
            TypeError,
            ValueError,
            UpdateFailed,
        ):
            self._consecutive_failures += 1
            if self._consecutive_failures >= 5:
                self._circuit_open_until = datetime.now(UTC) + timedelta(minutes=5)
            # HA logs availability transitions. Suppress raw HTTP exception chains,
            # including coordinate URLs, even when coordinator debug logs are on.
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="forecast_unavailable",
            ) from None

    @property
    def data_source(self) -> str:
        """Return which API was used to fetch data."""
        return "open-meteo"

    async def async_close(self) -> None:
        """Close is handled centrally by the integration setup."""


class PanelForecastCoordinator(DataUpdateCoordinator[dict[str, dict[datetime, float]]]):
    """Update opt-in module planes independently of the weather coordinator."""

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        target: ForecastTarget,
        geometries: dict[str, PanelGeometry],
        *,
        loss_percent: float = DEFAULT_PANEL_LOSS_PERCENT,
        inverter_power_kw: float | None = None,
        shading_profile: str | None = None,
        temperature: PanelTemperature | None = None,
    ) -> None:
        super().__init__(
            hass, _LOGGER, name="meteoswiss_panel_forecast", update_interval=timedelta(hours=1)
        )
        self.geometries = geometries
        self.target = target
        self.temperature = temperature
        self.loss_percent = temperature.loss_percent if temperature else loss_percent
        self._thermal_factors: dict[str, dict[datetime, float]] = {}
        self.inverter_power_kw = inverter_power_kw
        self._shading_profile = shading_profile
        self._session = session

    def energy_wh(self, slot: str | None = None) -> dict[datetime, float]:
        """Estimate energy by UTC hour end, before shared clipping for one plane."""
        if not self.last_update_success:
            return {}
        irradiance = self.data or {}
        efficiency = 1 - self.loss_percent / 100
        per_plane: list[dict[datetime, float]] = []
        for name, geometry in self.geometries.items():
            if geometry.peak_power_kwp is None or (slot is not None and name != slot):
                continue
            # Relative to 1000 W/m², one hour at the nominal kWp yields kWh.
            # The two factors of 1000 cancel when the result is expressed in Wh.
            factor = geometry.peak_power_kwp * efficiency
            corrections = self._thermal_factors.get(name, {})
            per_plane.append({
                end: wh
                for end, value in irradiance.get(name, {}).items()
                if self.temperature is None or end in corrections
                if math.isfinite(wh := value * factor * corrections.get(end, 1.0))
            })
        if not per_plane:
            return {}
        if slot is not None:
            return per_plane[0]

        complete_hours = set(per_plane[0]).intersection(*per_plane[1:])
        limit_wh = (
            self.inverter_power_kw * 1000
            if self.inverter_power_kw is not None
            else math.inf
        )
        return {
            end: wh
            for end in sorted(complete_hours)
            if math.isfinite(wh := min(sum(plane[end] for plane in per_plane), limit_wh))
        }

    async def _async_update_data(self) -> dict[str, dict[datetime, float]]:
        if self.target.latitude is None or self.target.longitude is None:
            return {slot: {} for slot in self.geometries}

        profiles: dict[str, tuple[Horizon, ...]] = {}
        if self._shading_profile:
            try:
                profiles = await self.hass.async_add_executor_job(
                    load_shading_profile, self.hass.config.path(DOMAIN), self._shading_profile
                )
            except ValueError:
                # Retry next refresh. Never publish an unexpectedly unshaded forecast.
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="panel_shading_profile_unavailable",
                ) from None

        # Share weather data even if identical planes have different local horizons.
        planes = list(dict.fromkeys(self.geometries.values()))
        split = {plane for slot, plane in self.geometries.items() if slot in profiles}
        results = await asyncio.gather(
            *(self._fetch_plane(plane, plane in split) for plane in planes)
        )
        by_geometry = dict(zip(planes, results, strict=True))
        forecasts = {}
        for slot, plane in self.geometries.items():
            payload = by_geometry[plane]
            if slot not in profiles:
                forecasts[slot] = parse_panel_forecast(payload)
                continue
            forecasts[slot] = await self.hass.async_add_executor_job(
                shaded_forecast, payload, plane, profiles[slot],
                self.target.latitude, self.target.longitude,
            )
        # Keep the irradiance series physical. Replace all power corrections together
        # once the shade calculations for this update have completed.
        if self.temperature is not None:
            self._thermal_factors = {
                slot: thermal_factors(forecasts[slot], by_geometry[plane], self.temperature)
                for slot, plane in self.geometries.items()
            }
        return forecasts

    async def _fetch_plane(self, plane: PanelGeometry, split: bool) -> Any:
        hourly = "global_tilted_irradiance"
        if split:
            hourly += ",shortwave_radiation,diffuse_radiation"
        if self.temperature is not None:
            hourly += ",temperature_2m,wind_speed_10m"
        query = {
            "latitude": self.target.latitude,
            "longitude": self.target.longitude,
            "models": "meteoswiss_icon_seamless",
            "hourly": hourly,
            "past_hours": CALENDAR_PAST_HOURS,
            "forecast_hours": FORECAST_HOURS,
            "timezone": "Europe/Zurich",
            "timeformat": "unixtime",
            "tilt": plane.tilt,
            "azimuth": plane.provider_azimuth,
        }
        if self.temperature is not None:
            query.update(temperature_unit="celsius", wind_speed_unit="ms")
        if self.target.elevation is not None:
            query["elevation"] = self.target.elevation
        try:
            payload = await async_get_json(
                self._session,
                f"{OPEN_METEO_BASE_URL}?{urlencode(query)}",
                host=FORECAST_HOST,
            )
        except (aiohttp.ClientError, TimeoutError, TypeError, ValueError):
            # Either plane can recover on the next regular refresh; don't log
            # provider exception chains that can contain forecast coordinates.
            _LOGGER.debug("Module-plane irradiance forecast unavailable")
            return {}
        return payload


class OpenMeteoPollenCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Schedule modelled pollen/AQ and retain independent optional UV status."""

    def __init__(
        self,
        hass: HomeAssistant,
        latitude: float,
        longitude: float,
        update_interval: int = 1800,  # 30 minutes default
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        """Initialize."""
        self.latitude = latitude
        self.longitude = longitude
        self._session = session
        self.client = OpenMeteoPollenClient(latitude, longitude, session)
        self._uv_last_update_success: bool | None = None

        # Ensure minimum update interval
        if update_interval < MIN_UPDATE_INTERVAL:
            _LOGGER.warning(
                "Update interval %s is below minimum %s, using minimum",
                update_interval,
                MIN_UPDATE_INTERVAL,
            )
            update_interval = MIN_UPDATE_INTERVAL

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_pollen",
            update_interval=timedelta(seconds=update_interval),
        )

    def _log_uv_availability(self, available: bool) -> None:
        """Log each optional-source outage and recovery once, without URLs."""
        if self._uv_last_update_success is available:
            return
        if not available:
            _LOGGER.info("Optional UV response unavailable")
        elif self._uv_last_update_success is False:
            _LOGGER.info("Optional UV response recovered")
        self._uv_last_update_success = available

    async def _async_update_data(self) -> dict[str, Any]:
        """Share a validated current-hour cache and log only HA transitions."""
        cache = get_current_weather_cache()
        cache_key = f"pollen:{self.latitude},{self.longitude}"
        # Pollen keys hold the modelled pollen/AQ dictionaries written below.
        data: dict[str, Any] | None = cache.get(cache_key)
        if data is not None:
            if _pollen_is_current_hour(
                data.get("last_update")
            ) and _pollen_has_current_values(data):
                self._log_uv_availability(data.get("uv_available", True))
                return data
            cache.invalidate(cache_key)
        try:
            data = await self.client.async_get_data()
        except OpenMeteoPollenError:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="modelled_pollen_air_quality_unavailable",
            ) from None
        self._log_uv_availability(data["uv_available"])
        cache.set(cache_key, data, ttl=1800.0)
        return data


class MeteoSwissHourlyPrecipitationCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Schedule official hourly/archive imports and translate failures for HA."""

    def __init__(
        self,
        hass: HomeAssistant,
        station_id: str,
        session: aiohttp.ClientSession,
        *,
        asset_periods: tuple[str, ...] = ("now",),
        update_interval: timedelta = HOURLY_UPDATE_INTERVAL,
        lookback_months: int | None = None,
    ) -> None:
        """Initialize the hourly precipitation coordinator."""
        self.station_id = station_id.lower()
        self._session = session
        self._asset_periods = asset_periods
        self._lookback_months = lookback_months
        self.client = MeteoSwissHourlyPrecipitationClient(
            station_id, session, asset_periods=asset_periods
        )
        self.importer = MeteoSwissPrecipitationImporter(
            hass,
            self.client,
            asset_periods=asset_periods,
            lookback_months=lookback_months,
        )
        self.statistic_id = self.importer.statistic_id
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_hourly_precipitation_{'_'.join(asset_periods)}",
            update_interval=update_interval,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Keep each former failure category and HA availability message."""
        try:
            return await self.importer.async_import()
        except HourlyPrecipitationMetadataError:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="precipitation_metadata_unavailable",
            ) from None
        except HourlyPrecipitationURLsMissing:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="precipitation_downloads_missing",
            ) from None
        except HourlyPrecipitationDataMissing:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="precipitation_data_empty",
            ) from None
        except HourlyPrecipitationQueueError:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="precipitation_queue_failed",
            ) from None


class MeteoSwissHgtCoordinator(DataUpdateCoordinator[HgtImportResult]):
    """No new source coordinates, sessions or provider credentials."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: MeteoSwissConfigEntry,
        station: str,
        session: aiohttp.ClientSession,
    ) -> None:
        self.station = station_code(station)
        self.manager = get_hgt_manager(hass)
        self.manager.register(entry.entry_id, self.station, session)
        entry.async_on_unload(
            lambda: self.manager.release(entry.entry_id, self.station)
        )
        self.issue_id = f"hgt_ogd_import_blocked_{entry.entry_id}"
        self._next_retry_seconds = _HGT_INITIAL_RETRY_SECONDS
        entry.async_on_unload(
            lambda: ir.async_delete_issue(hass, DOMAIN, self.issue_id)
        )
        super().__init__(
            hass,
            _HGT_LOGGER,
            name=f"{DOMAIN}_hgt_ogd",
            config_entry=entry,
            update_interval=HGT_REFRESH_INTERVAL,
        )

    async def _async_update_data(self) -> HgtImportResult:
        cancelled = False
        try:
            data = await self.manager.async_refresh(self.station, datetime.now(UTC))
            ir.async_delete_issue(self.hass, DOMAIN, self.issue_id)
            self._next_retry_seconds = _HGT_INITIAL_RETRY_SECONDS
            return data
        except asyncio.CancelledError:
            cancelled = True
            raise
        except HgtError as error:
            if str(error) in {"statistics_conflict", "ownership_unavailable"}:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    self.issue_id,
                    is_fixable=False,
                    is_persistent=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="hgt_ogd_import_blocked",
                )
                raise UpdateFailed(
                    translation_domain=DOMAIN, translation_key="hgt_ogd_conflict"
                ) from None
            raise UpdateFailed(
                retry_after=self._transient_retry_delay(),
                translation_domain=DOMAIN,
                translation_key="hgt_ogd_unavailable",
            ) from None
        except Exception:
            raise UpdateFailed(
                retry_after=self._transient_retry_delay(),
                translation_domain=DOMAIN,
                translation_key="hgt_ogd_unavailable",
            ) from None
        finally:
            # Ownership was persisted before native writes. Leave it intact on
            # unload; the next normal refresh or removal inspects it after commit.
            if not cancelled:
                await self.manager.async_sync_issue()

    def _transient_retry_delay(self) -> int:
        """Use Core's single polling timer; do not strand failures for six hours."""
        retry_after = self._next_retry_seconds
        self._next_retry_seconds = min(retry_after * 2, _HGT_MAX_RETRY_SECONDS)
        return retry_after
