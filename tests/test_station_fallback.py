"""Exercise the actual station refresh path, clock, HA entities and OGD recovery."""

import asyncio
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from ha_helpers import MockConfigEntry, async_fire_time_changed
import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss import coordinator as module
from custom_components.meteoswiss.cache import MeteoSwissCache
from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.station_reserve import (
    AGGREGATE_URL,
    CONF_STATION_RESERVE_FALLBACK,
    CONF_STATION_RESERVE_SHADOW,
    SharedAggregate,
    parse_aggregate,
)

NOW = datetime(2030, 6, 5, 16, 19, 10, tzinfo=UTC)
TARGET = NOW.replace(minute=10, second=0)
HEADER = b"Station/Location;Date;tre200s0;ure200s0;rre150z0;fu3010z0;fu3010z1;tde200s0\n"
BODY = HEADER + b"ABC;203006051610;6.8;74.5;0;14.8;25.9;2.6\n"
STATION = b"station_abbr;reference_timestamp;tre200s0;htoauts0;fu3010z1\n"
STALE = STATION + b"ABC;05.06.2030 10:50;7.9;8;25.6\n"
Station = module.MeteoSwissDataUpdateCoordinator


def station_data(stamp):
    return {"temperature": 8.0, "last_update": stamp.isoformat(), "source_status": "current"}


def failed():
    return UpdateFailed(translation_domain=DOMAIN, translation_key="station_data_unreadable")


@pytest.fixture
def live(hass, freezer, monkeypatch):
    freezer.move_to(NOW)
    fetch = AsyncMock(return_value=parse_aggregate(BODY))
    source = Station(hass, "abc", 600, reserve=SharedAggregate(fetch), reserve_fallback=True)
    primary = AsyncMock(side_effect=failed())
    monkeypatch.setattr(source, "_async_station_observation", primary)
    return source, primary, fetch


async def test_real_entry_stale_http_200_and_recovery(
    hass, aioclient_mock, enable_custom_integrations, freezer, monkeypatch,
):
    """A stale 200 on startup must not leak to sensors or change the shared station cache."""
    freezer.move_to(NOW)
    cache = MeteoSwissCache()
    monkeypatch.setattr(module, "get_current_weather_cache", lambda: cache)
    entry = MockConfigEntry(
        domain=DOMAIN, data={
            "station_id": "abc", "station_name": "Example", "postal_code": "9999",
            "data_source": "meteoswiss",
        },
        options={CONF_STATION_RESERVE_FALLBACK: True, CONF_STATION_RESERVE_SHADOW: True},
    )
    entry.add_to_hass(hass)
    url = "https://data.geo.admin.ch/abc.csv"
    aioclient_mock.get(url, content=STALE)
    aioclient_mock.get(AGGREGATE_URL, content=BODY)
    with ExitStack() as stack:
        stack.enter_context(patch(
            "custom_components.meteoswiss.stations_map.MeteoSwissStationsMap.load_stations",
            return_value={},
        ))
        stack.enter_context(patch.object(Station, "_async_get_station_data_url", return_value=url))
        for cls, data in {
            module.MeteoSwissAlertsCoordinator: [], module.OpenMeteoPollenCoordinator: {},
            module.MeteoSwissForecastCoordinator: [], module.MeteoSwissPollenCoordinator: {},
            module.MeteoSwissStationConditionCoordinator: {},
        }.items():
            stack.enter_context(patch.object(cls, "_async_update_data", return_value=data))
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        source = entry.runtime_data.coordinator
        assert source.last_update_success and source.reserve_shadow == {}
        assert source._consecutive_failures == 1
        assert cache.get("station:abc") is None and cache.get("station:abc:exact") is None
        registry = er.async_get(hass)
        def entity(key):
            return registry.async_get_entity_id("sensor", DOMAIN, f"{DOMAIN}_{entry.entry_id}_{key}")
        temp_id, gust_id = entity("temperature"), entity("wind_gust")
        for eid, value in ((temp_id, 6.8), (gust_id, 25.9)):
            state = hass.states.get(eid)
            assert float(state.state) == value
            assert state.attributes["measurement_time"] == TARGET.isoformat()
            assert state.attributes["observation_source"] == "ogd_aggregate"
        assert source.data["snow_depth"] is None and source.data["precipitation"] == 0
        assert source.data["dew_point"] == 2.6
        # During recovery a sparse field from the previous row must not be re-dated.
        fresh = STALE + b"ABC;05.06.2030 16:20;7.0;;0\n"
        with patch.object(Station, "_async_download_and_parse_csv",
                          return_value=source._parse_station_csv(fresh)):
            freezer.move_to(NOW + timedelta(minutes=10))
            async_fire_time_changed(hass, NOW + timedelta(minutes=10))
            await hass.async_block_till_done(wait_background_tasks=True)
        assert source._consecutive_failures == 0
        assert entity("temperature") == temp_id and entity("wind_gust") == gust_id
        assert float(hass.states.get(temp_id).state) == 7
        assert float(hass.states.get(gust_id).state) == 0
        assert hass.states.get(temp_id).attributes["observation_source"] == "ogd_station"
        assert source.data["snow_depth"] is None
        assert "observation_source" not in cache.get("station:abc:exact")
        assert sum(call[1].path.endswith("VQHA80.csv") for call in aioclient_mock.mock_calls) == 1
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert source._cancel_expiry is None


async def test_switch_without_transient_unavailability(live, freezer):
    source, primary, fetch = live
    primary.side_effect = [station_data(TARGET), failed(), station_data(TARGET),
                           station_data(TARGET + timedelta(minutes=10))]
    await source.async_refresh()
    fetch.assert_not_awaited()
    assert source.data["observation_source"] == "ogd_station"
    changes = []
    cancel = source.async_add_listener(lambda: changes.append(source.last_update_success))
    freezer.move_to(NOW + timedelta(minutes=10))
    fetch.return_value = parse_aggregate(BODY.replace(b"1610;", b"1620;"))
    await source._handle_refresh_interval()
    assert changes == [True]
    assert source.data["observation_source"] == "ogd_aggregate"
    assert source.data["last_update"] == (TARGET + timedelta(minutes=10)).isoformat()
    # A manual refresh may not make the observation older or fetch the aggregate.
    await source.async_refresh()
    assert source.data["observation_source"] == "ogd_aggregate"
    await source.async_refresh()
    assert source.data["observation_source"] == "ogd_station"
    assert changes == [True, True, True]
    fetch.assert_awaited_once()
    cancel()
    await source.async_shutdown()


@pytest.mark.parametrize("row", [
    b"DEF;203006051610;6;50;0;8;9;",
    b"ABC;203006051610;-;50;0;8;9;",
    b"ABC;203006051610;NaN;50;0;8;9;",
    b"ABC;203006051610;-99;50;0;8;9;",
    b"ABC;203006051620;6;50;0;8;9;",
    b"ABC;203006051540;6;50;0;8;9;",
    b"ABC;203006051610;6;50;0;8;9;\nABC;203006051610;8;50;0;8;9;",
])
async def test_live_reject_invalid_aggregate(live, row):
    source, _, fetch = live
    fetch.return_value = parse_aggregate(HEADER + row)
    with pytest.raises(UpdateFailed):
        await source._async_update_data()


@pytest.mark.parametrize("offset", [600, -1])
async def test_bad_primary_clock_and_no_derived_dew_point(live, offset):
    source, primary, fetch = live
    primary.side_effect = None
    primary.return_value = station_data(NOW + timedelta(seconds=offset))
    fetch.return_value = parse_aggregate(BODY.replace(b";2.6\n", b";\n"))
    await source.async_refresh()
    assert source.data["observation_source"] == "ogd_aggregate"
    assert source.data["dew_point"] is None
    await source.async_shutdown()


async def test_expiry_is_absolute_and_does_not_cancel_polling(hass, live, freezer):
    source, _, fetch = live
    await source.async_refresh()
    original = source.data
    assert source.last_update_success
    freezer.move_to(TARGET + timedelta(minutes=29, seconds=59))
    await source.async_refresh()
    assert source.data is original and source.last_update_success
    deadline = TARGET + timedelta(minutes=30)
    freezer.move_to(deadline)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not source.last_update_success
    assert source.last_exception.translation_placeholders == {"age_minutes": "30"}
    assert source._cancel_expiry is None
    with pytest.raises(UpdateFailed):
        await source._async_update_data()
    fetch.assert_awaited_once()
    await source.async_shutdown()


async def test_reserve_timeout_keeps_valid_individual_row(live):
    source, primary, fetch = live
    primary.side_effect = None
    primary.return_value = station_data(TARGET-timedelta(minutes=10))
    fetch.side_effect = TimeoutError
    await source.async_refresh()
    assert source.last_update_success and source.data["observation_source"] == "ogd_station"
    assert "observation_source" not in primary.return_value
    await source.async_shutdown()


async def test_cancelled_or_late_aggregate_cannot_publish(live, freezer):
    source, _, fetch = live
    async def late():
        freezer.move_to(NOW + timedelta(minutes=10))
        return parse_aggregate(BODY)
    fetch.side_effect = late
    with pytest.raises(UpdateFailed):
        await source._async_update_data()
    await source.async_shutdown()
    with pytest.raises(asyncio.CancelledError):
        source._live_row({}, TARGET.timestamp(), 1800)


async def test_expiry_of_replaced_snapshot_is_inert(hass, live, freezer):
    source, _, _ = live
    await source.async_refresh()
    source.data = station_data(TARGET)
    deadline = TARGET + timedelta(minutes=30)
    freezer.move_to(deadline)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert source.last_update_success


@pytest.mark.parametrize("original", ["ogd_station", "ogd_aggregate"])
async def test_equal_reserve_time_cannot_overwrite_published_sample(live, freezer, original):
    source, primary, fetch = live
    if original == "ogd_station":
        primary.side_effect = [station_data(TARGET), failed()]
    await source.async_refresh()
    saved = source.data
    expiry = source._cancel_expiry
    freezer.move_to(NOW + timedelta(minutes=10))
    fetch.return_value = parse_aggregate(BODY.replace(b"6.8;", b"2.5;"))
    await source._handle_refresh_interval()
    assert source.last_update_success
    assert source.data is saved and source.data["observation_source"] == original
    assert source._cancel_expiry is expiry
    await source.async_shutdown()


async def test_station_data_retains_original_age_limit_when_reserve_missing(live, hass, freezer):
    source, primary, fetch = live
    previous = TARGET - timedelta(minutes=40)
    primary.side_effect = None
    primary.return_value = station_data(previous)
    fetch.return_value = {}
    await source.async_refresh()
    assert source.last_update_success and source.data["observation_source"] == "ogd_station"
    assert source.data["last_update"] == previous.isoformat()
    deadline = previous + timedelta(hours=1)
    freezer.move_to(deadline)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not source.last_update_success
    assert source.last_exception.translation_placeholders == {"age_minutes": "60"}
    await source.async_shutdown()
