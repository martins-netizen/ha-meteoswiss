"""Exercise photovoltaic entities through native Home Assistant setup."""

from contextlib import ExitStack
from datetime import UTC, datetime, time, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.meteoswiss.const import CONF_FORECAST_LOCATION, DOMAIN
from custom_components.meteoswiss.panel_sensor import PanelForecastSensor
from custom_components.meteoswiss.weather_data import FORECAST_TIME_ZONE
from ha_helpers import MockConfigEntry, async_fire_time_changed
from test_forecast_summary import NOW, forecast_rows

PANEL_OPTIONS = {
    "panel_forecast_enabled": True,
    "panel_a_tilt": 10,
    "panel_a_azimuth": 90,
    "panel_b_tilt": 12,
    "panel_b_azimuth": 270,
}
ENTITY_KEYS = (
    "forecast_panel_a_irradiance_next_hour",
    "forecast_panel_a_irradiation_today",
    "forecast_panel_b_irradiance_next_hour",
    "forecast_panel_b_irradiation_today",
)


def sensor_id(hass, entry, suffix):
    """Look up the generated entity ID independently of HA's display language."""
    return er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{DOMAIN}_{entry.entry_id}_{suffix}"
    )


@pytest.fixture
async def setup_panels(hass, enable_custom_integrations, freezer):
    """Use real entry lifecycle and mocked provider boundaries."""
    freezer.move_to(NOW)
    hass.config.latitude, hass.config.longitude = 46.95, 7.44
    midnight = datetime.combine(
        NOW.astimezone(FORECAST_TIME_ZONE).date(), time.min, FORECAST_TIME_ZONE
    ).astimezone(UTC)
    hours = [midnight + timedelta(hours=i) for i in range(1, 127)]
    values = {-90: 120.0, 90: 240.0}
    missing_azimuths = set()
    entries = []

    async def panel_payload(_session, url, *, host, params=None):
        assert host == "api.open-meteo.com"
        query = {key: value[0] for key, value in parse_qs(urlsplit(url).query).items()}
        query.update(params or {})
        assert query["hourly"] == "global_tilted_irradiance"
        azimuth = float(query["azimuth"])
        if azimuth in missing_azimuths:
            raise TimeoutError
        return {
            "hourly": {
                "time": [int(end.timestamp()) for end in hours],
                "global_tilted_irradiance": [
                    2 * values[azimuth]
                    if end == NOW.replace(hour=12, minute=0)
                    else values[azimuth]
                    for end in hours
                ],
            }
        }

    async def setup(*, enabled=True, invalid_location=False):
        data = {
            "station_id": "BER",
            "station_name": "Bern",
            "postal_code": "3000",
            "data_source": "meteoswiss",
        }
        if invalid_location:
            data[CONF_FORECAST_LOCATION] = {"bad": "location"}
        entry = MockConfigEntry(
            domain=DOMAIN,
            data=data,
            options=PANEL_OPTIONS.copy() if enabled else {},
            version=1,
            minor_version=2,
        )
        entry.add_to_hass(hass)
        entries.append(entry)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        return entry

    with ExitStack() as stack:
        sources = {
            "MeteoSwissDataUpdateCoordinator": {
                "temperature": 12,
                "last_update": NOW.isoformat(),
            },
            "MeteoSwissForecastCoordinator": forecast_rows(),
            "MeteoSwissStationConditionCoordinator": {},
            "MeteoSwissAlertsCoordinator": [],
            "OpenMeteoPollenCoordinator": {},
            "MeteoSwissPollenCoordinator": {},
        }
        for coordinator, result in sources.items():
            stack.enter_context(
                patch(
                    f"custom_components.meteoswiss.coordinator.{coordinator}._async_update_data",
                    return_value=result,
                )
            )
        provider = stack.enter_context(
            patch(
                "custom_components.meteoswiss.coordinator.async_get_json",
                side_effect=panel_payload,
            )
        )
        yield setup, provider, missing_azimuths
        for entry in entries:
            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)


async def test_irradiance_without_a_plane_stays_unavailable(setup_panels):
    """Irradiance belongs to a plane, even when both planes have valid data."""
    setup, _, _ = setup_panels
    entry = await setup()
    coordinator = entry.runtime_data.panel_forecast_coordinator
    assert coordinator.last_update_success
    assert coordinator.data["a"] and coordinator.data["b"]

    sensor = PanelForecastSensor(coordinator, entry, None, daily=False)
    assert not sensor.available
    assert sensor.native_value is None
    assert sensor.extra_state_attributes["hourly_forecast"] == []


async def test_active_planes_register_live_units_and_daily_and_hourly_windows(
    hass, setup_panels
):
    setup, provider, _ = setup_panels
    entry = await setup()
    assert provider.await_count == 2
    ids = {sensor_id(hass, entry, suffix) for suffix in ENTITY_KEYS}
    assert None not in ids and len(ids) == 4

    for slot, wattage, tilt, azimuth in (("a", 120, 10, 90), ("b", 240, 12, 270)):
        hourly = hass.states.get(
            sensor_id(hass, entry, f"forecast_panel_{slot}_irradiance_next_hour")
        )
        daily = hass.states.get(
            sensor_id(hass, entry, f"forecast_panel_{slot}_irradiation_today")
        )
        assert float(hourly.state) == wattage
        assert hourly.attributes["device_class"] == "irradiance"
        assert hourly.attributes["unit_of_measurement"] == "W/m²"
        assert hourly.attributes["tilt"] == tilt
        assert hourly.attributes["azimuth"] == azimuth
        assert hourly.attributes["hourly_forecast_unit"] == "W/m²"
        assert len(hourly.attributes["hourly_forecast"]) == 24
        assert hourly.attributes["hourly_forecast"][0] == {
            "start": "2026-10-23T12:00:00+02:00",
            "end": "2026-10-23T13:00:00+02:00",
            "value": wattage,
        }
        assert "hourly_forecast" in hourly.state_info["unrecorded_attributes"]

        assert float(daily.state) == pytest.approx(25 * wattage / 1000)
        assert daily.attributes["unit_of_measurement"] == "kWh/m²"
        assert daily.attributes["daily_forecast_unit"] == "kWh/m²"
        assert len(daily.attributes["daily_forecast"]) == 5
        assert daily.attributes["daily_forecast"][0] == {
            "date": "2026-10-23",
            "value": pytest.approx(25 * wattage / 1000),
        }
        assert daily.attributes["daily_forecast"][2] == {
            "date": "2026-10-25",
            "value": pytest.approx(25 * wattage / 1000),
        }
        assert "daily_forecast" in daily.state_info["unrecorded_attributes"]


@pytest.mark.parametrize(
    "enabled,invalid_location",
    [(False, False), (True, True)],
)
async def test_disabled_feature_or_invalid_target_skips_pv_setup(
    hass, setup_panels, enabled, invalid_location
):
    setup, provider, _ = setup_panels
    entry = await setup(enabled=enabled, invalid_location=invalid_location)
    assert entry.runtime_data.panel_forecast_coordinator is None
    assert all(sensor_id(hass, entry, suffix) is None for suffix in ENTITY_KEYS)
    provider.assert_not_awaited()


async def test_plane_failure_and_recovery_leave_other_forecast_entities_available(
    hass, setup_panels
):
    setup, provider, missing_azimuths = setup_panels
    missing_azimuths.add(-90)
    entry = await setup()
    a_hour = sensor_id(hass, entry, "forecast_panel_a_irradiance_next_hour")
    b_hour = sensor_id(hass, entry, "forecast_panel_b_irradiance_next_hour")
    maximum = sensor_id(hass, entry, "forecast_maximum_temperature_today")
    assert hass.states.get(a_hour).state == "unavailable"
    assert float(hass.states.get(b_hour).state) == 240
    assert float(hass.states.get(maximum).state) == 12

    missing_azimuths.clear()
    await entry.runtime_data.panel_forecast_coordinator.async_refresh()
    await hass.async_block_till_done()
    assert provider.await_count == 4
    assert float(hass.states.get(a_hour).state) == 120
    assert float(hass.states.get(maximum).state) == 12


async def test_panel_hour_rolls_over_without_poll_and_reload_reuses_ids(
    hass, setup_panels, freezer
):
    setup, provider, _ = setup_panels
    entry = await setup()
    ids = {suffix: sensor_id(hass, entry, suffix) for suffix in ENTITY_KEYS}
    first = ids["forecast_panel_a_irradiance_next_hour"]
    coordinator = entry.runtime_data.panel_forecast_coordinator
    coordinator._unsub_refresh()
    coordinator._unsub_refresh = None

    later = NOW.replace(hour=11, minute=0)
    freezer.move_to(later)
    async_fire_time_changed(hass, later)
    await hass.async_block_till_done()
    assert float(hass.states.get(first).state) == 240
    assert provider.await_count == 2

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not coordinator._listeners
    assert provider.await_count == 4
    assert ids == {suffix: sensor_id(hass, entry, suffix) for suffix in ENTITY_KEYS}
    assert float(hass.states.get(first).state) == 240
