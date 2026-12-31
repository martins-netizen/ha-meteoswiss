"""Exercise station-only timers, independent source clocks and HA cancellation."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from ha_helpers import async_fire_time_changed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss import coordinator, station_recheck
from custom_components.meteoswiss.cache import MeteoSwissCache
from custom_components.meteoswiss.diagnostics import _coordinator_diagnostics
from custom_components.meteoswiss.station_reserve import AggregateReading, SharedAggregate

T = datetime(2032, 1, 8, 23, 50, tzinfo=UTC)
POLL = T + timedelta(seconds=550)
OLD = T - timedelta(minutes=10)
HEADER = b"station_abbr;reference_timestamp;tre200s0;fu3010z0\n"
URL = "https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn/abc/ogd-smn_abc_t_now.csv"


def csv_at(when=T, temp="0"):
    return HEADER + f"ABC;{when:%d.%m.%Y %H:%M};{temp};23\n".encode()


def station_row(when=OLD, temp=2.0):
    return {"last_update": when.isoformat(), "temperature": temp}


def reserve(when=T):
    return {"ABC": AggregateReading(int(when.timestamp()), (("tre200s0", 4.2),))}


@pytest.fixture
async def setup_station(hass, freezer, monkeypatch):
    freezer.move_to(POLL)
    cache = MeteoSwissCache()
    monkeypatch.setattr(station_recheck, "get_current_weather_cache", lambda: cache)
    monkeypatch.setattr(coordinator, "get_current_weather_cache", lambda: cache)
    fetch = AsyncMock(return_value=csv_at())
    monkeypatch.setattr(station_recheck, "async_get_bytes", fetch)
    aggregate = AsyncMock(return_value={})
    app = AsyncMock(return_value={})
    stations = []

    def make(*, code="abc", live=True, interval=600, use_app=True, session=True):
        source = coordinator.MeteoSwissDataUpdateCoordinator(
            hass, code, interval, session=object() if session else None,
            reserve=SharedAggregate(aggregate), reserve_fallback=live,
            app_reserve=SharedAggregate(app) if use_app else None,
        )
        primary = AsyncMock(return_value=station_row())
        monkeypatch.setattr(source, "_async_station_observation", primary)
        updates = []
        cancel = source.async_add_listener(lambda: updates.append(source.data))
        # A real HA timer removes this handle before entering the interval callback.
        source._async_unsub_refresh()
        stations.append(source)
        return source, primary, updates, cancel

    async def advance(seconds):
        when = POLL + timedelta(seconds=seconds)
        freezer.move_to(when)
        async_fire_time_changed(hass, when)
        await hass.async_block_till_done(wait_background_tasks=True)

    yield SimpleNamespace(make=make, advance=advance, cache=cache, fetch=fetch,
                          aggregate=aggregate, app=app)
    for source in stations:
        await source.async_shutdown()


@pytest.mark.parametrize("backup", ["aggregate", "app", "none"])
async def test_first_check_recovers_exact_station_at_midnight(setup_station, backup):
    ctx = setup_station
    source, primary, updates, _ = ctx.make(use_app=backup != "aggregate")
    if backup != "none":
        getattr(ctx, backup).return_value = reserve()
    await source._handle_refresh_interval()
    original_timer = source._unsub_refresh
    await ctx.advance(180)
    assert source._unsub_refresh is original_timer
    assert source.data["temperature"] == 0.0
    assert source.data["wind_speed"] == 23.0
    assert source.data["last_update"] == T.isoformat()
    assert source.data["observation_source"] == "ogd_station"
    assert "temperature_override" not in source.data
    assert len(updates) == 2
    raw = ctx.cache.get("station:abc:exact")
    assert raw["temperature"] == 0 and "observation_source" not in raw
    assert ctx.cache.get("station:abc") is None
    await ctx.advance(360)
    ctx.fetch.assert_awaited_once()
    assert ctx.fetch.await_args.args[1] == URL
    assert ctx.fetch.await_args.kwargs == {"host": "data.geo.admin.ch", "max_bytes": 16*1024*1024}
    ctx.aggregate.assert_awaited_once()
    assert ctx.app.await_count == (backup != "aggregate")
    assert _coordinator_diagnostics(source, "station")["station_rechecks"] == {
        "requests": 1, "shared": 0, "failed": 0, "caught_up": 1,
        "updated": 1, "newer_temperature": int(backup == "none"),
    }
    primary.return_value = station_row(T + timedelta(minutes=10))
    await ctx.advance(600)
    assert primary.await_count == 2
    assert source.data["temperature"] == 2.0
    await ctx.advance(780)
    ctx.fetch.assert_awaited_once()


@pytest.mark.parametrize("failure", [
    TimeoutError(), ValueError("invalid"), UpdateFailed("failed"),
    HEADER, csv_at().replace(b"ABC", b"DEF"), csv_at(T + timedelta(minutes=20)),
    csv_at(OLD - timedelta(minutes=60)), csv_at(T - timedelta(minutes=1)),
    HEADER + b"ABC;2032-01-08T23:50:00.500Z;0;23\n", HEADER + b"ABC;08.01.2032 23:50;-99;\n",
    HEADER + b"ABC;invalid;0;23\n",
])
async def test_failed_first_check_does_not_invalidate_backup(setup_station, failure):
    ctx = setup_station
    ctx.fetch.side_effect = [failure, csv_at()]
    ctx.aggregate.return_value = reserve()
    source, _, updates, _ = ctx.make()
    await source._handle_refresh_interval()
    original = source.data
    expiry = source._cancel_expiry
    await ctx.advance(180)
    assert source.data is original and source._cancel_expiry is expiry
    assert source.last_update_success and len(updates) == 1
    assert source.station_rechecks.summary()["failed"] == 1
    await ctx.advance(360)
    assert source.data["observation_source"] == "ogd_station"
    assert ctx.fetch.await_count == 2
    ctx.aggregate.assert_awaited_once()
    ctx.app.assert_not_awaited()


@pytest.mark.parametrize("first", [
    csv_at(OLD), csv_at(T, ""), csv_at(T, "-99"), csv_at(OLD-timedelta(minutes=10)),
])
async def test_aggregate_survives_incomplete_or_older_station(setup_station, first):
    ctx = setup_station
    ctx.aggregate.return_value = reserve()
    ctx.fetch.side_effect = [first, csv_at()]
    source, _, updates, _ = ctx.make(use_app=False)
    await source._handle_refresh_interval()
    original = source.data
    expiry = source._cancel_expiry
    await ctx.advance(180)
    # A valid wind measurement makes the row partial, not a failed request.
    assert source.data is original and source._cancel_expiry is expiry
    assert source.last_update_success and len(updates) == 1
    assert source.station_rechecks.summary()["failed"] == 0
    assert source.data["observation_source"] == "ogd_aggregate"
    assert source.data["temperature"] == 4.2
    await ctx.advance(360)
    assert ctx.fetch.await_count == 2
    ctx.aggregate.assert_awaited_once()
    ctx.app.assert_not_awaited()
    assert source.data["observation_source"] == "ogd_station"
    assert source.station_rechecks.summary()["newer_temperature"] == 0


async def test_two_entries_share_success_or_failure_and_stop_after_two(setup_station):
    ctx = setup_station
    ctx.fetch.side_effect = [TimeoutError(), csv_at(OLD)]
    a, _, _, _ = ctx.make()
    b, _, _, _ = ctx.make()
    await asyncio.gather(a._handle_refresh_interval(), b._handle_refresh_interval())
    await ctx.advance(180)
    await ctx.advance(360)
    await ctx.advance(510)
    assert ctx.fetch.await_count == 2
    assert sum(c.station_rechecks.summary()["shared"] for c in (a, b)) == 2
    for station in (a, b):
        assert station.data["temperature"] == 2.0
        assert station.station_rechecks.summary()["failed"] == 1
        assert station.station_rechecks.summary()["updated"] == 0


@pytest.mark.parametrize("reason", [
    "disabled", "no-listeners", "shutdown", "circuit", "manual", "off",
    "nonstandard", "unaligned", "skip", "recovered", "bad-id", "no-session",
])
async def test_no_unrequested_or_late_io(setup_station, freezer, reason):
    ctx = setup_station
    source, primary, _, cancel = ctx.make(
        code="../" if reason == "bad-id" else "abc",
        session=reason != "no-session", live=reason != "off",
        interval=1200 if reason == "nonstandard" else 600,
    )
    if reason == "unaligned":
        freezer.move_to(POLL + timedelta(seconds=30))
    if reason == "manual":
        await source.async_refresh()
    else:
        await source._handle_refresh_interval()
    if reason == "disabled":
        source.config_entry = SimpleNamespace(pref_disable_polling=True)
    elif reason == "no-listeners":
        cancel()
    elif reason == "shutdown":
        await source.async_shutdown()
    elif reason == "circuit":
        source._circuit_open_until = POLL + timedelta(minutes=8)
    elif reason == "recovered":
        primary.return_value = station_row(T)
        await source.async_refresh()
    if reason != "skip":
        await ctx.advance(180)
        await ctx.advance(360)
    await ctx.advance(430)
    ctx.fetch.assert_not_awaited()


async def test_unload_during_request_discards_result(setup_station):
    ctx = setup_station
    source, _, updates, _ = ctx.make()

    async def pending(*args, **kwargs):
        await source.async_shutdown()
        return csv_at()

    ctx.fetch.side_effect = pending
    await source._handle_refresh_interval()
    await ctx.advance(180)
    await ctx.advance(360)
    assert len(updates) == 1
    assert source.data["last_update"] == OLD.isoformat()
    ctx.fetch.assert_awaited_once()


async def test_zero_and_slow_primary_with_one_remaining_deadline(setup_station, freezer):
    ctx = setup_station
    source, primary, _, _ = ctx.make()

    async def slow(*args):
        freezer.move_to(POLL + timedelta(seconds=200))
        return station_row(T, None)

    primary.side_effect = slow
    await source._handle_refresh_interval()
    assert len(source.station_rechecks._cancel) == 1
    await ctx.advance(360)
    assert source.data["temperature"] == 0
    ctx.fetch.assert_awaited_once()


async def test_recover_absent_station_without_waiting_for_regular_poll(setup_station):
    ctx = setup_station
    source, primary, _, _ = ctx.make()
    primary.side_effect = UpdateFailed("missing")
    await source._handle_refresh_interval()
    assert not source.last_update_success
    await ctx.advance(180)
    assert source.last_update_success and source.last_exception is None
    assert source.data["temperature"] == 0.0
    assert source.station_rechecks.summary()["newer_temperature"] == 1


async def test_resume_after_circuit_pause_at_second_deadline(setup_station):
    ctx = setup_station
    source, primary, _, _ = ctx.make(use_app=False)
    source._consecutive_failures = 5
    source._circuit_open_until = POLL + timedelta(minutes=5)
    primary.side_effect = UpdateFailed("paused")
    await source._handle_refresh_interval()
    await ctx.advance(180)
    ctx.fetch.assert_not_awaited()
    await ctx.advance(360)
    ctx.fetch.assert_awaited_once()
    assert source.data["last_update"] == T.isoformat()
    assert source._consecutive_failures == 0 and source._circuit_open_until is None


@pytest.mark.parametrize("confirmed", [False, True])
async def test_recovery_uses_same_timestamp_only_if_confirmed(setup_station, confirmed):
    ctx = setup_station
    source, primary, _, _ = ctx.make(use_app=False)
    source.data = {**station_row(), "observation_source": "ogd_station"}
    primary.side_effect = UpdateFailed("missing")
    ctx.fetch.side_effect = [csv_at(OLD, "2" if confirmed else ""), csv_at()]
    await source._handle_refresh_interval()
    assert not source.last_update_success
    await ctx.advance(180)
    assert source.last_update_success is confirmed
    assert source.data["temperature"] == 2 and source.data["last_update"] == OLD.isoformat()
    await ctx.advance(360)
    assert source.last_update_success and source.data["last_update"] == T.isoformat()


async def test_newer_cached_row_and_later_slot_win(setup_station, hass):
    ctx = setup_station
    source, primary, _, _ = ctx.make()
    primary.return_value = station_row(OLD - timedelta(minutes=10))
    await source._handle_refresh_interval()
    ctx.fetch.return_value = csv_at(OLD)
    cached = station_row(T)
    ctx.cache.set("station:abc:exact", cached, ttl=590)
    await ctx.advance(180)
    assert ctx.cache.get("station:abc:exact") is cached
    assert source.data["last_update"] == OLD.isoformat()
    assert source.station_rechecks.summary()["caught_up"] == 0
    # If another entry has moved to a later slot, the old callback is inert.
    hass.data["meteoswiss"]["station_rechecks"]["abc"].due += 600
    await ctx.advance(360)
    ctx.fetch.assert_awaited_once()
