"""Check freshness, source precedence and expiry across actual coordinator refreshes."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from ha_helpers import async_fire_time_changed
import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss.app_temperature import app_row
from custom_components.meteoswiss.coordinator import MeteoSwissDataUpdateCoordinator
from custom_components.meteoswiss.station_reserve import (
    AggregateReading,
    SharedAggregate,
    parse_app_temperatures,
)

T = datetime(2030, 3, 2, 16, 20, tzinfo=UTC)
NOW = T + timedelta(minutes=9, seconds=10)
STEP = timedelta(minutes=10)


def reading(stamp, value):
    return {"ABC": AggregateReading(int(stamp.timestamp()), (("tre200s0", value),))}


@pytest.fixture
async def sources(hass, freezer, monkeypatch):
    freezer.move_to(NOW)
    aggregate = AsyncMock(return_value=reading(T - STEP, 7.1))
    app = AsyncMock(return_value=reading(T, 7.2))
    station = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(aggregate), reserve_fallback=True,
        app_reserve=SharedAggregate(app),
    )
    primary = AsyncMock(side_effect=UpdateFailed("offline"))
    monkeypatch.setattr(station, "_async_station_observation", primary)
    yield station, primary, aggregate, app
    await station.async_shutdown()


def test_reject_excessively_nested_app_json():
    """A parser depth error must be handled as an unusable App response."""
    with (
        patch("custom_components.meteoswiss.station_reserve.json.loads", side_effect=RecursionError),
        pytest.raises(ValueError, match="App JSON nesting too deep"),
    ):
        parse_app_temperatures(b"{}")


def test_reject_incomplete_or_nonfinite_temperature():
    t = int(T.timestamp())
    for pairs in ((), (("tre200s0", -100),), (("tre200s0", float("nan")),)):
        assert not app_row(AggregateReading(t, pairs), t, t+550, 0)
    assert not app_row(AggregateReading(t, (("tre200s0", 5),)), t, t+1800, 0)
    assert parse_app_temperatures(
        b'{"data":{"ABC":{"smnTime":1900000000000000000000,"temperature":9}}}'
    ) == {}


async def test_manual_refresh_and_expiry_of_independent_sources(hass, sources, freezer):
    station, _, aggregate, app = sources
    await station.async_refresh()
    assert station.data["temperature_override"]["temperature"] == 7.2
    freezer.move_to(NOW + STEP)
    await station.async_refresh()
    aggregate.assert_awaited_once()
    app.assert_awaited_once()
    assert station.data["temperature_override"]["temperature"] == 7.2
    freezer.move_to(T + STEP * 2)
    async_fire_time_changed(hass, T + STEP * 2)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert station.last_update_success
    assert station.data["temperature"] == 7.2
    assert station.data["observation_source"] == "app_station"
    freezer.move_to(T + STEP * 3)
    async_fire_time_changed(hass, T + STEP * 3)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert not station.last_update_success
    assert station._cancel_expiry is None
    with pytest.raises(UpdateFailed):
        await station._async_update_data()


async def test_equal_times_prefer_ogd_and_no_extra_app_calls(sources, freezer):
    station, primary, aggregate, app = sources
    await station.async_refresh()
    freezer.move_to(NOW + STEP)
    aggregate.return_value = reading(T, 7.0)
    app.return_value = reading(T, 9.1)
    await station._handle_refresh_interval()
    assert station.data["observation_source"] == "ogd_aggregate"
    assert station.data["temperature"] == 7.0
    assert "temperature_override" not in station.data
    freezer.move_to(NOW + STEP * 2)
    primary.side_effect = None
    primary.return_value = {"last_update": (T + STEP * 2).isoformat(), "temperature": 0.0}
    await station._handle_refresh_interval()
    assert station.data["observation_source"] == "ogd_station"
    assert station.data["temperature"] == 0.0
    assert aggregate.await_count == app.await_count == 2


async def test_late_completion_does_not_hide_valid_ogd(sources, freezer):
    station, _, _, app = sources

    async def slow():
        freezer.move_to(NOW + STEP)
        return reading(T, 7.9)

    app.side_effect = slow
    await station.async_refresh()
    assert station.data["observation_source"] == "ogd_aggregate"
    assert "temperature_override" not in station.data


async def test_app_only_can_recover_to_aggregate_at_same_time(sources, freezer):
    station, _, aggregate, app = sources
    aggregate.return_value = {}
    await station.async_refresh()
    assert station.data["observation_source"] == "app_station"
    freezer.move_to(NOW + STEP)
    aggregate.return_value = reading(T, 7.0)
    app.side_effect = TimeoutError
    await station._handle_refresh_interval()
    assert station.data["observation_source"] == "ogd_aggregate"
    assert station.data["temperature"] == 7.0
    assert "temperature_override" not in station.data


async def test_unexpired_app_survives_wind_only_recovery(sources, freezer):
    station, primary, _, app = sources
    await station.async_refresh()
    primary.side_effect = None
    for when in (T, T + STEP):
        freezer.move_to(when + STEP)
        primary.return_value = {"last_update": when.isoformat(), "wind_speed": 12}
        await station.async_refresh()
        assert station.data["temperature_override"]["last_update"] == T.isoformat()
        assert station.data["wind_speed"] == 12
        assert station.data["last_update"] == when.isoformat()
    app.assert_awaited_once()


async def test_station_and_app_expire_at_the_same_instant(hass, sources, freezer):
    """An hour-old station row cannot replace a simultaneously expired App value."""
    station, primary, aggregate, app = sources
    primary.side_effect = None
    primary.return_value = {"last_update": (T - STEP * 3).isoformat(), "temperature": 6.0}
    aggregate.return_value = {}
    await station.async_refresh()
    assert station.data["observation_source"] == "ogd_station"
    assert station.data["temperature_override"]["temperature"] == 7.2

    deadline = T + STEP * 3
    freezer.move_to(deadline)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert not station.last_update_success
    assert station._cancel_expiry is None
    aggregate.assert_awaited_once()
    app.assert_awaited_once()


async def test_delayed_expiry_invalidates_both_sources(hass, sources, freezer):
    """A late timer must not restore either expired measurement."""
    station, _, aggregate, app = sources
    await station.async_refresh()
    assert station.data["observation_source"] == "ogd_aggregate"
    assert station.data["temperature_override"]["observation_source"] == "app_station"

    # Process the aggregate deadline only when the newer App reading also expires.
    deadline = T + STEP * 3
    freezer.move_to(deadline)
    async_fire_time_changed(hass, deadline)
    await hass.async_block_till_done(wait_background_tasks=True)

    assert not station.last_update_success
    assert station._cancel_expiry is None
    aggregate.assert_awaited_once()
    app.assert_awaited_once()
