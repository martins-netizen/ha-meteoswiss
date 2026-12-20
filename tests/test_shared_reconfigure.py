"""Native Configure/Reconfigure routes share one complete settings transaction."""

from contextlib import ExitStack
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.data_entry_flow import InvalidData
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from ha_helpers import MockConfigEntry

from custom_components.meteoswiss.config_flow import (
    MeteoSwissConfigFlow,
    MeteoSwissOptionsFlow,
)
from custom_components.meteoswiss.const import CONF_FORECAST_LOCATION, DOMAIN
from custom_components.meteoswiss.forecast_location_config import (
    decode_forecast_location,
    encode_forecast_location,
)
from custom_components.meteoswiss.forecast_locations import (
    ForecastLocation,
    parse_forecast_catalogue,
)
from custom_components.meteoswiss.panel_shading import CONF_PANEL_SHADING_PROFILE

STATIONS = [
    {"id": "klo", "name": "Kloten", "label": "Kloten (KLO)", "lat": 47.48, "lon": 8.53},
    {"id": "sma", "name": "Fluntern", "label": "Fluntern (SMA)", "lat": 47.38, "lon": 8.57},
]


class SettingsRoute:
    """Drive the real HA manager, retaining each route's completion contract."""

    def __init__(self, hass, kind):
        self.hass = hass
        self.kind = kind

    @property
    def manager(self):
        if self.kind == "configure":
            return self.hass.config_entries.options
        return self.hass.config_entries.flow

    async def start(self, entry):
        if self.kind == "configure":
            return await self.manager.async_init(entry.entry_id)
        return await self.manager.async_init(
            DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
        )

    async def submit(self, form, values):
        return await self.manager.async_configure(
            form["flow_id"], form["data_schema"](values)
        )

    def assert_success(self, result):
        if self.kind == "configure":
            assert result["type"] == "create_entry"
        else:
            assert result["type"] == "abort"
            assert result["reason"] == "reconfigure_successful"


@pytest.fixture(params=("configure", "reconfigure"))
def route(hass, request):
    return SettingsRoute(hass, request.param)


@pytest.fixture
def catalogue():
    return parse_forecast_catalogue(
        (Path(__file__).parent / "fixtures/forecast_points_2026-10-23.csv")
        .read_text()
        .encode("latin-1"),
        datetime(2026, 10, 23, tzinfo=UTC),
    )


@pytest.fixture(autouse=True)
def source_boundaries(catalogue, enable_custom_integrations):
    """Only the external source work is mocked, not HA forms or entry writes."""
    source = AsyncMock(return_value=True)
    forecast = AsyncMock(return_value=True)
    with ExitStack() as stack:
        stack.enter_context(patch("custom_components.meteoswiss.async_setup_entry", return_value=True))
        for cls in (MeteoSwissConfigFlow, MeteoSwissOptionsFlow):
            stack.enter_context(patch.object(cls, "_load_stations", return_value=STATIONS))
            stack.enter_context(patch.object(cls, "_validate_source", source))
            stack.enter_context(patch.object(cls, "_validate_forecast", forecast))
        stack.enter_context(
            patch(
                "custom_components.meteoswiss.config_flow."
                "MeteoSwissForecastCatalogueClient.async_get_catalogue",
                return_value=catalogue,
            )
        )
        yield source, forecast


@pytest.fixture(params=("meteoswiss", "openmeteo"))
def entry(hass, catalogue, request):
    source = request.param
    selected = next(point for point in catalogue.points if point.point_id == "711")
    saved = {
        "data_source": source,
        "latitude": 47.48,
        "longitude": 8.53,
        "postal_code": "8302",
        "foreign": {"retained": True},
        CONF_FORECAST_LOCATION: encode_forecast_location(
            ForecastLocation(selected, catalogue.sha256, catalogue.retrieved_at)
        ),
    }
    if source == "meteoswiss":
        saved.update(station_id="klo", station_name="Kloten")
        identity = "meteoswiss:klo:8302"
    else:
        saved["station_name"] = "Open-Meteo"
        identity = "openmeteo:47.48:8.53:8302"
    item = MockConfigEntry(
        domain=DOMAIN, data=saved,
        options={"pollen_station": "PZH", "update_interval": 900, "foreign_option": True},
        unique_id=identity, title="My weather", version=1, minor_version=2,
    )
    item.add_to_hass(hass)
    return item


def snapshot(entry):
    return deepcopy((dict(entry.data), dict(entry.options), entry.unique_id, entry.title))


def changed_observation(entry):
    if entry.data["data_source"] == "meteoswiss":
        return {"station_id": "sma"}
    return {"latitude": 47.0, "longitude": 9.0}


async def choose_forecast(route, form):
    assert form["step_id"] == "forecast_select"
    return await route.submit(form, {"point": "2:830200"})


async def test_all_locations_apply_together_without_replacing_entities(hass, route, entry):
    before = snapshot(entry)
    entity = er.async_get(hass).async_get_or_create(
        "sensor", DOMAIN, "retained-measurement", config_entry=entry,
        suggested_object_id="retained_measurement",
    )
    form = await route.start(entry)
    fields = form["data_schema"]({})
    assert {"pollen_station", "postal_code", "forecast_action"} <= fields.keys()
    assert ("station_id" in fields) == (entry.data["data_source"] == "meteoswiss")
    form = await route.submit(
        form, {**changed_observation(entry), "pollen_station": "PBE",
               "postal_code": "8000", "forecast_action": "search", "query": "8302"},
    )
    assert snapshot(entry) == before
    form = await choose_forecast(route, form)
    assert form["description_placeholders"]["pollen_station"] == "Bern (PBE)"
    assert form["description_placeholders"]["postal_code"] == "8000"
    assert snapshot(entry) == before
    route.assert_success(await route.submit(form, {}))
    assert entry.data["postal_code"] == "8000"
    assert entry.options == {**before[1], "pollen_station": "PBE"}
    selected = decode_forecast_location(entry.data[CONF_FORECAST_LOCATION])
    assert selected.point.point_id == "830200"
    assert entry.data["foreign"] == {"retained": True}
    assert entry.title == "My weather"
    assert er.async_get(hass).async_get(entity.entity_id).unique_id == "retained-measurement"
    for key, value in changed_observation(entry).items():
        assert entry.data[key] == value


@pytest.mark.parametrize("stage", ("settings", "search", "select", "confirm"))
async def test_cancellation_at_every_stage_discards_all_pending_changes(route, entry, stage):
    before = snapshot(entry)
    form = await route.start(entry)
    if stage != "settings":
        query = "" if stage == "search" else "8302"
        form = await route.submit(
            form, {**changed_observation(entry), "pollen_station": "PBE",
                   "postal_code": "8000", "forecast_action": "search", "query": query},
        )
        if stage == "search":
            assert form["errors"] == {"base": "invalid_forecast_query"}
        if stage == "confirm":
            form = await choose_forecast(route, form)
    route.manager.async_abort(form["flow_id"])
    assert snapshot(entry) == before


async def test_source_and_forecast_failures_retry_without_partial_writes(
    route, entry, source_boundaries
):
    source, forecast = source_boundaries
    before = snapshot(entry)
    source.return_value = False
    form = await route.start(entry)
    form = await route.submit(
        form, {**changed_observation(entry), "pollen_station": "PBE",
               "postal_code": "8000", "forecast_action": "search", "query": "8302"},
    )
    assert form["errors"] == {"base": "cannot_connect"}
    assert snapshot(entry) == before
    source.return_value = True
    form = await route.submit(form, {"query": "8302"})
    form = await choose_forecast(route, form)
    forecast.return_value = False
    form = await route.submit(form, {})
    assert form["errors"] == {"base": "cannot_connect"}
    assert snapshot(entry) == before
    forecast.return_value = True
    route.assert_success(await route.submit(form, {}))
    assert entry.options["pollen_station"] == "PBE"


@pytest.mark.parametrize("action", ("search", "base"))
async def test_source_retry_retains_the_selected_forecast_action(
    route, entry, source_boundaries, action
):
    source, _forecast = source_boundaries
    before = snapshot(entry)
    source.return_value = False
    form = await route.start(entry)
    # The native manager must discard even an invalid query while it is hidden.
    query = {"query": "8302"} if action == "search" else {"query": []}
    form = await route.manager.async_configure(
        form["flow_id"],
        {**changed_observation(entry), "forecast_action": action, **query},
    )
    assert form["errors"] == {"base": "cannot_connect"}
    assert form["data_schema"]({})["forecast_action"] == action
    if action == "search":
        marker = next(key for key in form["data_schema"].schema if key.schema == "query")
        assert marker.description["suggested_value"] == "8302"
    source.return_value = True
    form = await route.manager.async_configure(form["flow_id"], query)
    expected = (
        "forecast_select" if action == "search"
        else "forecast_confirm" if route.kind == "configure" else "settings_confirm"
    )
    assert form["step_id"] == expected
    assert snapshot(entry) == before
    route.manager.async_abort(form["flow_id"])


async def test_validation_and_no_match_keep_inline_search_on_settings_form(
    route, entry, catalogue
):
    before = snapshot(entry)
    form = await route.start(entry)
    settings_step = form["step_id"]
    with patch(
        "custom_components.meteoswiss.config_flow."
        "MeteoSwissForecastCatalogueClient.async_get_catalogue",
        return_value=catalogue,
    ) as load:
        form = await route.submit(
            form,
            {
                "postal_code": "123",
                "pollen_station": "PBE",
                "forecast_action": "search",
                "query": "nonexistent village",
            },
        )
        assert form["step_id"] == settings_step
        assert form["errors"] == {"postal_code": "invalid_postal_code"}
        load.assert_not_awaited()

        form = await route.submit(
            form, {"postal_code": "8000", "query": "nonexistent village"}
        )
        assert form["step_id"] == settings_step
        assert form["errors"] == {"base": "forecast_no_matches"}
        marker = next(key for key in form["data_schema"].schema if key.schema == "query")
        assert marker.description["suggested_value"] == "nonexistent village"
        assert snapshot(entry) == before

        form = await route.submit(form, {"query": "8302"})
        form = await choose_forecast(route, form)
        assert form["description_placeholders"]["postal_code"] == "8000"
        assert form["description_placeholders"]["pollen_station"] == "Bern (PBE)"
        assert snapshot(entry) == before
        route.manager.async_abort(form["flow_id"])


@pytest.mark.parametrize("kind", ("data", "options"))
async def test_concurrent_external_settings_win_without_partial_commit(hass, route, entry, kind):
    form = await route.start(entry)
    form = await route.submit(form, {"pollen_station": "PBE", "forecast_action": "base"})
    changed = {**getattr(entry, kind), "external_change": True}
    hass.config_entries.async_update_entry(entry, **{kind: changed})
    before = snapshot(entry)
    result = await route.submit(form, {})
    assert result["type"] == "abort" and result["reason"] == "configuration_changed"
    assert snapshot(entry) == before


async def test_first_completed_route_prevents_the_other_route_overwriting_it(hass, route, entry):
    other = SettingsRoute(hass, "configure" if route.kind == "reconfigure" else "reconfigure")
    first, second = await route.start(entry), await other.start(entry)
    first = await route.submit(first, {"pollen_station": "PBE", "forecast_action": "base"})
    second = await other.submit(second, {"pollen_station": "PLU", "forecast_action": "base"})
    route.assert_success(await route.submit(first, {}))
    before = snapshot(entry)
    result = await other.submit(second, {})
    assert result["reason"] == "configuration_changed"
    assert snapshot(entry) == before and entry.options["pollen_station"] == "PBE"


async def test_duplicate_appearing_before_commit_is_rejected(hass, route, entry):
    original = snapshot(entry)
    form = await route.start(entry)
    form = await route.submit(form, {"postal_code": "8000", "forecast_action": "base"})
    duplicate = MockConfigEntry(domain=DOMAIN, data={**entry.data, "postal_code": "8000"})
    duplicate.add_to_hass(hass)
    result = await route.submit(form, {})
    assert result["reason"] == "already_configured"
    assert snapshot(entry) == original


async def test_keeping_every_setting_retains_identity_and_forecast(route, entry):
    before = snapshot(entry)
    form = await route.start(entry)
    route.assert_success(await route.submit(form, {}))
    assert snapshot(entry) == before


async def test_enabling_panel_forecast_stores_generic_defaults_and_keeps_other_settings(
    route, entry
):
    before = snapshot(entry)
    form = await route.start(entry)
    fields = form["data_schema"]({})
    assert fields["panel_forecast_enabled"] is False
    result = await route.manager.async_configure(
        form["flow_id"], {"panel_forecast_enabled": True}
    )
    route.assert_success(result)
    assert snapshot(entry) == (
        before[0],
        {
            **before[1],
            "panel_forecast_enabled": True,
            "panel_a_tilt": 10,
            "panel_a_azimuth": 90,
            "panel_b_tilt": 10,
            "panel_b_azimuth": 270,
        },
        before[2],
        before[3],
    )


async def test_panel_geometry_stays_pending_until_location_confirmation(route, entry):
    before = snapshot(entry)
    fields = {
        "panel_forecast_enabled": True,
        "panel_a_tilt": 8.5,
        "panel_a_azimuth": 72,
        "panel_b_tilt": 21.5,
        "panel_b_azimuth": 282,
    }
    form = await route.start(entry)
    confirm = await route.submit(form, {**fields, "forecast_action": "base"})
    assert confirm["type"] == "form" and snapshot(entry) == before
    route.manager.async_abort(confirm["flow_id"])
    assert snapshot(entry) == before

    form = await route.start(entry)
    pending = await route.submit(form, {**fields, "forecast_action": "base"})
    route.assert_success(await route.submit(pending, {}))
    assert entry.options == {**before[1], **fields}
    assert CONF_FORECAST_LOCATION not in entry.data


async def test_disabling_panel_forecasts_ignores_hidden_fields_and_retains_geometry(
    route, entry
):
    before = snapshot(entry)
    geometry = {
        "panel_a_tilt": 12.5,
        "panel_a_azimuth": 108,
        "panel_b_tilt": 18.5,
        "panel_b_azimuth": 288,
    }
    form = await route.start(entry)
    route.assert_success(
        await route.submit(form, {"panel_forecast_enabled": True, **geometry})
    )
    form = await route.start(entry)
    disabled = await route.manager.async_configure(
        form["flow_id"], {"panel_forecast_enabled": False, "panel_a_azimuth": []}
    )
    route.assert_success(disabled)
    assert entry.options == {**before[1], **geometry}

    form = await route.start(entry)
    assert form["data_schema"]({})["panel_forecast_enabled"] is False
    restored = await route.manager.async_configure(
        form["flow_id"], {"panel_forecast_enabled": True}
    )
    route.assert_success(restored)
    assert entry.options == {**before[1], **geometry, "panel_forecast_enabled": True}
    assert entry.data == before[0]


@pytest.mark.parametrize(
    "geometry", ({"panel_a_tilt": 91}, {"panel_b_azimuth": -1})
)
async def test_panel_geometry_bounds_keep_existing_settings(route, entry, geometry):
    before = snapshot(entry)
    form = await route.start(entry)
    with pytest.raises(InvalidData):
        await route.manager.async_configure(
            form["flow_id"], {"panel_forecast_enabled": True, **geometry}
        )
    assert snapshot(entry) == before
    route.manager.async_abort(form["flow_id"])


async def test_nonfinite_panel_geometry_can_retry_without_partial_writes(route, entry):
    before = snapshot(entry)
    form = await route.start(entry)
    updated = await route.manager.async_configure(
        form["flow_id"], {"panel_forecast_enabled": True, "panel_a_tilt": float("nan")}
    )
    assert updated["errors"] == {"base": "invalid_panel_geometry"}
    assert snapshot(entry) == before
    route.assert_success(
        await route.submit(updated, {"panel_forecast_enabled": True, "panel_a_tilt": 13})
    )
    assert entry.options["panel_a_tilt"] == 13


async def test_pv_energy_settings_save_and_clear_in_both_routes(route, entry):
    before = snapshot(entry)
    form = await route.start(entry)
    marker = next(
        key for key in form["data_schema"].schema if key.schema == "panel_loss_percent"
    )
    assert marker.description["suggested_value"] == 14

    energy_settings = {
        "panel_a_peak_power": 8.125,
        "panel_b_peak_power": 9.5,
        "panel_loss_percent": 0,
        "panel_inverter_power": 14,
    }
    confirm = await route.submit(
        form,
        {
            "panel_forecast_enabled": True,
            "forecast_action": "base",
            **energy_settings,
        },
    )
    assert confirm["type"] == "form" and snapshot(entry) == before
    route.assert_success(await route.submit(confirm, {}))
    assert {key: entry.options[key] for key in energy_settings} == energy_settings

    form = await route.start(entry)
    suggestions = {
        key.schema: key.description["suggested_value"]
        for key in form["data_schema"].schema
        if key.schema in energy_settings
    }
    assert suggestions == energy_settings
    route.assert_success(
        await route.submit(form, {"panel_a_peak_power": 0, "panel_b_peak_power": 9.5})
    )
    assert entry.options["panel_b_peak_power"] == 9.5
    for cleared in ("panel_a_peak_power", "panel_loss_percent", "panel_inverter_power"):
        assert cleared not in entry.options


async def test_nonfinite_pv_energy_can_retry_without_partial_writes(route, entry):
    before = snapshot(entry)
    form = await route.start(entry)
    updated = await route.manager.async_configure(
        form["flow_id"],
        {"panel_forecast_enabled": True, "panel_a_peak_power": float("nan")},
    )
    assert updated["errors"] == {"base": "invalid_panel_energy"}
    assert snapshot(entry) == before
    route.assert_success(await route.submit(updated, {"panel_a_peak_power": 8}))
    assert entry.options["panel_a_peak_power"] == 8


@pytest.mark.parametrize("language", ("en", "de", "fr", "it"))
async def test_full_fields_confirmation_and_concurrency_message_are_translated(
    hass, route, entry, language
):
    hass.config.language = language
    category = "options" if route.kind == "configure" else "config"
    form = await route.start(entry)
    texts = await async_get_translations(hass, language, category, {DOMAIN})
    prefix = f"component.{DOMAIN}.{category}"
    for field in form["data_schema"]({}):
        assert texts[f"{prefix}.step.{form['step_id']}.data.{field}"]
        assert texts[f"{prefix}.step.{form['step_id']}.data_description.{field}"]
    form = await route.submit(form, {"forecast_action": "base"})
    assert texts[f"{prefix}.step.{form['step_id']}.description"]
    fields = {"station", "pollen_station", "location", "postal_code"}
    assert fields <= form["description_placeholders"].keys()
    assert texts[f"{prefix}.abort.configuration_changed"]


PROFILE_LOADER = "custom_components.meteoswiss.config_flow.load_shading_profile"


async def test_validate_profile_before_saving_and_allow_retry(hass, route, entry):
    before = snapshot(entry)
    form = await route.start(entry)
    settings = {"panel_forecast_enabled": True, "panel_loss_percent": 7}
    with patch(PROFILE_LOADER, side_effect=ValueError):
        retry = await route.submit(
            form, {**settings, CONF_PANEL_SHADING_PROFILE: "invalid.json"}
        )
    assert retry["errors"] == {"base": "invalid_panel_shading_profile"}
    assert snapshot(entry) == before
    with patch(PROFILE_LOADER) as load:
        route.assert_success(
            await route.submit(
                retry, {**settings, CONF_PANEL_SHADING_PROFILE: "roof.json"}
            )
        )
    load.assert_called_once_with(hass.config.path("meteoswiss"), "roof.json")
    assert entry.options[CONF_PANEL_SHADING_PROFILE] == "roof.json"
    assert entry.options["panel_loss_percent"] == 7


async def test_hidden_profile_is_retained_and_blank_removes_it(route, entry):
    form = await route.start(entry)
    settings = {"panel_forecast_enabled": True, CONF_PANEL_SHADING_PROFILE: "roof.json"}
    with patch(PROFILE_LOADER):
        route.assert_success(await route.submit(form, settings))
    assert "panel_loss_percent" not in entry.options
    with patch(PROFILE_LOADER) as load:
        form = await route.start(entry)
        route.assert_success(await route.submit(form, {"panel_forecast_enabled": False}))
        assert entry.options[CONF_PANEL_SHADING_PROFILE] == "roof.json"
        form = await route.start(entry)
        marker = next(
            key for key in form["data_schema"].schema
            if key.schema == CONF_PANEL_SHADING_PROFILE
        )
        assert marker.description["suggested_value"] == "roof.json"
        route.assert_success(
            await route.submit(form, {**settings, CONF_PANEL_SHADING_PROFILE: ""})
        )
        load.assert_not_called()
    assert CONF_PANEL_SHADING_PROFILE not in entry.options


THERMAL_SETTINGS = {
    "panel_temperature_enabled": True,
    "panel_temperature_coefficient": -0.31,
    "panel_temperature_height": 4.5,
    "panel_temperature_ventilated": False,
    "panel_temperature_loss_percent": 7.25,
}


async def test_temperature_settings_are_optional_and_reversible(route, entry):
    form = await route.start(entry)
    assert form["data_schema"]({})["panel_temperature_enabled"] is False
    static = {"panel_forecast_enabled": True, "panel_loss_percent": 12}
    route.assert_success(await route.submit(form, static))
    original = snapshot(entry)

    form = await route.start(entry)
    # Hidden static losses must not be validated, discarded or added to the residual.
    result = await route.manager.async_configure(
        form["flow_id"], {**THERMAL_SETTINGS, "panel_loss_percent": []}
    )
    route.assert_success(result)
    assert entry.options == {**original[1], **THERMAL_SETTINGS}

    form = await route.start(entry)
    defaults = form["data_schema"]({})
    assert defaults["panel_temperature_enabled"] is True
    assert defaults["panel_temperature_ventilated"] is False
    suggestions = {
        key.schema: key.description["suggested_value"]
        for key in form["data_schema"].schema
        if key.schema in {
            "panel_temperature_coefficient",
            "panel_temperature_height",
            "panel_temperature_loss_percent",
            "panel_loss_percent",
        }
    }
    assert suggestions == {key: entry.options[key] for key in suggestions}
    assert len(suggestions) == 4
    result = await route.manager.async_configure(
        form["flow_id"],
        {"panel_forecast_enabled": False, "panel_temperature_coefficient": []},
    )
    route.assert_success(result)
    assert all(entry.options[key] == value for key, value in THERMAL_SETTINGS.items())

    form = await route.start(entry)
    result = await route.manager.async_configure(
        form["flow_id"],
        {
            **static,
            "panel_temperature_enabled": False,
            "panel_temperature_coefficient": [],
            "panel_temperature_loss_percent": [],
        },
    )
    route.assert_success(result)
    assert snapshot(entry) == original


async def test_temperature_requires_explicit_residual_and_valid_inputs(route, entry):
    original = snapshot(entry)
    form = await route.start(entry)
    settings = {"panel_forecast_enabled": True, **THERMAL_SETTINGS}
    del settings["panel_temperature_loss_percent"]
    for attempt in (
        settings,
        {**settings, "panel_temperature_loss_percent": 0, "panel_temperature_height": 0},
    ):
        form = await route.submit(form, attempt)
        assert form["errors"] == {"base": "invalid_panel_temperature"}
        assert snapshot(entry) == original

    settings["panel_temperature_loss_percent"] = 0
    confirm = await route.submit(form, {**settings, "forecast_action": "base"})
    assert confirm["type"] == "form" and snapshot(entry) == original
    route.assert_success(await route.submit(confirm, {}))
    assert entry.options["panel_temperature_loss_percent"] == 0
    assert "panel_loss_percent" not in entry.options
