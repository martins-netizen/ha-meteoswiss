"""UI setup with source validation, recoverable errors and duplicate guards."""

from __future__ import annotations

import asyncio
import math
import re
from abc import abstractmethod
from typing import Any, NotRequired, TypedDict

import probatio as vol
from homeassistant import data_entry_flow
from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigEntryBaseFlow,
    ConfigFlow,
    ConfigFlowContext,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.field_visibility import FieldCondition
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)
from homeassistant.helpers.translation import async_get_translations

from .const import (
    CONF_DATA_SOURCE,
    CONF_FORECAST_LOCATION,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_POLLEN_STATION,
    CONF_POSTAL_CODE,
    CONF_STATION_ID,
    CONF_STATION_NAME,
    CONF_UPDATE_INTERVAL,
    DATA_SOURCE_METEOSWISS,
    DATA_SOURCE_OPENMETEO,
    DEFAULT_API_TIMEOUT,
    DEFAULT_POLLEN_STATION,
    DEFAULT_UPDATE_INTERVAL_SEC,
    DOMAIN,
    POLLEN_STATIONS,
)
from .coordinator import MeteoSwissDataUpdateCoordinator, OpenMeteoDataUpdateCoordinator
from .forecast import IconForecastClient, IconForecastError
from .forecast_location_client import (
    ForecastCatalogueUnavailable,
    MeteoSwissForecastCatalogueClient,
)
from .forecast_location_config import encode_forecast_location, resolve_forecast_target
from .forecast_locations import ForecastLocation, search_forecast_locations
from .panel_forecast import (
    CONF_PANEL_FORECAST_ENABLED,
    CONF_PANEL_INVERTER_POWER,
    CONF_PANEL_LOSS_PERCENT,
    DEFAULT_PANEL_LOSS_PERCENT,
    PANEL_DEFAULTS,
    PANEL_SLOTS,
    panel_geometries,
)
from .panel_shading import CONF_PANEL_SHADING_PROFILE, load_shading_profile
from .panel_temperature import (
    CONF_PANEL_TEMPERATURE_COEFFICIENT,
    CONF_PANEL_TEMPERATURE_ENABLED,
    CONF_PANEL_TEMPERATURE_HEIGHT,
    CONF_PANEL_TEMPERATURE_LOSS_PERCENT,
    CONF_PANEL_TEMPERATURE_VENTILATED,
    temperature_model,
)
from .repair_issues import async_sync_forecast_location_issue
from .runtime_data import MeteoSwissConfigEntry
from .stations_map import WeatherStation, get_stations_map, parse_station_catalogue
from .station_reserve import (
    CONF_STATION_RESERVE_APP_TEMPERATURE,
    CONF_STATION_RESERVE_FALLBACK,
    CONF_STATION_RESERVE_SHADOW,
    PERIOD as STATION_PERIOD,
)
from .weather_data import weather_number

WARNING_POSTCODE = re.compile(r"[1-9][0-9]{3}")
FORECAST_QUERY_MIN_LENGTH = 2
FORECAST_QUERY_MAX_LENGTH = 128
_PANEL_YIELD_FIELDS: dict[str, float | None] = {
    **{f"panel_{slot}_peak_power": None for slot in PANEL_SLOTS},
    CONF_PANEL_LOSS_PERCENT: 100,
    CONF_PANEL_INVERTER_POWER: None,
}
_TEMPERATURE_FIELDS = {
    CONF_PANEL_TEMPERATURE_COEFFICIENT: (-1, 0),
    CONF_PANEL_TEMPERATURE_HEIGHT: (0, 500),
    CONF_PANEL_TEMPERATURE_LOSS_PERCENT: (0, 100),
}
STATION_MAP_URLS = {
    "de": (
        "https://www.meteoschweiz.admin.ch/"
        "service-und-publikationen/applikationen/messnetze.html"
    ),
    "en": (
        "https://www.meteoswiss.admin.ch/"
        "services-and-publications/applications/measuring-networks.html"
    ),
    "fr": (
        "https://www.meteosuisse.admin.ch/"
        "services-et-publications/applications/reseaux-de-mesure.html"
    ),
    "it": (
        "https://www.meteosvizzera.admin.ch/"
        "servizi-e-pubblicazioni/applicazioni/reti-di-misura.html"
    ),
}
_RESERVE_MODE = "station_reserve_mode"
_RESERVE_KEYS = (
    CONF_STATION_RESERVE_SHADOW,
    CONF_STATION_RESERVE_FALLBACK,
    CONF_STATION_RESERVE_APP_TEMPERATURE,
)
_RESERVE_MODES: dict[str, tuple[str, ...]] = {
    "off": (),
    "compare": (CONF_STATION_RESERVE_SHADOW,),
    "ogd": (CONF_STATION_RESERVE_FALLBACK,),
    "ogd_app": (CONF_STATION_RESERVE_FALLBACK, CONF_STATION_RESERVE_APP_TEMPERATURE),
}


def _regular_station(entry: ConfigEntry) -> bool:
    """Offer the reserve only where it can run."""
    interval: object = entry.options.get(
        CONF_UPDATE_INTERVAL,
        entry.data.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL_SEC),
    )
    return interval == STATION_PERIOD


def _reserve_mode(entry: ConfigEntry) -> str:
    """Preserve the effective b1 mode without inferring consent for the App."""
    if entry.options.get(CONF_STATION_RESERVE_FALLBACK) is True:
        if entry.options.get(CONF_STATION_RESERVE_APP_TEMPERATURE) is True:
            return "ogd_app"
        return "ogd"
    if entry.options.get(CONF_STATION_RESERVE_SHADOW) is True:
        return "compare"
    return "off"


def _has_matching_meteoswiss_entry(
    entries: list[ConfigEntry], station_id: str, postal_code: str
) -> bool:
    """Include legacy entries without unique IDs or an explicit source."""
    for entry in entries:
        data = entry.data
        if data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS) != DATA_SOURCE_METEOSWISS:
            continue
        if (
            str(data.get(CONF_STATION_ID, "")).strip().lower()
            == station_id.strip().lower()
            and str(data.get(CONF_POSTAL_CODE, "")).strip() == postal_code.strip()
        ):
            return True
    return False


def _has_matching_openmeteo_entry(
    entries: list[ConfigEntry],
    latitude: float | None,
    longitude: float | None,
    postal_code: str,
) -> bool:
    """Match existing location/postcode entries, including entries without IDs."""
    for entry in entries:
        data = entry.data
        if data.get(CONF_DATA_SOURCE) != DATA_SOURCE_OPENMETEO:
            continue
        if (
            data.get(CONF_LATITUDE) == latitude
            and data.get(CONF_LONGITUDE) == longitude
            and str(data.get(CONF_POSTAL_CODE, "")).strip() == postal_code
        ):
            return True
    return False


def _station_choices(stations: list[WeatherStation]) -> list[dict[str, Any]]:
    return [
        {
            "id": station.station_id.lower(),
            "name": station.name,
            "canton": station.canton or "",
            "label": f"{station.name} ({station.station_id.upper()})",
            "lat": station.latitude,
            "lon": station.longitude,
        }
        for station in sorted(stations, key=lambda item: item.name)
    ]


def _parse_stations(content: bytes) -> list[dict[str, Any]]:
    """Compatibility projection of the shared provider-column parser."""
    try:
        return _station_choices(list(parse_station_catalogue(content).values()))
    except (ValueError, UnicodeError):
        return []


def _forecast_query_field(
    action_field: str, query: object
) -> data_entry_flow.Optional:
    """Show the search field only while the search action is selected."""
    return data_entry_flow.Optional(
        "query",
        visible={"field": action_field, "value": "search"},
        description=(
            {"suggested_value": query}
            if isinstance(query, str) and len(query) <= FORECAST_QUERY_MAX_LENGTH
            else None
        ),
    )


class _FlowContext(ConfigFlowContext, total=False):
    """Language may be supplied by the caller of a setup or options flow."""

    language: str


class _EntryUpdates(TypedDict):
    """Changes passed to either Home Assistant entry update API."""

    data: dict[str, Any]
    options: dict[str, Any]
    title: NotRequired[str]
    unique_id: NotRequired[str]


class _LocationFlowMixin(ConfigEntryBaseFlow):
    """Share validated location search between setup and existing-entry options."""

    context: _FlowContext

    @abstractmethod
    def _finish_forecast_selection(self, *, change: bool) -> ConfigFlowResult:
        """Commit the selected point through the current flow."""

    def _station_map_placeholders(self) -> dict[str, str]:
        """Keep static external URLs outside HA's translated strings."""
        language = self.context.get("language", self.hass.config.language)
        return {
            "station_map_url": STATION_MAP_URLS.get(language, STATION_MAP_URLS["en"])
        }

    def _init_location_flow(self) -> None:
        self._stations: list[dict[str, Any]] = []
        self._pending_data: dict[str, Any] = {}
        self._pending_title = ""
        self._catalogue_client: MeteoSwissForecastCatalogueClient | None = None
        self._candidates: dict[str, ForecastLocation] = {}
        self._candidate_labels: dict[str, str] = {}
        self._selected_location: ForecastLocation | None = None
        self._query = ""
        self._confirmation_step_id = "forecast_confirm"

    async def _load_stations(self) -> list[dict[str, Any]]:
        """Reuse HA's TLS-verified session; a failed catalogue remains retryable."""
        stations = await get_stations_map(
            session=async_get_clientsession(self.hass), retry=True
        )
        return _station_choices(stations.get_all_stations())

    async def _validate_source(
        self,
        *,
        station_id: str | None = None,
        latitude: float = 0,
        longitude: float = 0,
    ) -> bool:
        """Use the same observation contract as setup, with a bounded total wait."""
        session = async_get_clientsession(self.hass)
        coordinator: MeteoSwissDataUpdateCoordinator | OpenMeteoDataUpdateCoordinator
        if station_id is not None:
            coordinator = MeteoSwissDataUpdateCoordinator(
                self.hass, station_id, DEFAULT_UPDATE_INTERVAL_SEC, session=session
            )
        else:
            coordinator = OpenMeteoDataUpdateCoordinator(
                self.hass,
                latitude,
                longitude,
                DEFAULT_UPDATE_INTERVAL_SEC,
                session=session,
            )
        try:
            async with asyncio.timeout(DEFAULT_API_TIMEOUT.total):
                # No listeners are registered, so this schedules no polling.
                await coordinator.async_refresh()
        except TimeoutError:
            return False
        return coordinator.last_update_success

    async def _forecast_labels(self) -> dict[str, str]:
        language = self.context.get("language", self.hass.config.language)
        translations = await async_get_translations(
            self.hass, language, "selector", {DOMAIN}
        )
        prefix = f"component.{DOMAIN}.selector.forecast_point_type.options."
        return {
            key.removeprefix(prefix): value
            for key, value in translations.items()
            if key.startswith(prefix)
        }

    @staticmethod
    def _point_label(location: ForecastLocation, labels: dict[str, str]) -> str:
        point = location.point
        name = f"{point.postal_code} {point.name}" if point.postal_code else point.name
        height = (
            labels["unknown_height"]
            if point.altitude_masl is None
            else f"{point.altitude_masl:g} m"
        )
        return f"{name} · {labels[str(point.point_type)]} · {height}"

    async def async_step_forecast_location(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Keep the base location or search directly from the forecast form."""
        errors = {}
        values = user_input or {}
        target = resolve_forecast_target(self._pending_data, None, None)
        if user_input is not None:
            action = user_input.get("action")
            if action == "search":
                error = await self._async_search_forecast(user_input.get("query"))
                if error is None:
                    return await self.async_step_forecast_select()
                errors["base"] = error
            elif action == "keep" and target.status != "invalid":
                return self._finish_forecast_selection(change=False)
            else:
                errors["base"] = "invalid_forecast_selection"
        labels = await self._forecast_labels()
        current = (
            self._point_label(target.location, labels)
            if target.location
            else labels[target.status]
        )
        actions = ["keep", "search"]
        return self.async_show_form(
            step_id="forecast_location",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "action",
                        description=(
                            {"suggested_value": "search"}
                            if values.get("action") == "search"
                            else None
                        ),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=actions,
                            translation_key="forecast_location_action",
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    _forecast_query_field("action", values.get("query")): TextSelector(),
                }
            ),
            description_placeholders={"current_location": current},
            errors=errors,
        )

    async def async_step_forecast_search(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user search again without applying the pending location."""
        errors = {}
        error = await self._async_search_forecast(
            user_input.get("query") if user_input is not None else None
        )
        if user_input is not None:
            if error is None:
                return await self.async_step_forecast_select()
            errors["base"] = error
        return self.async_show_form(
            step_id="forecast_search",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "query", description={"suggested_value": self._query}
                    ): vol.All(
                        str,
                        vol.Length(
                            min=FORECAST_QUERY_MIN_LENGTH, max=FORECAST_QUERY_MAX_LENGTH
                        ),
                    )
                }
            ),
        )

    async def _async_search_forecast(self, query: object) -> str | None:
        """Clear any previous selection before validating and searching locally."""
        self._candidates.clear()
        self._candidate_labels.clear()
        self._selected_location = None
        if not isinstance(query, str):
            return "invalid_forecast_query"
        query = query.strip()
        if not FORECAST_QUERY_MIN_LENGTH <= len(query) <= FORECAST_QUERY_MAX_LENGTH:
            return "invalid_forecast_query"
        self._query = query
        return await self._async_find_candidates()

    async def _async_find_candidates(self) -> str | None:
        if self._catalogue_client is None:
            self._catalogue_client = MeteoSwissForecastCatalogueClient(
                async_get_clientsession(self.hass)
            )
        try:
            catalogue = await self._catalogue_client.async_get_catalogue()
            results = await self.hass.async_add_executor_job(
                search_forecast_locations, catalogue, self._query
            )
        except ForecastCatalogueUnavailable:
            return "forecast_catalogue_unavailable"
        if not results.points:
            return "forecast_no_matches"
        if results.truncated:
            return "forecast_too_many_matches"
        labels = await self._forecast_labels()
        for point in results.points:
            key = f"{point.point_type}:{point.point_id}"
            location = ForecastLocation(point, catalogue.sha256, catalogue.retrieved_at)
            self._candidates[key] = location
            # Coordinates distinguish equal name/type/height records.
            self._candidate_labels[key] = (
                f"{self._point_label(location, labels)} · {point.latitude}, {point.longitude}"
            )
        return None

    async def async_step_forecast_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Never select the first result automatically, even for a single match."""
        if not self._candidates:
            return await self.async_step_forecast_search()
        errors = {}
        if user_input is not None:
            key = user_input.get("point")
            if isinstance(key, str) and key in self._candidates:
                self._selected_location = self._candidates[key]
                return await self.async_step_forecast_confirm()
            errors["base"] = "invalid_forecast_selection"
        return self.async_show_form(
            step_id="forecast_select",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required("point"): SelectSelector(
                        SelectSelectorConfig(
                            options=[
                                SelectOptionDict(value=key, label=label)
                                for key, label in self._candidate_labels.items()
                            ],
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def _validate_forecast(self) -> bool:
        """Check a chosen point with the actual client, without scheduling polling."""
        assert self._selected_location is not None
        point = self._selected_location.point
        client = IconForecastClient(
            point.latitude,
            point.longitude,
            async_get_clientsession(self.hass),
            elevation=point.altitude_masl,
        )
        try:
            async with asyncio.timeout(DEFAULT_API_TIMEOUT.total):
                await client.async_get_data()
        except (IconForecastError, TimeoutError):
            return False
        return True

    async def async_step_forecast_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Only explicit submission may commit a changed location."""
        errors = {}
        if user_input is not None:
            if user_input.get("search_again", False):
                return await self.async_step_forecast_search()
            if self._selected_location is None or await self._validate_forecast():
                return self._finish_forecast_selection(change=True)
            errors["base"] = "cannot_connect"
        labels = await self._forecast_labels()
        description = (
            self._point_label(self._selected_location, labels)
            if self._selected_location
            else labels["legacy"]
        )
        return self.async_show_form(
            step_id=self._confirmation_step_id,
            errors=errors,
            data_schema=vol.Schema({vol.Optional("search_again", default=False): bool}),
            description_placeholders={
                "location": description,
                "postal_code": self._pending_data.get(CONF_POSTAL_CODE, "—"),
                **self._forecast_confirmation_details(),
            },
            last_step=True,
        )

    def _forecast_confirmation_details(self) -> dict[str, str]:
        return {}


class _SettingsFlowMixin(_LocationFlowMixin):
    """Share atomic settings validation and commit preparation across HA routes."""

    _settings_step_id: str
    _settings_confirm_step_id: str

    @abstractmethod
    def _apply_settings(
        self, entry: ConfigEntry, updates: _EntryUpdates
    ) -> ConfigFlowResult:
        """Commit the staged update through the active settings route."""

    def _init_settings_flow(self) -> None:
        self._init_location_flow()
        self._original_data: dict[str, Any] | None = None
        self._original_options: dict[str, Any] = {}
        self._pending_options: dict[str, Any] = {}
        self._settings_input: dict[str, Any] = {}
        self._settings_stations_loaded = False

    def _panel_settings_fields(self) -> dict[vol.Marker, object]:
        """Show the optional solar forecast settings."""
        values = {**self._original_options, **self._settings_input}
        visible: FieldCondition = {"field": CONF_PANEL_FORECAST_ENABLED, "value": True}
        fields: dict[vol.Marker, object] = {
            vol.Optional(
                CONF_PANEL_FORECAST_ENABLED,
                default=values.get(CONF_PANEL_FORECAST_ENABLED, False),
            ): BooleanSelector()
        }
        for slot in PANEL_SLOTS:
            tilt, azimuth = PANEL_DEFAULTS[slot]
            for metric, default, maximum in (
                ("tilt", tilt, 90), ("azimuth", azimuth, 360)
            ):
                key = f"panel_{slot}_{metric}"
                fields[
                    data_entry_flow.Optional(
                        key,
                        default=values.get(key, default),
                        visible=visible,
                    )
                ] = NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=maximum,
                        step=0.1,
                        unit_of_measurement="°",
                        mode=NumberSelectorMode.BOX,
                    )
                )
        yield_values = self._settings_input or self._original_options
        fields[
            data_entry_flow.Optional(
                CONF_PANEL_TEMPERATURE_ENABLED,
                default=values.get(CONF_PANEL_TEMPERATURE_ENABLED, False),
                visible=visible,
            )
        ] = BooleanSelector()
        static: FieldCondition = {"field": CONF_PANEL_TEMPERATURE_ENABLED, "value": False}
        thermal: FieldCondition = {"field": CONF_PANEL_TEMPERATURE_ENABLED, "value": True}
        for key, numeric_max in _PANEL_YIELD_FIELDS.items():
            suggested_value = weather_number(yield_values.get(key), 0, numeric_max)
            if key == CONF_PANEL_LOSS_PERCENT and yield_values.get(
                CONF_PANEL_TEMPERATURE_ENABLED
            ):
                suggested_value = self._original_options.get(key, DEFAULT_PANEL_LOSS_PERCENT)
            if (
                key == CONF_PANEL_LOSS_PERCENT
                and not self._settings_input
                and suggested_value is None
            ):
                suggested_value = DEFAULT_PANEL_LOSS_PERCENT
            selector_config = NumberSelectorConfig(
                min=0, step="any", mode=NumberSelectorMode.BOX
            )
            if numeric_max is not None:
                selector_config["max"] = numeric_max
            fields[
                data_entry_flow.Optional(
                    key,
                    description=(
                        {"suggested_value": suggested_value}
                        if suggested_value is not None
                        else None
                    ),
                    visible=[visible, static] if key == CONF_PANEL_LOSS_PERCENT else visible,
                )
            ] = NumberSelector(selector_config)
        for key, (minimum, maximum) in _TEMPERATURE_FIELDS.items():
            suggested_value = weather_number(yield_values.get(key), minimum, maximum)
            fields[
                data_entry_flow.Optional(
                    key,
                    description=(
                        {"suggested_value": suggested_value}
                        if suggested_value is not None
                        else None
                    ),
                    visible=[visible, thermal],
                )
            ] = NumberSelector(
                NumberSelectorConfig(
                    min=minimum, max=maximum, step="any", mode=NumberSelectorMode.BOX
                )
            )
        fields[
            data_entry_flow.Optional(
                CONF_PANEL_TEMPERATURE_VENTILATED,
                default=values.get(CONF_PANEL_TEMPERATURE_VENTILATED, True),
                visible=[visible, thermal],
            )
        ] = BooleanSelector()
        profile = yield_values.get(CONF_PANEL_SHADING_PROFILE)
        fields[
            data_entry_flow.Optional(
                CONF_PANEL_SHADING_PROFILE,
                description=(
                    {"suggested_value": profile} if isinstance(profile, str) else None
                ),
                visible=visible,
            )
        ] = TextSelector()
        return fields

    async def _stage_panel_settings(self, user_input: dict[str, Any]) -> str | None:
        """Apply submitted values, preserving solar settings while disabled."""
        enabled = user_input.get(
            CONF_PANEL_FORECAST_ENABLED,
            self._pending_options.get(CONF_PANEL_FORECAST_ENABLED, False),
        )
        if not enabled:
            self._pending_options.pop(CONF_PANEL_FORECAST_ENABLED, None)
            return None
        options = {**self._pending_options, CONF_PANEL_FORECAST_ENABLED: True}
        for slot in PANEL_SLOTS:
            tilt, azimuth = PANEL_DEFAULTS[slot]
            for metric, default in (("tilt", tilt), ("azimuth", azimuth)):
                key = f"panel_{slot}_{metric}"
                options[key] = user_input.get(key, options.get(key, default))
        if len(panel_geometries(options)) != len(PANEL_SLOTS):
            return "invalid_panel_geometry"
        try:
            model = temperature_model(user_input)
        except ValueError:
            return "invalid_panel_temperature"
        if model is None:
            for key in (
                CONF_PANEL_TEMPERATURE_ENABLED,
                CONF_PANEL_TEMPERATURE_VENTILATED,
                *_TEMPERATURE_FIELDS,
            ):
                options.pop(key, None)
        else:
            options.update(
                {
                    CONF_PANEL_TEMPERATURE_ENABLED: True,
                    CONF_PANEL_TEMPERATURE_COEFFICIENT: model.gamma,
                    CONF_PANEL_TEMPERATURE_HEIGHT: model.height,
                    CONF_PANEL_TEMPERATURE_VENTILATED: model.ventilated,
                    CONF_PANEL_TEMPERATURE_LOSS_PERCENT: model.loss_percent,
                }
            )
        for key, maximum in _PANEL_YIELD_FIELDS.items():
            if key == CONF_PANEL_LOSS_PERCENT and model is not None:
                # Keep the static value for later, never apply both loss factors.
                continue
            raw = user_input.get(key)
            if raw is None:
                options.pop(key, None)
                continue
            value = weather_number(raw, 0, maximum)
            if value is None:
                return "invalid_panel_energy"
            neutral_value = (
                DEFAULT_PANEL_LOSS_PERCENT if key == CONF_PANEL_LOSS_PERCENT else 0
            )
            if value == neutral_value:
                options.pop(key, None)
            else:
                options[key] = value
        filename = user_input.get(CONF_PANEL_SHADING_PROFILE, "").strip()
        if filename:
            try:
                await self.hass.async_add_executor_job(
                    load_shading_profile, self.hass.config.path(DOMAIN), filename
                )
            except ValueError:
                return "invalid_panel_shading_profile"
            options[CONF_PANEL_SHADING_PROFILE] = filename
        else:
            options.pop(CONF_PANEL_SHADING_PROFILE, None)
        self._pending_options = options
        return None

    def _duplicate_observation(self, data: dict[str, Any]) -> bool:
        others = [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.entry_id != self._settings_entry.entry_id
        ]
        if data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS) == DATA_SOURCE_METEOSWISS:
            return _has_matching_meteoswiss_entry(
                others, data.get(CONF_STATION_ID, ""), data.get(CONF_POSTAL_CODE, "")
            )
        return _has_matching_openmeteo_entry(
            others,
            data.get(CONF_LATITUDE),
            data.get(CONF_LONGITUDE),
            data.get(CONF_POSTAL_CODE, ""),
        )

    async def _stage_station(self, data: dict[str, Any], station_id: str) -> str | None:
        previous = str(self._settings_entry.data.get(CONF_STATION_ID, "")).strip().lower()
        if station_id == previous:
            return None
        if not self._stations:
            self._stations = await self._load_stations()
        station = next(
            (item for item in self._stations if item["id"] == station_id), None
        )
        if station is None:
            return "station_not_found"
        if not await self._validate_source(station_id=station_id):
            return "cannot_connect"
        data.update(
            {
                CONF_STATION_ID: station_id,
                CONF_STATION_NAME: station["name"],
                CONF_LATITUDE: station["lat"],
                CONF_LONGITUDE: station["lon"],
            }
        )
        return None

    async def _stage_coordinates(
        self, data: dict[str, Any], lat: float, lon: float
    ) -> str | None:
        if not (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        ):
            return "invalid_location"
        previous = self._settings_entry.data
        if (lat, lon) != (
            previous.get(CONF_LATITUDE),
            previous.get(CONF_LONGITUDE),
        ) and not await self._validate_source(latitude=lat, longitude=lon):
            return "cannot_connect"
        data.update({CONF_LATITUDE: lat, CONF_LONGITUDE: lon})
        return None

    async def _stage_settings(
        self, user_input: dict[str, Any], station_based: bool
    ) -> tuple[dict[str, Any], dict[str, str]]:
        assert self._original_data is not None
        data = dict(self._original_data)
        errors = {}
        pollen = user_input.get(CONF_POLLEN_STATION)
        postcode = user_input[CONF_POSTAL_CODE].strip()
        data[CONF_POSTAL_CODE] = postcode
        if not isinstance(pollen, str) or pollen not in POLLEN_STATIONS:
            errors[CONF_POLLEN_STATION] = "invalid_pollen_station"
        if not WARNING_POSTCODE.fullmatch(postcode):
            errors[CONF_POSTAL_CODE] = "invalid_postal_code"
        if errors:
            return data, errors
        if station_based:
            error = await self._stage_station(
                data, user_input[CONF_STATION_ID].strip().lower()
            )
        else:
            error = await self._stage_coordinates(
                data, user_input[CONF_LATITUDE], user_input[CONF_LONGITUDE]
            )
        if error is not None:
            errors["base"] = error
        elif self._duplicate_observation(data):
            errors["base"] = "already_configured"
        return data, errors

    async def _settings_forecast_action(
        self, action: str, station_based: bool, query: object
    ) -> ConfigFlowResult:
        if action == "search":
            error = await self._async_search_forecast(query)
            if error is None:
                return await self.async_step_forecast_select()
            return await self._settings_form(station_based, {"base": error})
        if action == "base":
            self._selected_location = None
            return await self.async_step_forecast_confirm()
        if (
            action == "keep"
            and resolve_forecast_target(self._pending_data, None, None).status
            != "invalid"
        ):
            return self._finish_forecast_selection(change=False)
        return await self._settings_form(
            station_based, {"base": "invalid_forecast_selection"}
        )

    async def _async_step_settings(
        self, entry: ConfigEntry, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use one transaction for Configure and the native Reconfigure route."""
        self._settings_entry = entry
        self._confirmation_step_id = self._settings_confirm_step_id
        if self._original_data is None:
            self._original_data = dict(entry.data)
            self._original_options = dict(entry.options)
            self._pending_data = dict(entry.data)
            self._pending_options = dict(entry.options)
            self._pending_title = entry.title
        station_based = (
            entry.data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS)
            == DATA_SOURCE_METEOSWISS
        )
        if station_based and not self._settings_stations_loaded:
            self._stations = await self._load_stations()
            self._settings_stations_loaded = True
        if user_input is None:
            return await self._settings_form(station_based, {})
        self._settings_input = dict(user_input)
        data, errors = await self._stage_settings(user_input, station_based)
        if errors:
            return await self._settings_form(station_based, errors)
        if (error := await self._stage_panel_settings(user_input)) is not None:
            return await self._settings_form(station_based, {"base": error})
        self._pending_data = data
        self._pending_options[CONF_POLLEN_STATION] = user_input[CONF_POLLEN_STATION]
        if station_based and _regular_station(entry):
            mode = user_input.get(_RESERVE_MODE, _reserve_mode(entry))
            for key in _RESERVE_KEYS:
                self._pending_options.pop(key, None)
            self._pending_options.update(dict.fromkeys(_RESERVE_MODES[mode], True))

        return await self._settings_forecast_action(
            user_input["forecast_action"], station_based, user_input.get("query")
        )

    async def _settings_form(
        self, station_based: bool, errors: dict[str, str]
    ) -> ConfigFlowResult:
        entry = self._settings_entry
        values = {
            **entry.data,
            CONF_POLLEN_STATION: entry.options.get(
                CONF_POLLEN_STATION, DEFAULT_POLLEN_STATION
            ),
            **self._settings_input,
        }
        schema: dict[vol.Marker, object] = {}
        if station_based:
            choices = {station["id"]: station["label"] for station in self._stations}
            current = str(entry.data.get(CONF_STATION_ID, "")).strip().lower()
            choices.setdefault(
                current, entry.data.get(CONF_STATION_NAME, current.upper())
            )
            schema[
                vol.Required(
                    CONF_STATION_ID,
                    default=str(values.get(CONF_STATION_ID, current)).strip().lower(),
                )
            ] = vol.In(choices) if self._stations else str
        else:
            for key in (CONF_LATITUDE, CONF_LONGITUDE):
                schema[vol.Required(key, default=values.get(key, 0))] = vol.Coerce(
                    float
                )
        target = resolve_forecast_target(entry.data, None, None)
        actions = (
            ["search", "base"]
            if target.status == "invalid"
            else ["keep", "search", "base"]
        )
        action = self._settings_input.get("forecast_action")
        if action not in actions:
            action = actions[0]
        schema[
            vol.Required(CONF_POLLEN_STATION, default=values[CONF_POLLEN_STATION])
        ] = vol.In(POLLEN_STATIONS)
        schema[vol.Required("forecast_action", default=action)] = SelectSelector(
            SelectSelectorConfig(
                options=actions,
                translation_key="forecast_location_action",
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
        schema[_forecast_query_field("forecast_action", values.get("query"))] = (
            TextSelector()
        )
        schema[
            vol.Required(CONF_POSTAL_CODE, default=values.get(CONF_POSTAL_CODE, ""))
        ] = str
        if station_based and _regular_station(entry):
            mode = self._settings_input.get(_RESERVE_MODE, _reserve_mode(entry))
            schema[vol.Required(_RESERVE_MODE, default=mode)] = SelectSelector(
                SelectSelectorConfig(
                    options=list(_RESERVE_MODES),
                    translation_key=_RESERVE_MODE,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        schema.update(self._panel_settings_fields())
        labels = await self._forecast_labels()
        current = (
            self._point_label(target.location, labels)
            if target.location
            else labels[target.status]
        )
        return self.async_show_form(
            step_id=self._settings_step_id,
            data_schema=vol.Schema(schema),
            description_placeholders={
                "current_location": current,
                **self._station_map_placeholders(),
            },
            errors=errors,
        )

    def _settings_confirmation_details(self) -> dict[str, str]:
        station = self._pending_data.get(CONF_STATION_NAME, "Open-Meteo")
        if self._pending_data.get(CONF_DATA_SOURCE) == DATA_SOURCE_OPENMETEO:
            station = (
                f"Open-Meteo ({self._pending_data[CONF_LATITUDE]:.2f}, "
                f"{self._pending_data[CONF_LONGITUDE]:.2f})"
            )
        return {
            "station": station,
            "pollen_station": POLLEN_STATIONS[
                self._pending_options[CONF_POLLEN_STATION]
            ],
        }

    def _finish_settings_selection(self, *, change: bool) -> ConfigFlowResult:
        entry = self._settings_entry
        if (
            dict(entry.data) != self._original_data
            or dict(entry.options) != self._original_options
        ):
            return self.async_abort(reason="configuration_changed")
        data = dict(self._pending_data)
        if change:
            data.pop(CONF_FORECAST_LOCATION, None)
            if self._selected_location is not None:
                data[CONF_FORECAST_LOCATION] = encode_forecast_location(
                    self._selected_location
                )
        if self._duplicate_observation(data):
            return self.async_abort(reason="already_configured")
        source = data.get(CONF_DATA_SOURCE, DATA_SOURCE_METEOSWISS)
        if source == DATA_SOURCE_METEOSWISS:
            identity = f"{source}:{str(data.get(CONF_STATION_ID, '')).strip().lower()}:{data.get(CONF_POSTAL_CODE, '')}"
            old_title = f"MeteoSwiss {entry.data.get(CONF_STATION_NAME)} ({str(entry.data.get(CONF_STATION_ID, '')).upper()})"
            new_title = f"MeteoSwiss {data.get(CONF_STATION_NAME)} ({str(data.get(CONF_STATION_ID, '')).upper()})"
        else:
            lat, lon = data.get(CONF_LATITUDE, 0), data.get(CONF_LONGITUDE, 0)
            identity = f"{source}:{lat}:{lon}:{data.get(CONF_POSTAL_CODE, '')}"
            old_title = f"Open-Meteo ({entry.data.get(CONF_LATITUDE, 0):.2f}, {entry.data.get(CONF_LONGITUDE, 0):.2f})"
            new_title = f"Open-Meteo ({lat:.2f}, {lon:.2f})"
        # A unique ID for the *config entry* tracks its observation identity.
        # The entry_id and existing entity IDs remain unchanged. External
        # precipitation archives retain their separate station-specific IDs.
        updates: _EntryUpdates = {"data": data, "options": dict(self._pending_options)}
        if entry.title == old_title:
            updates["title"] = new_title
        identity_fields = (
            CONF_STATION_ID,
            CONF_POSTAL_CODE,
            CONF_LATITUDE,
            CONF_LONGITUDE,
        )
        assert self._original_data is not None
        if entry.unique_id is not None and any(
            data.get(key) != self._original_data.get(key) for key in identity_fields
        ):
            updates["unique_id"] = identity
        return self._apply_settings(entry, updates)


class MeteoSwissConfigFlow(_SettingsFlowMixin, ConfigFlow, domain=DOMAIN):
    """Handle public APIs; no account or authentication is needed."""

    VERSION = 1
    MINOR_VERSION = 2
    _settings_step_id = "reconfigure"
    _settings_confirm_step_id = "settings_confirm"

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: MeteoSwissConfigEntry,
    ) -> MeteoSwissOptionsFlow:
        """Return the HA-managed options flow."""
        return MeteoSwissOptionsFlow()

    def __init__(self) -> None:
        self._init_settings_flow()
        self._pollen_station = DEFAULT_POLLEN_STATION

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose weather source and the independent measured-pollen station."""
        errors = {}
        if user_input is not None:
            pollen_station = user_input.get(CONF_POLLEN_STATION)
            if (
                not isinstance(pollen_station, str)
                or pollen_station not in POLLEN_STATIONS
            ):
                errors[CONF_POLLEN_STATION] = "invalid_pollen_station"
            else:
                self._pollen_station = pollen_station
                if user_input[CONF_DATA_SOURCE] == DATA_SOURCE_OPENMETEO:
                    return await self.async_step_openmeteo()
                return await self.async_step_meteoswiss()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DATA_SOURCE, default=DATA_SOURCE_OPENMETEO
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[DATA_SOURCE_OPENMETEO, DATA_SOURCE_METEOSWISS],
                            translation_key="data_source",
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Required(CONF_POLLEN_STATION): vol.In(POLLEN_STATIONS),
                }
            ),
            errors=errors,
        )

    async def async_step_meteoswiss(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate the selected station before creating a config entry."""
        errors = {}
        if user_input is not None:
            station_id = user_input[CONF_STATION_ID].strip().lower()
            postcode = user_input[CONF_POSTAL_CODE].strip()
            if not WARNING_POSTCODE.fullmatch(postcode):
                errors[CONF_POSTAL_CODE] = "invalid_postal_code"
            else:
                if _has_matching_meteoswiss_entry(
                    self._async_current_entries(), station_id, postcode
                ):
                    return self.async_abort(reason="already_configured")
                await self.async_set_unique_id(
                    f"{DATA_SOURCE_METEOSWISS}:{station_id}:{postcode}"
                )
                self._abort_if_unique_id_configured()
        if not self._stations:
            self._stations = await self._load_stations()
        if not self._stations:
            errors["base"] = "cannot_connect"
        elif user_input is not None and not errors:
            station = next(
                (item for item in self._stations if item["id"] == station_id), None
            )
            if station is None:
                errors["base"] = "station_not_found"
            elif not await self._validate_source(station_id=station_id):
                errors["base"] = "cannot_connect"
            else:
                self._pending_title = (
                    f"MeteoSwiss {station['name']} ({station_id.upper()})"
                )
                self._pending_data = {
                    CONF_DATA_SOURCE: DATA_SOURCE_METEOSWISS,
                    CONF_POSTAL_CODE: postcode,
                    CONF_STATION_ID: station_id,
                    CONF_STATION_NAME: station["name"],
                    CONF_LATITUDE: station["lat"],
                    CONF_LONGITUDE: station["lon"],
                }
                return await self.async_step_forecast_location()
        return self.async_show_form(
            step_id="meteoswiss",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_POSTAL_CODE): str,
                    # Keep the field usable when loading the catalogue failed: the
                    # user can submit again to retry, rather than an empty dropdown.
                    vol.Required(CONF_STATION_ID): vol.In(
                        {s["id"]: s["label"] for s in self._stations}
                    )
                    if self._stations
                    else str,
                }
            ),
            description_placeholders=self._station_map_placeholders(),
            errors=errors,
        )

    async def async_step_openmeteo(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Validate coordinates and availability, and reject duplicate entries."""
        errors = {}
        if user_input is not None:
            latitude, longitude = user_input[CONF_LATITUDE], user_input[CONF_LONGITUDE]
            postcode = user_input[CONF_POSTAL_CODE].strip()
            if not WARNING_POSTCODE.fullmatch(postcode):
                errors[CONF_POSTAL_CODE] = "invalid_postal_code"
            elif not (
                math.isfinite(latitude)
                and math.isfinite(longitude)
                and -90 <= latitude <= 90
                and -180 <= longitude <= 180
            ):
                errors["base"] = "invalid_location"
            else:
                if _has_matching_openmeteo_entry(
                    self._async_current_entries(), latitude, longitude, postcode
                ):
                    return self.async_abort(reason="already_configured")
                await self.async_set_unique_id(
                    f"{DATA_SOURCE_OPENMETEO}:{latitude}:{longitude}:{postcode}"
                )
                self._abort_if_unique_id_configured()
                if await self._validate_source(latitude=latitude, longitude=longitude):
                    self._pending_title = (
                        f"Open-Meteo ({latitude:.2f}, {longitude:.2f})"
                    )
                    self._pending_data = {
                        CONF_DATA_SOURCE: DATA_SOURCE_OPENMETEO,
                        CONF_POSTAL_CODE: postcode,
                        CONF_LATITUDE: latitude,
                        CONF_LONGITUDE: longitude,
                        CONF_STATION_NAME: "Open-Meteo",
                    }
                    return await self.async_step_forecast_location()
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="openmeteo",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_POSTAL_CODE): str,
                    vol.Required(CONF_LATITUDE, default=47.05): vol.Coerce(float),
                    vol.Required(CONF_LONGITUDE, default=8.31): vol.Coerce(float),
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer the same complete location transaction as Configure."""
        return await self._async_step_settings(self._get_reconfigure_entry(), user_input)

    async def async_step_settings_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm all staged settings without changing the setup confirmation."""
        return await self.async_step_forecast_confirm(user_input)

    def _forecast_confirmation_details(self) -> dict[str, str]:
        if self.source == SOURCE_RECONFIGURE:
            return self._settings_confirmation_details()
        return super()._forecast_confirmation_details()

    def _finish_forecast_selection(self, *, change: bool) -> ConfigFlowResult:
        if self.source == SOURCE_RECONFIGURE:
            return self._finish_settings_selection(change=change)
        data = dict(self._pending_data)
        if change:
            # Setup reaches confirmation only after an explicit point selection.
            # Existing-entry resets are handled by the settings transaction.
            assert self._selected_location is not None
            data[CONF_FORECAST_LOCATION] = encode_forecast_location(
                self._selected_location
            )
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=self._pending_title,
            data=data,
            options={CONF_POLLEN_STATION: self._pollen_station},
        )

    def _apply_settings(
        self, entry: ConfigEntry, updates: _EntryUpdates
    ) -> ConfigFlowResult:
        # The registered entry update listener owns the single reload.
        result = self.async_update_and_abort(entry, **updates)
        async_sync_forecast_location_issue(self.hass, entry)
        return result


class MeteoSwissOptionsFlow(_SettingsFlowMixin, OptionsFlow):
    """Keep Configure as an adapter to the shared settings transaction."""

    config_entry: MeteoSwissConfigEntry
    _settings_step_id = "init"
    _settings_confirm_step_id = "forecast_confirm"

    def __init__(self) -> None:
        self._init_settings_flow()

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_step_settings(self.config_entry, user_input)

    def _forecast_confirmation_details(self) -> dict[str, str]:
        return self._settings_confirmation_details()

    def _finish_forecast_selection(self, *, change: bool) -> ConfigFlowResult:
        return self._finish_settings_selection(change=change)

    def _apply_settings(
        self, entry: ConfigEntry, updates: _EntryUpdates
    ) -> ConfigFlowResult:
        self.hass.config_entries.async_update_entry(entry, **updates)
        async_sync_forecast_location_issue(self.hass, entry)
        return self.async_create_entry(title="", data=dict(self._pending_options))
