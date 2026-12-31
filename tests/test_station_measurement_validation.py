"""The two OGD station formats must agree before entity and source selection."""

from unittest.mock import AsyncMock

import pytest
from ha_helpers import MockConfigEntry

from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.coordinator import MeteoSwissDataUpdateCoordinator
from custom_components.meteoswiss.sensor import (
    SENSOR_DESCRIPTIONS,
    MeteoSwissSensor,
    MeteoSwissWindDirectionSensor,
)
from custom_components.meteoswiss.station_reserve import SharedAggregate, parse_aggregate
from custom_components.meteoswiss.weather import MeteoSwissWeather


def _rows(source, fields):
    """Parse identical measurements through the two real CSV formats."""
    names = ";".join(fields)
    values = ";".join(fields.values())
    station = source._parse_station_csv(
        f"station_abbr;reference_timestamp;{names}\nABC;07.04.2031 08:40;{values}\n".encode()
    )
    aggregate = parse_aggregate(
        f"Station/Location;Date;{names}\nABC;203104070840;{values}\n".encode()
    )["ABC"]
    return station, source._parse_csv_row(aggregate.as_station_row())


def _sensor(source, entry, key):
    description = next(d for d in SENSOR_DESCRIPTIONS if d.key == key)
    entity = MeteoSwissWindDirectionSensor if key == "wind_direction" else MeteoSwissSensor
    return entity(source, entry, description, "Example").native_value


@pytest.mark.parametrize("direction", [0, 90, 360])
@pytest.mark.parametrize("speed", [0, 1])
async def test_calm_air_has_no_bearing_but_preserves_a_real_gust(hass, direction, speed):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    entry = MockConfigEntry(domain=DOMAIN)
    for row in _rows(source, {
        "fu3010z0": str(speed), "dkl010z0": str(direction), "fu3010z1": "4.5",
    }):
        source.data = row
        weather = MeteoSwissWeather(source, None, entry, "Example")
        expected = direction if speed else None
        assert _sensor(source, entry, "wind_direction") == weather.wind_bearing == expected
        assert _sensor(source, entry, "wind_gust") == weather.native_wind_gust_speed == 4.5


async def test_reject_before_derivation_and_entity_publication(hass):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    entry = MockConfigEntry(domain=DOMAIN)
    for row in _rows(source, {
        "tre200s0": "3", "ure200s0": "110", "fu3010z0": "-1", "rre150z0": "-2",
    }):
        source.data = row
        weather = MeteoSwissWeather(source, None, entry, "Example")
        assert _sensor(source, entry, "temperature") == weather.native_temperature == 3
        assert _sensor(source, entry, "humidity") == weather.humidity is None
        assert _sensor(source, entry, "wind_speed") == weather.native_wind_speed is None
        assert _sensor(source, entry, "precipitation") == weather.precipitation is None
        assert _sensor(source, entry, "dew_point") is None
        assert _sensor(source, entry, "apparent_temperature") is None


@pytest.mark.parametrize(("code", "key", "attribute", "cases"), [
    ("tre200s0", "temperature", "native_temperature",
     [("-70.1", None), ("-70", -70), ("65", 65), ("65.1", None)]),
    ("ure200s0", "humidity", "humidity", [("-0.1", None), ("100", 100), ("100.1", None)]),
    ("fu3010z0", "wind_speed", "native_wind_speed", [("-0.1", None), ("0.1", 0.1)]),
    ("fu3010z1", "wind_gust", "native_wind_gust_speed", [("-0.1", None), ("0.1", 0.1)]),
    ("dkl010z0", "wind_direction", "wind_bearing",
     [("-1", None), ("175.5", None), ("360.0", 360), ("361", None)]),
    ("rre150z0", "precipitation", "precipitation", [("-0.1", None), ("0.1", 0.1)]),
    ("pp0qffs0", "pressure", "native_pressure", [("-1", None), ("1013.2", 1013.2)]),
    ("sre000z0", "sunshine_duration", None, [("-1", None), ("7.1", None), ("10", 10), ("10.1", None)]),
    ("gre000z0", "global_radiation", None, [("-1", None), ("875.1", None), ("875", 875)]),
    ("htoauts0", "snow_depth", None, [("-1", None), ("12.3", None), ("12", 12)]),
    ("tde200s0", "dew_point", None, [("-91", None), ("-90", -90), ("65", 65), ("66", None)]),
    ("wcc006s0", "foehn_index", None, [("-1", None), ("1.5", None), ("2", 2), ("3", None)]),
])
async def test_station_field_contract(hass, code, key, attribute, cases):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    entry = MockConfigEntry(domain=DOMAIN)
    for raw, expected in [
        (None, None), ("", None), ("nan", None), ("inf", None), ("-inf", None),
        ("bad", None), ("0", 0), *cases,
    ]:
        # Keep an independent observation so even a missing field leaves a valid row.
        fields = {"pp0qffs0": "1000"} if key != "pressure" else {"tre200s0": "1"}
        if raw is not None:
            fields[code] = raw
        for row in _rows(source, fields):
            source.data = row
            assert row["last_update"] == "2031-04-07T08:40:00+00:00"
            assert row[key] == expected, (code, raw)
            assert _sensor(source, entry, key) == expected, (code, raw)
            if attribute:
                weather = MeteoSwissWeather(source, None, entry, "Example")
                assert getattr(weather, attribute) == expected, (code, raw)


async def test_zero_humidity_does_not_invent_a_dew_point(hass):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    for row in _rows(source, {"tre200s0": "3", "ure200s0": "0"}):
        assert row["humidity"] == 0 and row["dew_point"] is None
    for row in _rows(source, {"tre200s0": "3", "ure200s0": "110", "tde200s0": "-1"}):
        assert row["humidity"] is None and row["dew_point"] == -1


async def test_sparse_optional_fields_also_check_older_values(hass):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    row = source._parse_csv_row_with_fallback([
        {"reference_timestamp": "07.04.2031 08:40", "tre200s0": "3"},
        {"reference_timestamp": "07.04.2031 08:30", "htoauts0": "-1", "wcc006s0": "1.5"},
        {"reference_timestamp": "07.04.2031 08:20", "htoauts0": "0", "wcc006s0": "0"},
    ])
    assert row["snow_depth"] == row["foehn_index"] == 0


@pytest.mark.parametrize("mode", ["off", "compare", "aggregate", "app"])
async def test_bad_primary_temperature_does_not_hide_wind_or_block_backup(
    hass, freezer, monkeypatch, mode,
):
    freezer.move_to("2031-04-07T08:49:10Z")
    backup = parse_aggregate(
        b"Station/Location;Date;tre200s0;fu3010z0\nABC;203104070840;0;7\n"
    )
    aggregate = AsyncMock(return_value={} if mode == "app" else backup)
    app = AsyncMock(return_value=backup)
    source = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600,
        reserve=SharedAggregate(aggregate) if mode != "off" else None,
        reserve_fallback=mode in ("aggregate", "app"),
        app_reserve=SharedAggregate(app) if mode == "app" else None,
    )
    try:
        primary = source._parse_station_csv(
            b"station_abbr;reference_timestamp;tre200s0;fu3010z0\nABC;07.04.2031 08:40;-99;4\n"
        )
        assert primary["temperature"] is None and primary["wind_speed"] == 4
        assert not primary.get("station_without_temperature")
        monkeypatch.setattr(source, "_async_station_observation", AsyncMock(return_value=primary))
        await source.async_refresh()
        row = source.data
        assert row["last_update"] == "2031-04-07T08:40:00+00:00"
        if mode == "aggregate":
            assert row["observation_source"] == "ogd_aggregate"
            assert row["temperature"] == 0 and row["wind_speed"] == 7
        else:
            assert row["temperature"] is None and row["wind_speed"] == 4
        if mode == "app":
            override = row["temperature_override"]
            assert override["temperature"] == 0 and override["last_update"] == row["last_update"]
            assert override["observation_source"] == "app_station"
        assert aggregate.await_count == int(mode in ("aggregate", "app"))
        assert app.await_count == int(mode == "app")
    finally:
        await source.async_shutdown()
