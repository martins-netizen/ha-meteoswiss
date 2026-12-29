"""Run the temperature fallback through HA entry setup using simulated HTTP."""

from datetime import UTC, datetime, timedelta
import json
from unittest.mock import AsyncMock

import pytest
from homeassistant.helpers import entity_registry as er

from ha_helpers import MockConfigEntry, async_fire_time_changed
from custom_components.meteoswiss import coordinator as module
from custom_components.meteoswiss.cache import MeteoSwissCache
from custom_components.meteoswiss.const import CONF_UPDATE_INTERVAL, DOMAIN
from custom_components.meteoswiss.station_reserve import (
    AGGREGATE_URL,
    APP_URL,
    CONF_STATION_RESERVE_APP_TEMPERATURE,
    CONF_STATION_RESERVE_FALLBACK,
    CONF_STATION_RESERVE_SHADOW,
    MAX_APP_BYTES,
)

PRIMARY_URL = "https://data.geo.admin.ch/abc.csv"
TARGET = datetime(2030, 6, 5, 16, 10, tzinfo=UTC)
OLDER = TARGET - timedelta(minutes=10)
PRIMARY = (
    b"station_abbr;reference_timestamp;tre200s0;fu3010z1\n"
    b"ABC;05.06.2030 15:50;7.9;25.6\n"
)
AGGREGATE = (
    b"Station/Location;Date;tre200s0;ure200s0;rre150z0;fu3010z1\n"
    b"ABC;203006051600;6.8;74.5;0;25.9\n"
)
LIVE = {
    CONF_STATION_RESERVE_FALLBACK: True,
    CONF_STATION_RESERVE_APP_TEMPERATURE: True,
}


def app_body(stamp=TARGET, code="ABC", value=6.9):
    """Only temperature and smnTime may reach the station sensors."""
    row = {"smnTime": int(stamp.timestamp()) * 1000, "temperature": value,
           "humidity": 45, "windGust": 42, "precipitation": 12}
    return json.dumps({"data": {code: row}}).encode()


@pytest.fixture
async def start(hass, aioclient_mock, enable_custom_integrations, freezer, monkeypatch):
    """Keep the station coordinator and HTTP pipeline real, isolate all other sources."""
    freezer.move_to(TARGET + timedelta(minutes=9, seconds=10))
    cache = MeteoSwissCache()
    monkeypatch.setattr(module, "get_current_weather_cache", lambda: cache)
    monkeypatch.setattr(
        "custom_components.meteoswiss.stations_map.MeteoSwissStationsMap.load_stations",
        AsyncMock(return_value={}),
    )

    async def station_url(source):
        return f"https://data.geo.admin.ch/{source.station_id}.csv"

    monkeypatch.setattr(
        module.MeteoSwissDataUpdateCoordinator, "_async_get_station_data_url", station_url,
    )
    for cls, data in {
        module.MeteoSwissAlertsCoordinator: [], module.OpenMeteoPollenCoordinator: {},
        module.MeteoSwissForecastCoordinator: [], module.MeteoSwissPollenCoordinator: {},
        module.MeteoSwissStationConditionCoordinator: {},
    }.items():
        monkeypatch.setattr(cls, "_async_update_data", AsyncMock(return_value=data))

    async def setup(*, options=None, primary=PRIMARY, aggregate=AGGREGATE, app=None, station="abc"):
        entry = MockConfigEntry(
            domain=DOMAIN,
            data={"station_id": station, "station_name": "Example " + station,
                  "postal_code": "9999", "data_source": "meteoswiss"},
            options=dict(LIVE if options is None else options),
        )
        entry.add_to_hass(hass)
        aioclient_mock.get(f"https://data.geo.admin.ch/{station}.csv", content=primary)
        if not active:
            aioclient_mock.get(AGGREGATE_URL, content=aggregate)
            aioclient_mock.get(APP_URL, **(app or {"content": app_body()}))
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        registry = er.async_get(hass)

        def sensor(key):
            uid = f"{DOMAIN}_{entry.entry_id}_{key}"
            return hass.states.get(registry.async_get_entity_id("sensor", DOMAIN, uid))

        urls = [str(call[1]) for call in aioclient_mock.mock_calls]
        active.append(entry)
        return entry.runtime_data.coordinator, sensor, urls

    active = []
    yield setup
    for entry in active:
        assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize(("options", "expected"), [
    ({}, [PRIMARY_URL]),
    ({CONF_STATION_RESERVE_APP_TEMPERATURE: True}, [PRIMARY_URL]),
    ({CONF_STATION_RESERVE_SHADOW: True, CONF_STATION_RESERVE_APP_TEMPERATURE: True},
     [PRIMARY_URL]),
    ({**LIVE, CONF_UPDATE_INTERVAL: 1200}, [PRIMARY_URL]),
    ({CONF_STATION_RESERVE_FALLBACK: True, CONF_STATION_RESERVE_SHADOW: True},
     [PRIMARY_URL, AGGREGATE_URL]),
    ({**LIVE, CONF_STATION_RESERVE_APP_TEMPERATURE: "false"}, [PRIMARY_URL, AGGREGATE_URL]),
])
async def test_app_requires_explicit_live_opt_in_and_regular_schedule(start, options, expected):
    coordinator, _, urls = await start(options=options)
    assert coordinator.last_update_success
    assert urls == expected


@pytest.mark.parametrize(("primary", "aggregate", "expected"), [
    (PRIMARY.replace(b"15:50", b"16:10"), AGGREGATE, [PRIMARY_URL]),
    (PRIMARY, AGGREGATE.replace(b"1600;", b"1610;"), [PRIMARY_URL, AGGREGATE_URL]),
])
async def test_app_not_requested_when_ogd_current(start, primary, aggregate, expected):
    coordinator, sensor, urls = await start(primary=primary, aggregate=aggregate)
    assert coordinator.last_update_success
    assert urls == expected
    assert sensor("temperature").attributes["measurement_time"] == TARGET.isoformat()


async def test_newer_app_temperature_leaves_ogd_fields_at_their_own_time(start):
    coordinator, sensor, urls = await start()
    assert urls == [PRIMARY_URL, AGGREGATE_URL, APP_URL]
    assert coordinator.last_update_success
    temperature = sensor("temperature")
    assert float(temperature.state) == 6.9
    assert temperature.attributes["measurement_time"] == TARGET.isoformat()
    assert temperature.attributes["observation_source"] == "app_station"
    for key, value in (("humidity", 74.5), ("wind_gust", 25.9), ("precipitation", 0)):
        state = sensor(key)
        assert float(state.state) == value
        assert state.attributes["measurement_time"] == OLDER.isoformat()
        assert state.attributes["observation_source"] == "ogd_aggregate"


async def test_only_app_available_at_startup(start):
    coordinator, sensor, urls = await start(
        primary=PRIMARY.replace(b"15:50", b"10:50"), aggregate=b"",
    )
    assert urls == [PRIMARY_URL, AGGREGATE_URL, APP_URL]
    assert coordinator.last_update_success
    assert coordinator.data["observation_source"] == "app_station"
    assert coordinator.data["last_update"] == TARGET.isoformat()
    assert float(sensor("temperature").state) == 6.9
    for key in ("humidity", "wind_gust", "precipitation"):
        assert sensor(key).state in ("unavailable", "unknown")


async def test_shared_download_respects_station_identity(start):
    """Two entries in the same window share both files, not the selected readings."""
    _, first, _ = await start()
    _, second, urls = await start(station="def", primary=PRIMARY.replace(b"ABC", b"DEF"))
    assert urls == [PRIMARY_URL, AGGREGATE_URL, APP_URL, "https://data.geo.admin.ch/def.csv"]
    assert first("temperature").attributes["observation_source"] == "app_station"
    assert second("temperature").attributes["observation_source"] == "ogd_station"
    assert float(second("temperature").state) == 7.9


@pytest.mark.parametrize("response", [
    {"content": b"not JSON"},
    {"content": b"[" * 10000 + b"]" * 10000},
    {"content": b" " * MAX_APP_BYTES + app_body()},
    {"content": app_body(code="DEF")},
    {"content": app_body(value=True)},
    {"content": app_body(stamp=OLDER)},
    {"content": app_body(stamp=TARGET + timedelta(minutes=10))},
    {"status": 302, "headers": {"Location": "https://example.invalid/other"}},
    {"status": 503},
])
async def test_app_failure_cannot_hide_valid_official_report(start, response):
    coordinator, sensor, urls = await start(app=response)
    assert urls == [PRIMARY_URL, AGGREGATE_URL, APP_URL]
    assert coordinator.last_update_success
    temperature = sensor("temperature")
    assert float(temperature.state) == 6.8
    assert temperature.attributes["measurement_time"] == OLDER.isoformat()
    assert temperature.attributes["observation_source"] == "ogd_aggregate"


async def test_app_recovers_while_older_wind_keeps_its_original_deadline(
    hass, start, freezer, aioclient_mock,
):
    """One-hour primary validity can outlive an intervening App temperature."""
    coordinator, sensor, _ = await start(primary=PRIMARY.replace(b"15:50", b"16:00"), aggregate=b"")
    assert float(sensor("temperature").state) == 6.9

    async def advance(when):
        freezer.move_to(when)
        async_fire_time_changed(hass, when)
        await hass.async_block_till_done(wait_background_tasks=True)

    # The initial App reading expires at 16:40 UTC. No older temperature may return.
    await advance(TARGET + timedelta(minutes=19, seconds=10))
    await advance(TARGET + timedelta(minutes=29, seconds=10))
    await advance(TARGET + timedelta(minutes=30))
    assert sensor("temperature").state == "unavailable"
    assert float(sensor("wind_gust").state) == 25.6

    aioclient_mock.clear_requests()
    aioclient_mock.get(PRIMARY_URL, content=b"")
    aioclient_mock.get(AGGREGATE_URL, content=b"")
    latest = TARGET + timedelta(minutes=30)
    aioclient_mock.get(APP_URL, content=app_body(stamp=latest, value=7.1))
    await advance(latest + timedelta(minutes=9, seconds=10))
    assert coordinator.data["temperature_override"]["temperature"] == 7.1
    assert not coordinator.data.get("temperature_expired")
    assert float(sensor("temperature").state) == 7.1
    assert sensor("temperature").attributes["measurement_time"] == latest.isoformat()
    assert sensor("wind_gust").attributes["measurement_time"] == OLDER.isoformat()
    await advance(latest + timedelta(minutes=19, seconds=10))
    await advance(OLDER + timedelta(hours=1))
    assert sensor("wind_gust").state == "unavailable"
    assert float(sensor("temperature").state) == 7.1
    assert sensor("temperature").attributes["measurement_time"] == latest.isoformat()


async def test_same_timestamp_returns_to_each_higher_priority_source(
    hass, start, freezer, aioclient_mock,
):
    """Corrections from matching official samples win without changing the entity."""
    _, sensor, _ = await start()
    original = sensor("temperature")
    assert original.attributes["observation_source"] == "app_station"

    async def check(minutes, primary, aggregate, source, expected):
        aioclient_mock.clear_requests()
        aioclient_mock.get(PRIMARY_URL, content=primary)
        aioclient_mock.get(AGGREGATE_URL, content=aggregate)
        aioclient_mock.get(APP_URL, content=app_body())
        scheduled = TARGET + timedelta(minutes=minutes, seconds=10)
        freezer.move_to(scheduled)
        async_fire_time_changed(hass, scheduled)
        await hass.async_block_till_done(wait_background_tasks=True)
        state = sensor("temperature")
        assert state.entity_id == original.entity_id
        assert state.attributes["observation_source"] == source
        assert state.attributes["measurement_time"] == TARGET.isoformat()
        assert float(state.state) == expected

    matched = AGGREGATE.replace(b"1600;", b"1610;")
    await check(19, PRIMARY, matched, "ogd_aggregate", 6.8)
    await check(29, PRIMARY.replace(b"15:50", b"16:10"), matched, "ogd_station", 7.9)
