"""Exercise the photovoltaic yield and HA Energy forecast contract."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest
from homeassistant.components.energy.websocket_api import async_get_energy_platforms
from homeassistant.components.sensor import DATA_COMPONENT

from custom_components.meteoswiss import coordinator as coordinator_module
from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.coordinator import PanelForecastCoordinator
from custom_components.meteoswiss.energy import async_get_solar_forecast
from custom_components.meteoswiss.forecast_location_config import ForecastTarget
from custom_components.meteoswiss.panel_forecast import (
    PanelGeometry,
    panel_geometries,
    plant_hourly_forecast,
)
from custom_components.meteoswiss.runtime_data import MeteoSwissRuntimeData
from ha_helpers import MockConfigEntry
from test_panel_forecast_entities import (
    PANEL_OPTIONS,
    sensor_id,
    setup_panels,  # noqa: F401 - shared native setup fixture
)

HOUR = timedelta(hours=1)
END = datetime(2026, 10, 25, 1, tzinfo=UTC)
TARGET = ForecastTarget("legacy", 46.95, 7.44)

# Unequal capacities make swapped planes detectable in the synthetic array.
EAST = PanelGeometry(tilt=25, azimuth=90, peak_power_kwp=8)
WEST = PanelGeometry(tilt=25, azimuth=270, peak_power_kwp=9)


@pytest.mark.parametrize("capacity", [None, 0, -1, True, "", "bad", float("inf")])
def test_invalid_or_absent_capacity_preserves_irradiance_geometry(capacity):
    planes = panel_geometries({
        **PANEL_OPTIONS,
        "panel_a_peak_power": capacity,
        "panel_b_peak_power": 9.25,
    })
    assert planes["a"].tilt == 10
    assert planes["a"].peak_power_kwp is None
    assert planes["b"].peak_power_kwp == 9.25


def test_total_requires_complete_intervals_and_caps_shared_output_after_sum(hass):
    source = PanelForecastCoordinator(
        hass, Mock(), TARGET,
        {"a": EAST, "b": WEST},
        loss_percent=0,
        inverter_power_kw=14,
    )
    assert source.energy_wh() == {}
    assert source.energy_wh("unknown") == {}
    source.data = {
        "a": {END: 850, END + HOUR: 0, END + 2 * HOUR: 180},
        "b": {END: 1050, END + HOUR: 0, END + 3 * HOUR: 95},
    }
    assert source.energy_wh("a") == {END: 6800, END + HOUR: 0, END + 2 * HOUR: 1440}
    assert source.energy_wh("b") == {END: 9450, END + HOUR: 0, END + 3 * HOUR: 855}
    assert source.energy_wh() == {END: 14000, END + HOUR: 0}


def test_default_losses_with_only_one_capacity(hass):
    source = PanelForecastCoordinator(
        hass, Mock(), TARGET,
        {"a": EAST, "b": replace(WEST, peak_power_kwp=None)},
    )
    source.data = {"a": {END: 500}, "b": {END: 500}}
    assert source.energy_wh("a") == {END: pytest.approx(3440)}
    assert source.energy_wh("b") == {}
    assert source.energy_wh() == {END: pytest.approx(3440)}


def test_nonfinite_arithmetic_and_failed_update_do_not_publish_energy(hass):
    source = PanelForecastCoordinator(
        hass, Mock(), TARGET,
        {
            "a": replace(EAST, peak_power_kwp=1e308),
            "b": replace(WEST, peak_power_kwp=1e308),
        },
        loss_percent=0,
    )
    source.data = {
        "a": {END: 2, END + HOUR: 1, END + 2 * HOUR: 0},
        "b": {END: 0, END + HOUR: 1, END + 2 * HOUR: 0},
    }
    assert source.energy_wh("a") == {END + HOUR: 1e308, END + 2 * HOUR: 0}
    assert source.energy_wh() == {END + 2 * HOUR: 0}

    source.last_update_success = False
    assert source.energy_wh() == {}


async def test_identical_radiance_geometry_is_shared_across_different_capacities(
    hass, monkeypatch
):
    calls = 0

    async def get_json(*args, **kwargs):
        nonlocal calls
        calls += 1
        return {"hourly": {"time": [END.timestamp()], "global_tilted_irradiance": [500]}}

    monkeypatch.setattr(coordinator_module, "async_get_json", get_json)
    source = PanelForecastCoordinator(
        hass, Mock(), TARGET,
        {"a": EAST, "b": replace(EAST, peak_power_kwp=3)},
        loss_percent=0,
    )
    source.data = await source._async_update_data()
    assert calls == 1
    assert source.energy_wh("a") == {END: 4000}
    assert source.energy_wh("b") == {END: 1500}
    assert source.energy_wh() == {END: 5500}


async def test_dashboard_exposes_wh_at_interval_start_in_utc(hass):
    assert await async_get_solar_forecast(hass, "unknown") is None
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await async_get_solar_forecast(hass, entry.entry_id) is None
    session = Mock()
    entry.runtime_data = MeteoSwissRuntimeData(Mock(), "meteoswiss", session)
    assert await async_get_solar_forecast(hass, entry.entry_id) is None

    source = PanelForecastCoordinator(
        hass, session, TARGET,
        {"a": EAST, "b": WEST},
        loss_percent=0,
    )
    entry.runtime_data.panel_forecast_coordinator = source
    assert await async_get_solar_forecast(hass, entry.entry_id) is None
    source.data = {"a": {END: 100, END + HOUR: 0}, "b": {END + HOUR: 0}}
    assert await async_get_solar_forecast(hass, entry.entry_id) == {
        "wh_hours": {"2026-10-25T01:00:00+00:00": 0}
    }
    source.data["a"][END + HOUR] = 0.025
    source.data["b"][END] = 200
    assert await async_get_solar_forecast(hass, entry.entry_id) == {
        "wh_hours": {"2026-10-25T00:00:00+00:00": 2600, "2026-10-25T01:00:00+00:00": 0.2}
    }


@pytest.mark.parametrize(
    "first,last,count",
    [
        ("2026-01-01T00:00:00+01:00", "2026-01-06T00:00:00+01:00", 120),
        ("2026-03-29T00:00:00+01:00", "2026-04-03T00:00:00+02:00", 119),
        ("2026-10-25T00:00:00+02:00", "2026-10-30T00:00:00+01:00", 121),
    ],
)
def test_plant_hours_follow_swiss_dates_and_keep_real_intervals(first, last, count):
    start = datetime.fromisoformat(first).astimezone(UTC)
    # At 00:15 local time the UTC date is still the previous day.
    now = start + timedelta(minutes=15)
    values = {start + i * HOUR: 100 * i for i in range(1, count + 1)}
    values[start + HOUR] = 0
    del values[start + count * HOUR]
    rows = plant_hourly_forecast(values, now)
    assert len(rows) == count
    assert rows[0]["start"] == first
    assert rows[-1]["end"] == last
    assert rows[0]["value"] == 0
    assert rows[-1]["value"] is None
    for i, row in enumerate(rows):
        assert set(row) == {"start", "end", "value"}
        assert datetime.fromisoformat(row["start"]) == start + i * HOUR
        assert datetime.fromisoformat(row["end"]) == start + (i + 1) * HOUR
        if 0 < i < count - 1:
            assert row["value"] == pytest.approx((i + 1) / 10)
    if count == 121:
        assert rows[2]["start"] == "2026-10-25T02:00:00+02:00"
        assert rows[3]["start"] == "2026-10-25T02:00:00+01:00"
    elif count == 119:
        assert rows[2]["start"] == "2026-03-29T03:00:00+02:00"


async def test_plant_series_agrees_with_energy_and_uses_only_cached_values(
    hass, setup_panels, monkeypatch, freezer
):
    setup, provider, _ = setup_panels
    monkeypatch.setitem(PANEL_OPTIONS, "panel_a_peak_power", 8.123456789)
    monkeypatch.setitem(PANEL_OPTIONS, "panel_b_peak_power", 9.012345678)
    entry = await setup()
    hourly = sensor_id(hass, entry, "forecast_pv_energy_next_hour")
    day = sensor_id(hass, entry, "forecast_pv_energy_today")
    state = hass.states.get(hourly)
    rows = state.attributes["plant_hourly_forecast"]
    assert len(rows) == 121
    assert len(state.attributes["hourly_forecast"]) == 24
    assert rows[12:36] == state.attributes["hourly_forecast"]
    assert state.attributes["plant_hourly_forecast_unit"] == "kWh"
    assert "plant_hourly_forecast" in state.state_info["unrecorded_attributes"]
    assert len(json.dumps(dict(state.attributes), separators=(",", ":")).encode()) < 16384
    forecast = await async_get_solar_forecast(hass, entry.entry_id)
    for row in rows:
        stamp = datetime.fromisoformat(row["start"]).astimezone(UTC).isoformat()
        assert row["value"] == pytest.approx(forecast["wh_hours"][stamp] / 1000)
    for total in hass.states.get(day).attributes["daily_forecast"]:
        assert sum(
            row["value"] for row in rows if row["start"].startswith(total["date"])
        ) == pytest.approx(total["value"])
    freezer.move_to(datetime(2026, 10, 23, 22, tzinfo=UTC))
    entity = hass.data[DATA_COMPONENT].get_entity(hourly)
    later = entity.extra_state_attributes
    assert later["plant_hourly_forecast"][0] == rows[24]
    assert later["plant_hourly_forecast"][-1]["value"] is None
    entry.runtime_data.panel_forecast_coordinator.last_update_success = False
    assert not entity.available
    assert entity.extra_state_attributes["plant_hourly_forecast"] == []
    assert provider.await_count == 2


async def test_configured_forecast_registers_kwh_entities_and_keeps_plane_isolation(
    hass, setup_panels, monkeypatch
):
    setup, provider, missing_azimuths = setup_panels
    for key, value in (
        ("panel_a_peak_power", 8.0),
        ("panel_b_peak_power", 9.0),
        ("panel_loss_percent", 50.0),
        ("panel_inverter_power", 1.5),
    ):
        monkeypatch.setitem(PANEL_OPTIONS, key, value)

    entry = await setup()
    assert provider.await_count == 2
    forecast_sources = await async_get_energy_platforms(hass)
    forecast = await forecast_sources[DOMAIN](hass, entry.entry_id)
    assert forecast["wh_hours"]["2026-10-23T11:00:00+00:00"] == 1500
    for prefix, capacity, current, upcoming, daily in (
        ("panel_a", 8, 0.48, 0.96, 12),
        ("panel_b", 9, 1.08, 2.16, 27),
        ("pv", None, 1.5, 1.5, 36),
    ):
        hourly_id = sensor_id(hass, entry, f"forecast_{prefix}_energy_next_hour")
        daily_id = sensor_id(hass, entry, f"forecast_{prefix}_energy_today")
        next_hour, today = hass.states.get(hourly_id), hass.states.get(daily_id)
        assert float(next_hour.state) == pytest.approx(upcoming)
        assert float(today.state) == pytest.approx(daily)
        for state in (next_hour, today):
            assert state.attributes["device_class"] == "energy"
            assert state.attributes["unit_of_measurement"] == "kWh"
            assert "state_class" not in state.attributes
            assert state.attributes["loss_percent"] == 50
            if state is today or prefix != "pv":
                assert "plant_hourly_forecast" not in state.attributes
                assert "plant_hourly_forecast_unit" not in state.attributes
            else:
                assert state.attributes["plant_hourly_forecast"][13]["value"] == 1.5
            if prefix == "pv":
                assert state.attributes["inverter_power_kw"] == 1.5
            else:
                assert state.attributes["peak_power_kwp"] == capacity
        assert next_hour.attributes["hourly_forecast"][0]["value"] == pytest.approx(current)
        assert next_hour.attributes["hourly_forecast"][1]["value"] == pytest.approx(upcoming)
        assert today.attributes["daily_forecast"][0]["value"] == pytest.approx(daily)
        for attribute, state in (("hourly_forecast", next_hour), ("daily_forecast", today)):
            assert state.attributes[f"{attribute}_unit"] == "kWh"
            assert attribute in state.state_info["unrecorded_attributes"]

    coordinator = entry.runtime_data.panel_forecast_coordinator
    payload = {slot: values.copy() for slot, values in coordinator.data.items()}
    del payload["a"][datetime(2026, 10, 23, 12, tzinfo=UTC)]
    coordinator.async_set_updated_data(payload)
    await hass.async_block_till_done()
    total_hour_id = sensor_id(hass, entry, "forecast_pv_energy_next_hour")
    total_hour = hass.states.get(total_hour_id)
    assert total_hour.state == "unknown"
    assert total_hour.attributes["hourly_forecast"][1]["value"] is None
    assert total_hour.attributes["plant_hourly_forecast"][13]["value"] is None
    assert total_hour.attributes["plant_hourly_forecast"][14]["value"] == 1.5
    assert hass.states.get(sensor_id(hass, entry, "forecast_pv_energy_today")).state == "unknown"

    missing_azimuths.add(-90)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    for prefix in ("panel_a", "pv"):
        daily_id = sensor_id(hass, entry, f"forecast_{prefix}_energy_today")
        assert hass.states.get(daily_id).state == "unavailable"
    assert float(hass.states.get(sensor_id(hass, entry, "forecast_panel_b_energy_today")).state) == 27
    assert await forecast_sources[DOMAIN](hass, entry.entry_id) is None
    unavailable = hass.data[DATA_COMPONENT].get_entity(total_hour_id)
    assert unavailable.native_value is None
    assert unavailable.extra_state_attributes["hourly_forecast"] == []
    assert unavailable.extra_state_attributes["plant_hourly_forecast"] == []


async def test_single_capacity_does_not_require_weather_for_the_other_plane(
    hass, setup_panels, monkeypatch
):
    setup, _, missing_azimuths = setup_panels
    monkeypatch.setitem(PANEL_OPTIONS, "panel_a_peak_power", 8)
    missing_azimuths.add(90)

    entry = await setup()
    assert sensor_id(hass, entry, "forecast_panel_b_energy_today") is None
    total = hass.states.get(sensor_id(hass, entry, "forecast_pv_energy_today"))
    assert float(total.state) == pytest.approx(20.64)
    assert total.attributes["loss_percent"] == 14
    assert "inverter_power_kw" not in total.attributes


async def test_geometry_only_keeps_irradiance_without_electrical_entities(hass, setup_panels):
    setup, _, _ = setup_panels
    entry = await setup()
    for prefix in ("panel_a", "panel_b", "pv"):
        assert sensor_id(hass, entry, f"forecast_{prefix}_energy_next_hour") is None
        assert sensor_id(hass, entry, f"forecast_{prefix}_energy_today") is None
    assert sensor_id(hass, entry, "forecast_panel_a_irradiation_today") is not None
    assert await async_get_solar_forecast(hass, entry.entry_id) is None
