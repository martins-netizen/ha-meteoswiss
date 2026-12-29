"""Keep the station graph and the weather entity consistent through a late OGD run."""

import pytest

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss.const import DOMAIN
from test_provider_device_metadata import make_entry, provider_sources as provider_sources


@pytest.fixture
async def station(hass, enable_custom_integrations, provider_sources):
    """Exercise the existing HA registry and state machine without provider I/O."""
    entry = make_entry(hass, "meteoswiss")
    assert await hass.config_entries.async_setup(entry.entry_id)
    try:
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)
        ids = {
            key: registry.async_get_entity_id(
                "weather" if key == "weather" else "sensor",
                DOMAIN, f"{DOMAIN}_{entry.entry_id}_{key}",
            )
            for key in (
                "weather", "temperature", "apparent_temperature", "humidity",
                "wind_speed", "wind_gust", "precipitation",
            )
        }
        assert all(ids.values())
        registry.async_update_entity(ids["apparent_temperature"], disabled_by=None)
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        current = entry.runtime_data.coordinator

        def state(key):
            return hass.states.get(ids[key])

        yield current, state, ids
    finally:
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_existing_entities_keep_separate_observation_times(hass, station):
    """Temperature survives a gap without inventing matching OGD observations."""
    current, state, ids = station
    ogd = {
        "observation_source": "ogd_aggregate", "source_status": "current",
        "last_update": "2030-06-05T16:00:00+00:00", "pending_rows": 0,
        "temperature": 6.6, "humidity": 73, "wind_speed": 13,
        "wind_gust": 22.7, "precipitation": 0.1, "precipitation_interval_seconds": 600,
    }
    app = {
        "temperature": 6.7, "last_update": "2030-06-05T16:10:00+00:00",
        "observation_source": "app_station",
    }
    current.async_set_updated_data(ogd)
    assert float(state("temperature").state) == 6.6
    apparent = float(state("apparent_temperature").state)

    def check_temperature():
        assert float(state("temperature").state) == 6.7
        attrs = state("temperature").attributes
        assert attrs["measurement_time"] == app["last_update"]
        assert attrs["observation_source"] == "app_station"
        assert attrs["source_status"] == "current"
        assert attrs["pending_rows"] == 0
        weather = state("weather").attributes
        assert weather["temperature"] == 6.7
        assert weather["temperature_measurement_time"] == app["last_update"]
        assert weather["temperature_observation_source"] == "app_station"
        assert state("apparent_temperature").state == STATE_UNAVAILABLE

    current.async_set_updated_data({**ogd, "temperature_override": app})
    check_temperature()
    for key in ("humidity", "wind_speed", "wind_gust", "precipitation", "weather"):
        attrs = state(key).attributes
        assert attrs["measurement_time"] == ogd["last_update"]
        assert attrs["observation_source"] == "ogd_aggregate"
        if key != "weather":
            assert float(state(key).state) == ogd[key]
    assert state("precipitation").attributes["measurement_interval_seconds"] == 600
    assert state("weather").attributes["humidity"] == 73
    assert state("weather").attributes["wind_speed"] == 13

    # When the OGD row expires, only the fresh temperature survives.
    current.async_set_updated_data({**app, "source_status": "current", "pending_rows": 0})
    check_temperature()
    assert state("weather").attributes["observation_source"] == "app_station"
    assert state("weather").attributes["measurement_time"] == app["last_update"]
    for key in ("humidity", "wind_speed", "wind_gust", "precipitation"):
        assert state(key).state == STATE_UNAVAILABLE
        assert state("weather").attributes.get(key) is None
        entity = hass.data["sensor"].get_entity(ids[key])
        assert entity.native_value is None
        assert entity.extra_state_attributes == {}

    current.async_set_update_error(UpdateFailed("Simulated expiry"))
    assert all(state(key).state == STATE_UNAVAILABLE for key in ids)

    # Recovery at the same measurement time keeps existing graph identities.
    current.async_set_updated_data({
        **ogd, "last_update": app["last_update"], "observation_source": "ogd_station",
    })
    assert float(state("temperature").state) == 6.6
    assert float(state("apparent_temperature").state) == apparent
    assert "temperature_measurement_time" not in state("weather").attributes
    assert "temperature_observation_source" not in state("weather").attributes
    for key in ids:
        assert state(key).attributes["observation_source"] == "ogd_station"
        assert state(key).attributes["measurement_time"] == app["last_update"]


async def test_app_expires_before_primary_without_temperature_regression(station):
    """A usable primary row may outlive the newer App temperature."""
    current, state, _ = station
    primary = {
        "observation_source": "ogd_station",
        "last_update": "2030-06-05T16:00:00+00:00",
        "temperature": 6.6, "humidity": 73, "wind_speed": 13,
    }
    current.async_set_updated_data({
        **primary,
        "temperature_override": {
            "temperature": 0.0, "last_update": "2030-06-05T16:10:00+00:00",
            "observation_source": "app_station",
        },
    })
    assert float(state("temperature").state) == 0
    assert state("weather").attributes["temperature"] == 0

    current.async_set_updated_data({
        **primary, "temperature": None, "temperature_expired": True,
    })
    for key in ("temperature", "apparent_temperature"):
        assert state(key).state == STATE_UNAVAILABLE
        assert "measurement_time" not in state(key).attributes
    assert float(state("humidity").state) == 73
    assert state("humidity").attributes["measurement_time"] == primary["last_update"]
    assert state("wind_speed").attributes["observation_source"] == "ogd_station"
    weather = state("weather").attributes
    assert weather.get("temperature") is None
    assert "temperature_measurement_time" not in weather
    assert "temperature_observation_source" not in weather
    assert weather["measurement_time"] == primary["last_update"]
    assert weather["wind_speed"] == 13

    current.async_set_updated_data({
        **primary, "last_update": "2030-06-05T16:40:00+00:00", "temperature": 7.1,
    })
    assert float(state("temperature").state) == 7.1
    assert state("apparent_temperature").state != STATE_UNAVAILABLE
