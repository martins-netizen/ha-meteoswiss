"""Regular source choice when a station reports wind ahead of temperature."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from custom_components.meteoswiss.coordinator import MeteoSwissDataUpdateCoordinator
from custom_components.meteoswiss.station_reserve import AggregateReading, SharedAggregate

TARGET = datetime(2031, 4, 7, 8, 40, tzinfo=UTC)
NOW = TARGET + timedelta(minutes=9, seconds=10)
STEP = timedelta(minutes=10)


def reading(when, temperature):
    return {"ABC": AggregateReading(int(when.timestamp()), (("tre200s0", temperature),))}


@pytest.fixture
async def sources(hass, freezer, monkeypatch):
    freezer.move_to(NOW)
    aggregate = AsyncMock(return_value={})
    app = AsyncMock(return_value=reading(TARGET, 0.0))
    coordinator = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(aggregate), reserve_fallback=True,
        app_reserve=SharedAggregate(app),
    )
    primary = AsyncMock(return_value=coordinator._parse_station_csv(
        b"station_abbr;reference_timestamp;tre200s0;fu3010z0\n"
        b"ABC;07.04.2031 08:30;3.2;5\n"
        b"ABC;07.04.2031 08:40;;11\n"
    ))
    monkeypatch.setattr(coordinator, "_async_station_observation", primary)
    yield coordinator, primary, aggregate, app
    await coordinator.async_shutdown()


async def test_equal_time_aggregate_supplies_whole_row_and_survives_manual_refresh(sources):
    coordinator, primary, aggregate, app = sources
    aggregate.return_value = reading(TARGET, 0.0)
    await coordinator.async_refresh()
    row = coordinator.data
    assert row["last_update"] == TARGET.isoformat()
    assert row["observation_source"] == "ogd_aggregate"
    assert row["temperature"] == 0.0 and row["wind_speed"] is None
    await coordinator.async_refresh()
    assert coordinator.data == row
    primary.return_value["temperature"] = 1.5
    await coordinator.async_refresh()
    assert coordinator.data["observation_source"] == "ogd_station"
    assert coordinator.data["temperature"] == 1.5
    aggregate.assert_awaited_once()
    app.assert_not_awaited()


@pytest.mark.parametrize("older", [True, False])
async def test_newer_app_temperature_keeps_latest_station_wind(sources, older):
    coordinator, _, aggregate, app = sources
    if older:
        aggregate.return_value = reading(TARGET - STEP, 4.1)
    await coordinator.async_refresh()
    row = coordinator.data
    assert row["observation_source"] == "ogd_station"
    assert row["wind_speed"] == 11 and row["temperature"] is None
    assert row["temperature_override"]["temperature"] == 0.0
    assert row["temperature_override"]["observation_source"] == "app_station"
    assert row["temperature_override"]["last_update"] == row["last_update"] == TARGET.isoformat()
    await coordinator.async_refresh()
    assert coordinator.data == row
    aggregate.assert_awaited_once()
    app.assert_awaited_once()


async def test_aggregate_can_complete_previous_wind_only_observation(sources, freezer):
    coordinator, _, aggregate, app = sources
    app.return_value = {}
    await coordinator.async_refresh()
    assert coordinator.data["temperature"] is None
    freezer.move_to(NOW + STEP)
    aggregate.return_value = reading(TARGET, 2.5)
    await coordinator._handle_refresh_interval()
    assert coordinator.data["observation_source"] == "ogd_aggregate"
    assert coordinator.data["temperature"] == 2.5
    assert coordinator.data["last_update"] == TARGET.isoformat()


async def test_no_temperature_capability_does_not_trigger_backup(sources):
    coordinator, primary, aggregate, app = sources
    primary.return_value = coordinator._parse_station_csv(
        b"station_abbr;reference_timestamp;rre150z0\n"
        b"ABC;07.04.2031 08:40;0\n"
    )
    await coordinator.async_refresh()
    assert coordinator.data["precipitation"] == 0
    aggregate.assert_not_awaited()
    app.assert_not_awaited()
