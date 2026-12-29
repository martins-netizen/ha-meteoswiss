"""Exercise the station entities at the boundary between OGD publications."""

from contextlib import ExitStack
from unittest.mock import patch

from ha_helpers import MockConfigEntry
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss import coordinator as coordinators
from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.sensor import SENSOR_DESCRIPTIONS, MeteoSwissSensor
from custom_components.meteoswiss.station_reserve import (
    CONF_STATION_RESERVE_FALLBACK,
    parse_aggregate,
)
from custom_components.meteoswiss.weather import MeteoSwissWeather


async def test_station_entities_follow_aggregate_and_recover(
    hass, enable_custom_integrations, freezer,
):
    """Real HA registrations and state machine, simulated coordinator results."""
    freezer.move_to("2030-06-05T16:19:10+00:00")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "station_id": "abc", "station_name": "Example",
            "postal_code": "9999", "data_source": "meteoswiss",
        },
        options={CONF_STATION_RESERVE_FALLBACK: True},
    )
    entry.add_to_hass(hass)
    primary = {
        "observation_source": "ogd_station",
        "last_update": "2030-06-05T16:00:00+00:00",
        "temperature": 8.0, "humidity": 60, "wind_gust": 9.5,
        "precipitation": 1.3, "precipitation_interval_seconds": 600,
        "source_status": "current", "pending_rows": 0,
    }
    with ExitStack() as stack:
        stack.enter_context(patch(
            "custom_components.meteoswiss.stations_map.MeteoSwissStationsMap.load_stations",
            return_value={},
        ))
        for cls, result in {
            coordinators.MeteoSwissDataUpdateCoordinator: primary,
            coordinators.MeteoSwissAlertsCoordinator: [],
            coordinators.MeteoSwissForecastCoordinator: [],
            coordinators.OpenMeteoPollenCoordinator: {},
            coordinators.MeteoSwissPollenCoordinator: {},
            coordinators.MeteoSwissStationConditionCoordinator: {},
        }.items():
            stack.enter_context(patch.object(cls, "_async_update_data", return_value=result))
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)
        coordinator = entry.runtime_data.coordinator

        def registered_ids():
            return {
                key: registry.async_get_entity_id(
                    "weather" if key == "weather" else "sensor",
                    DOMAIN, f"{DOMAIN}_{entry.entry_id}_{key}",
                )
                for key in ("weather", "temperature", "humidity", "wind_gust", "precipitation")
            }

        ids = registered_ids()
        assert all(ids.values())

        def state(key):
            return hass.states.get(ids[key])

        def check_source(source, stamp):
            assert registered_ids() == ids
            for key in ids:
                assert state(key).attributes["observation_source"] == source
                assert state(key).attributes["measurement_time"] == stamp

        check_source("ogd_station", primary["last_update"])
        assert float(state("temperature").state) == 8
        assert float(state("wind_gust").state) == 9.5

        reading = parse_aggregate(
            b"Station/Location;Date;tre200s0;fu3010z1;rre150z0\n"
            b"ABC;203006051610;6.7;0;0\n"
        )["ABC"]
        aggregate = coordinator._parse_csv_row(reading.as_station_row())
        aggregate.update(observation_source="ogd_aggregate", source_status="current")
        coordinator.async_set_updated_data(aggregate)
        check_source("ogd_aggregate", "2030-06-05T16:10:00+00:00")
        assert float(state("temperature").state) == 6.7
        assert float(state("wind_gust").state) == 0
        assert float(state("precipitation").state) == 0
        assert state("precipitation").attributes["measurement_interval_seconds"] == 600
        assert state("humidity").state == "unknown"
        assert state("weather").attributes.get("humidity") is None
        assert state("weather").attributes["temperature"] == 6.7
        assert "precipitation_current_hour" not in aggregate

        coordinator.async_set_update_error(UpdateFailed("Outage"))
        assert all(state(key).state == "unavailable" for key in ids)
        coordinator.async_set_updated_data({**primary, "last_update": aggregate["last_update"]})
        check_source("ogd_station", aggregate["last_update"])
        assert float(state("humidity").state) == 60
        assert float(state("wind_gust").state) == 9.5
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_unmarked_observations_preserve_existing_attributes(hass):
    """The default station path still has its original metadata."""
    entry = MockConfigEntry(domain=DOMAIN)
    coordinator = coordinators.MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    timestamp = "2030-06-05T16:10:00+00:00"
    coordinator.data = {"last_update": timestamp, "temperature": -2.5}
    description = next(d for d in SENSOR_DESCRIPTIONS if d.key == "temperature")
    sensor = MeteoSwissSensor(coordinator, entry, description, "Example")
    weather = MeteoSwissWeather(coordinator, None, entry, "Example")
    assert sensor.extra_state_attributes == {
        "measurement_time": timestamp, "source_status": None, "pending_rows": 0,
    }
    assert weather.extra_state_attributes is None
    coordinator.data["observation_source"] = "ogd_aggregate"
    coordinator.last_update_success = False
    assert "observation_source" not in sensor.extra_state_attributes
    assert weather.extra_state_attributes is None
