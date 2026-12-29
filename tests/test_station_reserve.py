"""Offline regressions for a delayed station file and official aggregate reserve."""
import asyncio
from datetime import UTC, datetime, timedelta
import json
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from custom_components.meteoswiss import coordinator as coordinator_module
from custom_components.meteoswiss import diagnostics
from custom_components.meteoswiss.station_reserve import (
    AggregateReading,
    SharedAggregate,
    aligned_target,
    latest_due_target,
    parse_aggregate,
    parse_app_temperatures,
    select_reserve,
)

NOW = datetime(2030, 6, 5, 16, 19, 10, tzinfo=UTC)
TARGET = int(NOW.timestamp()) - 550
HEADER = "Station/Location;Date;tre200s0;ure200s0;rre150z0;fu3010z0;fu3010z1;gre000z0"
ROW = "ABC;203006051610;6.8;75.5;0;19.1;31.3;"
PAYLOAD = (HEADER + "\n" + ROW + "\n").encode()


def test_official_aggregate_outage_sample():
    """A 200 response with an hours-old station time cannot mask a newer row."""
    reading = parse_aggregate(PAYLOAD)["ABC"]
    selected = select_reserve(
        reading, primary=NOW - timedelta(hours=5), previous=None,
        target=TARGET, now=NOW.timestamp(),
    )
    assert selected == reading
    assert dict(reading.values) == {
        "tre200s0": 6.8, "ure200s0": 75.5, "rre150z0": 0,
        "fu3010z0": 19.1, "fu3010z1": 31.3,
    }
    assert reading.as_station_row()["reference_timestamp"] == "2030-06-05T16:10:00+00:00"
    assert "gre000z0" not in reading.as_station_row()


@pytest.mark.parametrize("row", [
    ROW.replace("203006051610", "203006051611"),
    ROW.replace("203006051610", ""),
    ROW.replace("203006051610", "not-a-time"),
    ROW.replace("203006051610", "203006321610"),
    ROW.replace("ABC", "ABCX"),
    ROW + ";extra",
    "ABC;203006051610",
    "ABC;203006051610;;;;;;",
])
def test_invalid_row(row):
    assert not parse_aggregate((HEADER + "\n" + row + "\n").encode())


def test_duplicates_and_missing():
    assert parse_aggregate(PAYLOAD + (ROW + "\n").encode()) == parse_aggregate(PAYLOAD)
    assert not parse_aggregate(PAYLOAD + (ROW.replace("6.8", "6.9") + "\n").encode())
    invalid = ROW.replace("6.8", "NaN").replace("75.5", "110").replace("19.1", "-1")
    assert dict(parse_aggregate((HEADER + "\n" + invalid + "\n").encode())["ABC"].values) == {
        "rre150z0": 0, "fu3010z1": 31.3,
    }


@pytest.mark.parametrize("body", [b"", b"Station/Location;Date\n", b"A"*262145,
                                  b"Station/Location;Date;tre200s0;tre200s0\n"])
def test_invalid_schema(body):
    with pytest.raises(ValueError):
        parse_aggregate(body)


@pytest.mark.parametrize("primary,previous,stamp,accepted", [
    (TARGET, None, TARGET, False),
    (TARGET - 600, None, TARGET, True),
    (None, TARGET, TARGET-600, False),
    (None, None, TARGET-1800, False),
    (None, None, TARGET+600, False),
    (None, None, TARGET-1200, True),
])
def test_newer_bounded_nonregressing(primary, previous, stamp, accepted):
    item = AggregateReading(stamp, (("tre200s0", 7.0),))
    assert bool(select_reserve(
        item, primary=datetime.fromtimestamp(primary, UTC) if primary else None,
        previous=previous, target=TARGET, now=NOW.timestamp(),
    )) is accepted


def test_missing_candidate_and_window():
    assert select_reserve(None, primary=None, previous=None, target=TARGET, now=NOW.timestamp()) is None
    assert aligned_target(NOW.timestamp()) == TARGET
    assert aligned_target(NOW.timestamp()-10) is None
    assert aligned_target(NOW.timestamp()+16) is None


async def test_shared_success_and_station_identity():
    fetch = AsyncMock(return_value=parse_aggregate(PAYLOAD))
    shared = SharedAggregate(fetch)
    a, b, c = await asyncio.gather(
        shared.read(TARGET, "ABC"), shared.read(TARGET, "DEF"),
        shared.read(TARGET, "abc"),
    )
    assert a == c and a is not None and b is None
    assert fetch.await_count == 1
    assert await shared.read(TARGET-600, "ABC") is None
    await shared.read(TARGET+600, "ABC")
    assert fetch.await_count == 2


@pytest.mark.parametrize("error", [TimeoutError, ValueError, OSError, aiohttp.ClientError])
async def test_failed_window_no_retry(error):
    fetch = AsyncMock(side_effect=error)
    shared = SharedAggregate(fetch)
    assert await shared.read(TARGET, "ABC") is None
    assert shared.failed
    assert await shared.read(TARGET, "DEF") is None
    assert fetch.await_count == 1


async def test_cancelled_window_no_retry():
    fetch = AsyncMock(side_effect=asyncio.CancelledError)
    shared = SharedAggregate(fetch)
    with pytest.raises(asyncio.CancelledError):
        await shared.read(TARGET, "ABC")
    assert await shared.read(TARGET, "ABC") is None
    assert fetch.await_count == 1


def test_app_offline_temperature_only():
    document = {"data": {
        "ABC": {"smnTime": TARGET*1000, "temperature": 6.8, "wind": 19.1},
        "DEF": {"smnTime": TARGET*1000+1, "temperature": 7},
        "GHI": {"smnTime": TARGET*1000, "temperature": "7"},
        "NO": {"smnTime": TARGET*1000, "temperature": 7},
    }}
    result = parse_app_temperatures(json.dumps(document).encode())
    assert result == {"ABC": AggregateReading(TARGET, (("tre200s0", 6.8),))}
    for invalid in (b'[]', b'{"data":{},"data":{}}', b' '*2097153):
        with pytest.raises(ValueError):
            parse_app_temperatures(invalid)


class Clock(datetime):
    """Keep scheduler tests independent from the wall clock."""
    current = NOW

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz)


@pytest.mark.parametrize("success", [True, False])
async def test_scheduled_shadow_does_not_replace_station(hass, monkeypatch, success):
    """In a real outage primary sensors stay unavailable until separately enabled."""
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    shared = SharedAggregate(AsyncMock(return_value=parse_aggregate(PAYLOAD)))
    pending = []
    coordinator = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=shared, reserve_task=pending.append,
    )
    original = {"last_update": (NOW-timedelta(hours=5)).isoformat(), "temperature": 7.9}

    async def refresh(*args):
        coordinator.data = original
        coordinator.last_update_success = success

    with patch.object(DataUpdateCoordinator, "_handle_refresh_interval", side_effect=refresh):
        await coordinator._handle_refresh_interval()
    assert len(pending) == 1 and coordinator.data is original
    assert coordinator.last_update_success is success
    await pending.pop()
    assert coordinator.data is original and coordinator.last_update_success is success
    assert coordinator.reserve_shadow == {
        "status": "newer_candidate",
        "target_time": "2030-06-05T16:10:00+00:00",
        "comparison_time": NOW.isoformat(),
        "primary_measurement_time": original["last_update"],
        "measurement_time": "2030-06-05T16:10:00+00:00",
        "measured_fields": 5,
    }
    monkeypatch.setattr(diagnostics, "datetime", Clock)
    report = diagnostics._coordinator_diagnostics(coordinator, "current")
    assert report["station_reserve_shadow"] == {
        **coordinator.reserve_shadow, "comparison_current": True,
    }
    assert "temperature" not in report["station_reserve_shadow"]


@pytest.mark.parametrize("enabled,interval,stamp,expected", [
    (False, 600, TARGET-600, None),
    (True, 900, TARGET-600, "waiting"),
    (True, 600, TARGET, "primary_current"),
])
async def test_current_or_disabled_needs_no_reserve(hass, monkeypatch, enabled, interval, stamp, expected):
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    fetch = AsyncMock(return_value=parse_aggregate(PAYLOAD))
    pending = []
    coordinator = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", interval, reserve=SharedAggregate(fetch) if enabled else None,
        reserve_task=pending.append,
    )
    coordinator.data = {"last_update": datetime.fromtimestamp(stamp, UTC).isoformat()}
    with patch.object(DataUpdateCoordinator, "_handle_refresh_interval", new_callable=AsyncMock):
        await coordinator._handle_refresh_interval()
    assert not pending
    assert coordinator.reserve_shadow.get("status") == expected
    fetch.assert_not_awaited()


async def test_unavailable_reserve_does_not_modify_primary(hass, monkeypatch):
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    shared = SharedAggregate(AsyncMock(side_effect=TimeoutError))
    coordinator = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=shared,
    )
    coordinator.data = {"last_update": NOW.isoformat(), "temperature": 8}
    await coordinator._async_compare_reserve(TARGET, None)
    assert coordinator.reserve_shadow == {
        "status": "reserve_unavailable",
        "target_time": "2030-06-05T16:10:00+00:00",
        "comparison_time": NOW.isoformat(),
        "primary_measurement_time": None,
    }
    assert coordinator.data["temperature"] == 8


async def test_native_entry_outage_forecast_and_opt_in_shadow(
    hass, aioclient_mock, enable_custom_integrations, freezer, monkeypatch,
):
    """The draft must not turn a station outage into a forecast outage or a fake recovery."""
    from contextlib import ExitStack
    from ha_helpers import MockConfigEntry, async_fire_time_changed
    from homeassistant.helpers import entity_registry as er
    from homeassistant.helpers.update_coordinator import UpdateFailed
    from custom_components.meteoswiss.const import DOMAIN
    from custom_components.meteoswiss.forecast import OPEN_METEO_BASE_URL
    from custom_components.meteoswiss.station_reserve import AGGREGATE_URL, CONF_STATION_RESERVE_SHADOW

    freezer.move_to(NOW)
    hass.config.latitude, hass.config.longitude = 47.0, 8.0
    entry = MockConfigEntry(
        domain=DOMAIN, data={
            "station_id": "abc", "station_name": "Example",
            "postal_code": "9999", "data_source": "meteoswiss",
        },
        options={CONF_STATION_RESERVE_SHADOW: True},
    )
    entry.add_to_hass(hass)
    hour = int(NOW.replace(minute=0, second=0).timestamp())
    aioclient_mock.get(OPEN_METEO_BASE_URL, json={
        "hourly": {"time": [hour, hour+3600], "temperature_2m": [6, 7]},
    })
    aioclient_mock.get(AGGREGATE_URL, content=PAYLOAD.replace(b"203006051610", b"203006051620"))
    with ExitStack() as stack:
        stack.enter_context(patch(
            "custom_components.meteoswiss.stations_map.MeteoSwissStationsMap.load_stations",
            return_value={},
        ))
        primary = stack.enter_context(patch.object(
            coordinator_module.MeteoSwissDataUpdateCoordinator, "_async_station_observation",
            side_effect=UpdateFailed(
                translation_domain=DOMAIN, translation_key="station_data_unreadable"
            ),
        ))
        for cls, data in {
            "MeteoSwissAlertsCoordinator": [], "OpenMeteoPollenCoordinator": {},
            "MeteoSwissPollenCoordinator": {}, "MeteoSwissStationConditionCoordinator": {},
        }.items():
            stack.enter_context(patch.object(getattr(coordinator_module, cls), "_async_update_data", return_value=data))
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        source = entry.runtime_data.coordinator
        assert not source.last_update_success
        assert source.reserve_shadow == {"status": "waiting"}
        weather_entities = [item for item in er.async_entries_for_config_entry(
            er.async_get(hass), entry.entry_id
        ) if item.domain == "weather"]
        forecast = next(item.entity_id for item in weather_entities if item.unique_id.endswith("_forecast_weather"))
        current = next(item.entity_id for item in weather_entities if not item.unique_id.endswith("_forecast_weather"))
        assert hass.states.get(current).state == "unavailable"
        assert hass.states.get(forecast).state != "unavailable"
        freezer.move_to(NOW + timedelta(minutes=10))
        async_fire_time_changed(hass, NOW + timedelta(minutes=10))
        await hass.async_block_till_done(wait_background_tasks=True)
        assert source.reserve_shadow["status"] == "newer_candidate"
        report = diagnostics._coordinator_diagnostics(source, "current")
        assert report["station_reserve_shadow"]["comparison_current"] is True
        assert source.reserve_shadow["target_time"] == "2030-06-05T16:20:00+00:00"
        assert source.reserve_shadow["comparison_time"] == (NOW + timedelta(minutes=10)).isoformat()
        assert hass.states.get(current).state == "unavailable"
        result = await hass.services.async_call(
            "weather", "get_forecasts", {"entity_id": forecast, "type": "daily"},
            blocking=True, return_response=True,
        )
        assert result[forecast]["forecast"]
        assert sum(call[1].path.endswith("VQHA80.csv") for call in aioclient_mock.mock_calls) == 1
        assert primary.await_count >= 2
        # At the next due slot, the previous result is visibly old before polling.
        freezer.move_to(NOW + timedelta(minutes=20))
        report = diagnostics._coordinator_diagnostics(source, "current")
        assert report["station_reserve_shadow"]["comparison_current"] is False
        primary.side_effect = None
        primary.return_value = {
            "last_update": "2030-06-05T16:30:00+00:00", "temperature": 8.0,
        }
        async_fire_time_changed(hass, NOW + timedelta(minutes=20))
        await hass.async_block_till_done(wait_background_tasks=True)
        assert source.reserve_shadow["status"] == "primary_current"
        assert source.reserve_shadow["primary_measurement_time"] == "2030-06-05T16:30:00+00:00"
        assert diagnostics._coordinator_diagnostics(source, "current")["station_reserve_shadow"]["comparison_current"]
        assert source.last_update_success
        assert hass.states.get(current).state != "unavailable"
        assert sum(call[1].path.endswith("VQHA80.csv") for call in aioclient_mock.mock_calls) == 1
        assert await hass.config_entries.async_unload(entry.entry_id)
        calls = primary.await_count
        freezer.move_to(NOW + timedelta(minutes=30))
        async_fire_time_changed(hass, NOW + timedelta(minutes=30))
        await hass.async_block_till_done(wait_background_tasks=True)
        assert primary.await_count == calls
        assert sum(call[1].path.endswith("VQHA80.csv") for call in aioclient_mock.mock_calls) == 1


async def test_off_phase_scheduled_refresh_does_not_query_reserve(hass, monkeypatch):
    """A scheduled refresh outside the aligned window is not a reserve trigger."""
    monkeypatch.setattr(Clock, "current", NOW + timedelta(seconds=16))
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    fetch = AsyncMock(return_value=parse_aggregate(PAYLOAD))
    pending = []
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(fetch), reserve_task=pending.append,
    )
    with patch.object(DataUpdateCoordinator, "_handle_refresh_interval", new_callable=AsyncMock):
        await source._handle_refresh_interval()
    assert not pending
    assert source.reserve_shadow == {"status": "waiting"}
    fetch.assert_not_awaited()


@pytest.mark.parametrize("mode", ["disabled", "expired-before", "expired-during"])
async def test_expired_reserve_never_changes_primary(hass, monkeypatch, mode):
    """Reject work starting or finishing outside its original slot."""
    monkeypatch.setattr(Clock, "current", NOW)
    monkeypatch.setattr(coordinator_module, "datetime", Clock)

    async def delayed():
        monkeypatch.setattr(Clock, "current", NOW + timedelta(seconds=600))
        return parse_aggregate(PAYLOAD)

    fetch = AsyncMock(side_effect=delayed)
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=None if mode == "disabled" else SharedAggregate(fetch),
    )
    original = {"last_update": (NOW - timedelta(hours=5)).isoformat(), "temperature": 8}
    source.data = original
    source.last_update_success = True
    before = dict(source.reserve_shadow)
    if mode == "expired-before":
        monkeypatch.setattr(Clock, "current", NOW + timedelta(seconds=600))
    await source._async_compare_reserve(TARGET, None)
    assert source.data is original and source.last_update_success
    assert source.reserve_shadow == before
    assert fetch.await_count == (1 if mode == "expired-during" else 0)


@pytest.mark.parametrize("shadow", [
    {"status": "waiting"},
    {"status": "newer_candidate", "measurement_time": "invalid", "measured_fields": True},
    {"status": "newer_candidate", "measurement_time": "invalid", "measured_fields": 13},
    {"status": "newer_candidate", "measurement_time": "invalid", "measured_fields": 0},
])
async def test_shadow_diagnostics_omit_invalid_optional_metadata(hass, shadow):
    """Only real timestamps and bounded integer field counts reach diagnostics."""
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    source.reserve_shadow = shadow
    report = diagnostics._coordinator_diagnostics(source, "current")
    assert report["station_reserve_shadow"] == {
        "status": shadow["status"], "comparison_current": False,
    }


async def test_no_newer_aggregate_candidate_retains_primary(hass, monkeypatch):
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    fetch = AsyncMock(return_value={})
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(fetch),
    )
    previous = {"last_update": NOW.isoformat(), "temperature": 8}
    source.data = previous
    await source._async_compare_reserve(TARGET, None)
    assert source.reserve_shadow == {
        "status": "no_newer_valid_candidate",
        "target_time": "2030-06-05T16:10:00+00:00",
        "comparison_time": NOW.isoformat(),
        "primary_measurement_time": None,
    }
    assert source.data is previous
    fetch.assert_awaited_once()


@pytest.mark.parametrize("offset, expected", [
    (-6, TARGET-600), (-5, TARGET), (0, TARGET),
    (594, TARGET), (595, TARGET+600),
])
def test_latest_due_target(offset, expected):
    assert latest_due_target(NOW.timestamp() + offset) == expected


@pytest.mark.parametrize("target_shift, comparison_shift, now_shift, expected", [
    (0, 0, 0, True),
    (0, 0, 594, True),
    (0, 0, 595, False),  # new slot due without any new comparison
    (0, 0, -1, False),  # clock moved back
    (0, -600, 0, False),  # inconsistent comparison/target
    (600, 0, 0, False),  # future target
])
async def test_diagnostics_comparison_current(
    hass, monkeypatch, target_shift, comparison_shift, now_shift, expected,
):
    """Export-time freshness never advances the saved comparison or invokes a probe."""
    monkeypatch.setattr(Clock, "current", NOW + timedelta(seconds=now_shift))
    monkeypatch.setattr(diagnostics, "datetime", Clock)
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    source.reserve_shadow = {
        "status": "newer_candidate",
        "target_time": datetime.fromtimestamp(TARGET + target_shift, UTC).isoformat(),
        "comparison_time": (NOW + timedelta(seconds=comparison_shift)).isoformat(),
        "primary_measurement_time": (NOW - timedelta(hours=5)).isoformat(),
        "measurement_time": datetime.fromtimestamp(TARGET, UTC).isoformat(),
        "measured_fields": 5,
    }
    before = dict(source.reserve_shadow)
    report = diagnostics._coordinator_diagnostics(source, "current")
    assert report["station_reserve_shadow"] == {**before, "comparison_current": expected}
    assert source.reserve_shadow == before


async def test_missing_comparison_time_cannot_be_current(hass):
    source = coordinator_module.MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    source.reserve_shadow = {
        "status": "newer_candidate",
        "target_time": "2030-06-05T16:10:00+00:00",
        "comparison_time": "not-a-date",
        "primary_measurement_time": "not-a-date",
    }
    report = diagnostics._coordinator_diagnostics(source, "current")
    assert report["station_reserve_shadow"] == {
        "status": "newer_candidate",
        "target_time": "2030-06-05T16:10:00+00:00",
        "comparison_current": False,
    }
