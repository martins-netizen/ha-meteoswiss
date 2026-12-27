"""Station timing, measurement freshness and cache isolation."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss import cache as cache_module
from custom_components.meteoswiss import coordinator as coordinator_module
from custom_components.meteoswiss import weather_data
from custom_components.meteoswiss.cache import MeteoSwissCache
from custom_components.meteoswiss.coordinator import MeteoSwissDataUpdateCoordinator


class Clock(datetime):
    """A UTC clock isolated from the event loop and Home Assistant."""

    current = datetime(2030, 6, 5, 23, 59, 10, tzinfo=UTC)

    @classmethod
    def now(cls, tz=None):
        return cls.current.astimezone(tz)


@pytest.fixture
def station(hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch):
    """Use a private cache with a controllable clock and no network."""
    cache = MeteoSwissCache(default_ttl=600)
    monkeypatch.setattr(Clock, "current", Clock.current)
    timer = SimpleNamespace(monotonic=lambda: Clock.current.timestamp())
    monkeypatch.setattr(cache_module, "time", timer)
    monkeypatch.setattr(coordinator_module, "datetime", Clock)
    monkeypatch.setattr(weather_data, "datetime", Clock)
    monkeypatch.setattr(coordinator_module, "get_current_weather_cache", lambda: cache)
    cls = MeteoSwissDataUpdateCoordinator
    url = AsyncMock(return_value="https://example.invalid/measurements.csv")
    download = AsyncMock()
    monkeypatch.setattr(cls, "_async_get_station_data_url", url)
    monkeypatch.setattr(cls, "_async_download_and_parse_csv", download)
    return cache, download


@pytest.mark.parametrize("duration", [0.25, 0.90, 2.5])
async def test_scheduled_poll_does_not_skip_a_window(hass, station, duration):
    """Repeated response times must not double the station polling period."""
    cache, download = station
    coordinator = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    start = Clock.current
    cache.set("other", "unrelated")

    async def fetch(_url):
        stamp = Clock.current - timedelta(minutes=9, seconds=10)
        Clock.current += timedelta(seconds=duration)
        return {"last_update": stamp.isoformat()}

    download.side_effect = fetch
    first = await coordinator._async_update_data()
    assert Clock.current + coordinator.update_interval == start + timedelta(minutes=10)
    Clock.current = start + timedelta(minutes=9)
    assert await coordinator._async_update_data() == first
    assert download.await_count == 1

    # Simulate the HA timer firing a fraction of a second early across midnight.
    Clock.current = start + timedelta(seconds=599.75)
    assert cache.get("other") == "unrelated"
    second = await coordinator._async_update_data()
    assert second != first
    assert download.await_count == 2
    assert Clock.current + coordinator.update_interval == start + timedelta(minutes=20)


@pytest.mark.parametrize(("duration", "wait"), [(2, 9), (11, 10), (13, 10)])
async def test_setup_download_crosses_window(hass, station, duration, wait):
    """A request made before minute nine cannot mask the next poll."""
    cache, download = station
    coordinator = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    Clock.current -= timedelta(seconds=11)

    async def fetch(_url):
        Clock.current += timedelta(seconds=duration)
        return {"last_update": Clock.current.isoformat()}

    download.side_effect = fetch
    await coordinator._async_update_data()
    assert cache.get("station:abc") is None
    assert coordinator.update_interval == timedelta(seconds=wait)
    Clock.current += coordinator.update_interval
    await coordinator._async_update_data()
    assert download.await_count == 2
    assert Clock.current + coordinator.update_interval == datetime(2030, 6, 6, 0, 9, 10, tzinfo=UTC)


async def test_clock_rollback_realigns_the_next_poll(hass, station):
    """A clock correction must not add an hour to the polling interval."""
    _, download = station
    coordinator = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)

    async def fetch(_url):
        Clock.current -= timedelta(hours=1)
        return {"last_update": Clock.current.isoformat()}

    download.side_effect = fetch
    await coordinator._async_update_data()
    assert coordinator.update_interval == timedelta(minutes=10)
    Clock.current += timedelta(minutes=10)
    download.side_effect = None
    download.return_value = {"last_update": Clock.current.isoformat()}
    await coordinator._async_update_data()
    assert download.await_count == 2


@pytest.mark.parametrize("interval", [600, 900, 1200])
async def test_stale_download_keeps_next_poll_and_source_time(hass, station, interval):
    """Reject old rows, preserve a longer custom cadence and never cache errors."""
    cache, download = station
    coordinator = MeteoSwissDataUpdateCoordinator(hass, "ABC", interval)
    Clock.current += timedelta(seconds=47)
    download.return_value = {"last_update": (Clock.current - timedelta(hours=2)).isoformat()}
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert cache.get("station:abc") is None
    expected = 553 if interval == 600 else interval
    assert coordinator.update_interval == timedelta(seconds=expected)


async def test_unpublished_measurement_is_not_retimestamped(hass, station):
    """Successful polls can return the same measurement twice."""
    _, download = station
    coordinator = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    stamp = (Clock.current - timedelta(minutes=12)).isoformat()
    download.return_value = {"last_update": stamp}
    await coordinator._async_update_data()
    Clock.current += timedelta(minutes=10)
    assert (await coordinator._async_update_data())["last_update"] == stamp
    assert download.await_count == 2


async def test_slow_download_preserves_newer_station_cache(hass, station):
    """A previous window must not evict a second entry's newer observation."""
    cache, download = station
    first = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    second = MeteoSwissDataUpdateCoordinator(hass, "ABC", 600)
    Clock.current -= timedelta(seconds=11)
    previous = {"last_update": (Clock.current - timedelta(minutes=10)).isoformat()}
    current = {"last_update": Clock.current.isoformat()}

    async def fetch(_url):
        Clock.current += timedelta(seconds=11)
        download.side_effect = None
        download.return_value = current
        assert await second._async_update_data() == current
        Clock.current += timedelta(seconds=1)
        return previous

    download.side_effect = fetch
    assert await first._async_update_data() == previous
    assert cache.get("station:abc") == current
    assert await first._async_update_data() == current
    assert download.await_count == 2
