"""Check shade calculations and their optional Home Assistant sensor."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss.apparent_temperature import (
    calculate_apparent_temperature,
)
from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.sensor import SENSOR_DESCRIPTIONS, MeteoSwissSensor
from ha_helpers import MockConfigEntry
from test_provider_device_metadata import provider_sources as provider_sources


@pytest.mark.parametrize(
    ("temperature", "humidity", "wind_kmh", "expected"),
    [
        # Independent decimal reference values for the Bureau's shade equation.
        (-5, 70, 18, -11.526938607728),
        (8, 80, 18, 3.328124282031),
        (12.5, 76.5, 5.4, 11.102368240050),
        (30, 65, 10, 33.126151683373),
        (0, 0, 0, -4),
        (0, 100, 0, -1.98535),
        (0, 100, 3.6, -2.68535),  # Exactly 1 m/s lowers the result by 0.7 °C.
        # Exercise the inclusive limits of the input guards.
        (-100, 100, 0, -103.999992799153),
        (100, 0, 500, -1.222222222222),
    ],
)
def test_shade_reference_values(temperature, humidity, wind_kmh, expected):
    """Keep full precision until display and convert the mean wind only once."""
    result = calculate_apparent_temperature(temperature, humidity, wind_kmh)
    assert result == pytest.approx(expected, abs=1e-10)


@pytest.mark.parametrize("index", [0, 1, 2])
@pytest.mark.parametrize(
    "invalid",
    [None, False, True, "unknown", float("nan"), float("inf"), float("-inf")],
)
def test_missing_or_invalid_input_never_becomes_zero(index, invalid):
    inputs = [8, 80, 18]
    inputs[index] = invalid
    assert calculate_apparent_temperature(*inputs) is None


@pytest.mark.parametrize(
    "inputs",
    [
        (-100.1, 50, 10),
        (100.1, 50, 10),
        (8, -0.1, 18),
        (8, 100.1, 18),
        (8, 80, -0.1),
        (8, 80, 500.1),
        (-237.7, 50, 10),
        (-238, 50, 10),
        (10**500, 50, 10),
    ],
)
def test_impossible_readings_do_not_break_updates(inputs):
    assert calculate_apparent_temperature(*inputs) is None


@pytest.mark.parametrize("source", ["meteoswiss", "openmeteo"])
async def test_optional_sensor_follows_one_current_source(
    hass, enable_custom_integrations, provider_sources, source
):
    """Enable through the registry and exercise real coordinator listeners."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "data_source": source,
            "station_id": "ZZZ",
            "station_name": "Example station",
            "postal_code": "0000",
            "latitude": 0,
            "longitude": 0,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    try:
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)
        prefix = f"{DOMAIN}_{entry.entry_id}_"
        sensor_id = registry.async_get_entity_id(
            "sensor", DOMAIN, prefix + "apparent_temperature"
        )
        air_id = registry.async_get_entity_id("sensor", DOMAIN, prefix + "temperature")
        saved = registry.async_get(sensor_id)
        assert saved.disabled_by is er.RegistryEntryDisabler.INTEGRATION
        assert saved.device_id == registry.async_get(air_id).device_id
        assert hass.states.get(sensor_id) is None

        reading = {
            "temperature": 8,
            "humidity": 80,
            "wind_speed": 18,
            "wind_gust": 75,
            "global_radiation": 620,
            "last_update": "2030-03-01T12:00:00+00:00",
            "source_status": "current",
        }
        registry.async_update_entity(sensor_id, disabled_by=None)
        with patch.object(
            type(entry.runtime_data.coordinator),
            "_async_update_data",
            new=AsyncMock(return_value=reading.copy()),
        ):
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done(wait_background_tasks=True)

        current = entry.runtime_data.coordinator
        sensor = hass.data["sensor"].get_entity(sensor_id)
        assert isinstance(sensor, MeteoSwissSensor)
        assert sensor.entity_description in SENSOR_DESCRIPTIONS
        assert sensor.entity_registry_enabled_default is False
        assert sensor.suggested_display_precision == 1
        assert sensor.native_value == pytest.approx(3.328124282031)
        assert "Steadman" in sensor.attribution
        provider = "Open-Meteo" if source == "openmeteo" else "MeteoSwiss"
        assert provider in sensor.attribution
        assert current.data == reading
        attributes = hass.states.get(sensor_id).attributes
        assert attributes["measurement_time"] == reading["last_update"]
        assert attributes["source_status"] == "current"
        assert attributes["calculated"] is True
        assert attributes["method"] == "steadman_shade"
        assert "calculated" not in hass.states.get(air_id).attributes

        # A gust cannot replace missing mean wind, even after a complete row.
        partial = {
            **reading,
            "temperature": 9,
            "last_update": "2030-03-01T12:10:00+00:00",
        }
        del partial["wind_speed"]
        current.async_set_updated_data(partial)
        state = hass.states.get(sensor_id)
        assert state.state == STATE_UNKNOWN
        assert state.attributes["measurement_time"] == partial["last_update"]
        assert hass.data["sensor"].get_entity(air_id).native_value == 9
        current.async_set_update_error(UpdateFailed("Synthetic source outage"))
        await hass.async_block_till_done()
        assert hass.states.get(sensor_id).state == STATE_UNAVAILABLE

        current.async_set_updated_data(
            {"temperature": 0, "humidity": 100, "wind_speed": 0}
        )
        assert sensor.available
        assert sensor.native_value == pytest.approx(-1.98535)
        recovered = hass.states.get(sensor_id)
        assert recovered.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
        assert hass.data["sensor"].get_entity(air_id).native_value == 0
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
