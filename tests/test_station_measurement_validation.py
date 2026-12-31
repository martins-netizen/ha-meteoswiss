"""The two OGD station formats must agree before entity and source selection."""

import csv
from unittest.mock import AsyncMock

import pytest
from ha_helpers import MockConfigEntry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.json import json_dumps
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util.json import json_loads

from custom_components.meteoswiss import coordinator as coordinator_module
from custom_components.meteoswiss.cache import MeteoSwissCache
from custom_components.meteoswiss.const import DOMAIN
from custom_components.meteoswiss.coordinator import MeteoSwissDataUpdateCoordinator
from custom_components.meteoswiss.sensor import (
    SENSOR_DESCRIPTIONS,
    MeteoSwissSensor,
    MeteoSwissWindDirectionSensor,
)
from custom_components.meteoswiss.station_reserve import (
    SharedAggregate,
    parse_aggregate,
    parse_app_temperatures,
)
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


@pytest.mark.parametrize("gust", ["6_2", "1_0.5"])
async def test_station_numbers_are_not_python_literals(hass, gust):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    for row in _rows(source, {"fu3010z1": gust, "tre200s0": "0"}):
        assert row["wind_gust"] is None
        assert row["temperature"] == 0


@pytest.mark.parametrize(("columns", "values"), [
    ("fu3010z1;fu3010z1", "62;0"),
    ("fu3010z1;ure200s0", "62"),
    ("fu3010z1", "62;0"),
])
async def test_misaligned_measurements_cannot_be_used(hass, columns, values):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    station = (f"station_abbr;reference_timestamp;{columns}\n"
               f"ABC;07.04.2031 08:40;{values}\n").encode()
    combined = (f"Station/Location;Date;{columns}\nABC;203104070840;{values}\n").encode()
    with pytest.raises(UpdateFailed) as failure:
        source._parse_station_csv(station)
    assert failure.value.translation_key == "station_data_unreadable"
    if columns == "fu3010z1;fu3010z1":
        with pytest.raises(ValueError):
            parse_aggregate(combined)
    else:
        assert "ABC" not in parse_aggregate(combined)


@pytest.mark.parametrize("second", ["0", "62", "62.0"])
async def test_duplicates_cannot_erase_a_gust(hass, second):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    station = (
        "station_abbr;reference_timestamp;fu3010z1;ure200s0\n"
        "ABC;07.04.2031 08:40;62;\n"
        f"ABC;07.04.2031 08:40;{second};\n"
    ).encode()
    combined = parse_aggregate((
        "Station/Location;Date;fu3010z1;ure200s0\nABC;203104070840;62;\n"
        f"ABC;203104070840;{second};\n"
    ).encode())
    if second == "0":
        with pytest.raises(UpdateFailed):
            source._parse_station_csv(station)
        assert "ABC" not in combined
    else:
        row = source._parse_station_csv(station)
        assert row["wind_gust"] == dict(combined["ABC"].values)["fu3010z1"] == 62
        assert row["humidity"] is None


@pytest.mark.parametrize("bad_time", [
    "invalid", "0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00",
])
async def test_only_candidates_can_conflict_and_newest_slot_is_utc(hass, bad_time):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    body = (
        b"station_abbr;reference_timestamp;fu3010z1\n"
        b"ABC;" + bad_time.encode() + b";8\nABC;07.04.2031 07:40;1\nABC;07.04.2031 07:40;2\n"
        b"ABC;07.04.2031 08:00;4\nABC;07.04.2031 08:10;5\n"
        b"ABC;07.04.2031 08:20;9\nABC;07.04.2031 08:30;0\nABC;07.04.2031 08:40;62\n"
    )
    assert source._parse_station_csv(body)["wind_gust"] == 62
    with pytest.raises(UpdateFailed):
        source._parse_station_csv(body + b"ABC;2031-04-07T10:40:00+02:00;0\n")


@pytest.mark.parametrize(("sample", "keep_wind"), [
    ("tre200s0;fu3010z1;fu3010z1\nABC;07.04.2031 08:40;3;62;0", False),
    ('fu3010z0;tre200s0\nABC;07.04.2031 08:40;4;"0', False),
    ('fu3010z0;tre200s0\nABC;07.04.2031 08:40;4;"6"2', False),
    ('ure200s0;tre200s0;fu3010z0\nABC;07.04.2031 08:30;"65;3;4\nABC;07.04.2031 08:40;70";6;7', False),
    ("fu3010z0;tre200s0\nABC;07.04.2031 08:40;4;65.00000000000000001", True),
    ("fu3010z0;tre200s0\nABC;07.04.2031 08:40;4;-1e-999", True),
])
async def test_ambiguous_primary_uses_enabled_ogd_backup(
    hass, freezer, monkeypatch, aioclient_mock, sample, keep_wind,
):
    freezer.move_to("2031-04-07T08:49:10Z")
    backup = parse_aggregate(
        b"Station/Location;Date;tre200s0;ure200s0;fu3010z1\nABC;203104070840;0;80;62\n"
    )
    aggregate = AsyncMock(return_value=backup)
    cache = MeteoSwissCache()
    monkeypatch.setattr(coordinator_module, "get_current_weather_cache", lambda: cache)
    source = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, async_get_clientsession(hass),
        reserve=SharedAggregate(aggregate), reserve_fallback=True,
    )
    url = "https://data.geo.admin.ch/abc.csv"
    monkeypatch.setattr(source, "_async_get_station_data_url", AsyncMock(return_value=url))
    body = f"station_abbr;reference_timestamp;{sample}\n".encode()
    aioclient_mock.get(url, content=body)
    try:
        await source.async_refresh()
        assert source.last_update_success
        assert source.data["observation_source"] == "ogd_aggregate"
        assert source.data["last_update"] == "2031-04-07T08:40:00+00:00"
        assert source.data["temperature"] == 0
        assert source.data["wind_gust"] == 62
        assert source.data["dew_point"] is None
        cached = cache.get("station:abc:exact")
        if keep_wind:
            assert cached["temperature"] is None
            assert cached["wind_speed"] == 4
        else:
            assert cached is None
        aggregate.assert_awaited_once()
        assert len(aioclient_mock.mock_calls) == 1
    finally:
        await source.async_shutdown()


@pytest.mark.parametrize("raw", ['"0', '"6"2'])
async def test_malformed_quotes_cannot_create_observations(hass, raw):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    with pytest.raises(csv.Error):
        source._parse_station_csv(
            f"station_abbr;reference_timestamp;fu3010z1\nABC;07.04.2031 08:40;{raw}\n".encode()
        )
    with pytest.raises(csv.Error):
        parse_aggregate(f"Station/Location;Date;fu3010z1\nABC;203104070840;{raw}\n".encode())
    for row in _rows(source, {"fu3010z1": '"62.0"'}):
        assert row["wind_gust"] == 62


@pytest.mark.parametrize(("code", "key", "raw"), [
    ("ure200s0", "humidity", "100.00000000000000001"),
    ("fu3010z1", "wind_gust", "-1e-999"),
    ("fu3010z1", "wind_gust", "1e-999"),
    ("fu3010z1", "wind_gust", "1e999"),
    ("sre000z0", "sunshine_duration", "1.00000000000000001"),
    ("gre000z0", "global_radiation", "1e999"),
    ("gre000z0", "global_radiation", "1e25"),
    ("htoauts0", "snow_depth", "9007199254740993"),
    ("tre200s0", "temperature", "65.00000000000000001"),
    ("tre200s0", "temperature", "-70.00000000000000001"),
    ("ure200s0", "humidity", "1e999999999999999999999"),
    ("fu3010z1", "wind_gust", "６２"),
    ("fu3010z1", "wind_gust", '6"2'),
])
async def test_invalid_before_float_conversion(hass, code, key, raw):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    fields = {"tre200s0": "3", "fu3010z0": "0", code: raw}
    for row in _rows(source, fields):
        assert row[key] is None and row["wind_speed"] == 0
        assert row["dew_point"] is None


@pytest.mark.parametrize("raw", [
    "65.00000000000000001", "-70.00000000000000001", "-1e-999",
    "1e999999999999999999999", "false", '"0"',
])
def test_app_temperature_obeys_same_numeric_bounds(raw):
    body = (
        '{"data":{"ABC":{"smnTime":1800000000000,"temperature":' + raw + '},'
        '"DEF":{"smnTime":1800000000000,"temperature":0}}}'
    )
    result = parse_app_temperatures(body.encode())
    assert list(result) == ["DEF"]
    assert dict(result["DEF"].values) == {"tre200s0": 0}


async def test_integer_fields_survive_ha_json(hass):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    limit = 2**53 - 1
    for row in _rows(source, {
        "gre000z0": str(limit), "htoauts0": str(limit + 1), "tre200s0": "0",
    }):
        restored = json_loads(json_dumps(row))
        assert restored["global_radiation"] == limit
        assert restored["snow_depth"] is None
        assert restored["temperature"] == 0


@pytest.mark.parametrize("compare", [False, True])
@pytest.mark.parametrize("latest", ["-99;;", "-99;-1;1.5", "nan;;9"])
async def test_old_optional_readings_cannot_validate_an_invalid_slot(hass, compare, latest):
    station = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(AsyncMock()) if compare else None,
    )
    body = (
        "station_abbr;reference_timestamp;tre200s0;htoauts0;wcc006s0\n"
        "ABC;07.04.2031 06:00;5;25;2\n"
        "ABC;07.04.2031 08:40;"
    )
    with pytest.raises(UpdateFailed) as error:
        station._parse_station_csv(f"{body}{latest}\n".encode())
    assert error.value.translation_key == "station_invalid_observations"


@pytest.mark.parametrize("compare", [False, True])
async def test_only_empty_optional_fields_can_use_history(hass, compare):
    station = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(AsyncMock()) if compare else None,
    )
    body = (
        b"station_abbr;reference_timestamp;tre200s0;htoauts0;wcc006s0\n"
        b"ABC;07.04.2031 08:30;5;25;2\n"
        b"ABC;07.04.2031 08:40;0;"
    )
    invalid = station._parse_station_csv(body + b"-1;1.5\n")
    assert invalid["temperature"] == 0
    assert invalid["snow_depth"] is None and invalid["foehn_index"] is None
    missing = station._parse_station_csv(body + b";\n")
    assert missing["snow_depth"] == 25 and missing["foehn_index"] == 2
    zeros = station._parse_station_csv(body + b"0;0\n")
    assert zeros["snow_depth"] == zeros["foehn_index"] == 0


@pytest.mark.parametrize(("parameter", "raw", "pending"), [
    ("ure200s0", "110", False), ("ure200s0", "NaN", False),
    ("ure200s0", "0", True), ("fu3010z3", "-1", False), ("fu3010z3", "4", True),
])
async def test_only_real_instantaneous_measurements_mark_rain_pending(
    hass, parameter, raw, pending,
):
    station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    body = (
        f"station_abbr;reference_timestamp;{parameter};rre150z0\n"
        f"ABC;07.04.2031 08:30;{raw};6\n"
        "ABC;07.04.2031 08:40;;0\n"
    )
    row = station._parse_station_csv(body.encode())
    assert row["precipitation"] == (6 if pending else 0)
    assert row["pending_rows"] == int(pending)
    assert row["source_status"] == ("partial_update" if pending else "current")
    assert row["last_update"] == (
        "2031-04-07T08:30:00+00:00" if pending else "2031-04-07T08:40:00+00:00"
    )
    assert row["wind_gust"] is None


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
def test_quotes_cannot_move_readings_between_stations(eol):
    combined = eol.join((
        b"Station/Location;Date;ure200s0;tre200s0;fu3010z0",
        b'ABC;203104070840;"65;3;4',
        b'DEF;203104070840;70";6;7',
    ))
    with pytest.raises(csv.Error):
        parse_aggregate(combined)


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
async def test_quotes_cannot_move_readings_between_station_times(hass, eol):
    station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    body = eol.join((
        b"station_abbr;reference_timestamp;ure200s0;tre200s0;fu3010z0",
        b'ABC;07.04.2031 08:30;"65;3;4',
        b'ABC;07.04.2031 08:40;70";6;7',
    ))
    with pytest.raises(csv.Error):
        station._parse_station_csv(body)


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
async def test_quoted_columns_blank_lines_and_final_record(hass, eol):
    station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    fields = b'"tre200s0";ure200s0;fu3010z0;label'
    rows = eol.join((b"", b'ABC;07.04.2031 08:40;"0";65;4;"a;""b"""'))
    row = station._parse_station_csv(b"station_abbr;reference_timestamp;" + fields + eol + rows)
    assert row["temperature"] == 0 and row["wind_speed"] == 4
    combined = b"Station/Location;Date;" + fields + eol + rows.replace(b"07.04.2031 08:40", b"203104070840")
    assert dict(parse_aggregate(combined)["ABC"].values)["tre200s0"] == 0


@pytest.mark.parametrize("compare", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("values", ["-1;", ";1.5"])
async def test_duplicate_cannot_enable_history_for_an_invalid_cell(hass, compare, reverse, values):
    station = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600, reserve=SharedAggregate(AsyncMock()) if compare else None,
    )
    rows = ["ABC;07.04.2031 08:40;6;;", f"ABC;2031-04-07T10:40:00+02:00;6;{values}"]
    if reverse:
        rows.reverse()
    body = (
        "station_abbr;reference_timestamp;tre200s0;htoauts0;wcc006s0\n"
        "ABC;07.04.2031 08:30;5;25;2\n" + "\n".join(rows)
    )
    with pytest.raises(UpdateFailed) as error:
        station._parse_station_csv(body.encode())
    assert error.value.translation_key == "station_data_unreadable"


@pytest.mark.parametrize("aggregate", [False, True])
async def test_duplicate_decimal_conflict_before_float_rounding(hass, aggregate):
    if aggregate:
        assert not parse_aggregate(
            b"Station/Location;Date;fu3010z1\n"
            b"ABC;203104070840;62\nABC;203104070840;62.000000000000000001\n"
        )
    else:
        station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
        with pytest.raises(UpdateFailed):
            station._parse_station_csv(
                b"station_abbr;reference_timestamp;fu3010z1\n"
                b"ABC;07.04.2031 08:40;62\nABC;07.04.2031 08:40;62.000000000000000001\n"
            )


async def test_duplicate_comparison_preserves_invalid_non_ascii_input(hass):
    station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    with pytest.raises(UpdateFailed):
        station._parse_station_csv(
            b"station_abbr;reference_timestamp;tre200s0;fu3010z1\n"
            b"ABC;07.04.2031 08:40;3;62\nABC;07.04.2031 08:40;3;\xa062\n"
        )
    data = parse_aggregate(
        b"Station/Location;Date;tre200s0;fu3010z1\n"
        b"ABC;203104070840;3;62\nABC;203104070840;3;\xc2\xa062\n"
        b"DEF;203104070840;4; 2 \nDEF;203104070840;4.0;2\n"
    )
    assert set(data) == {"DEF"}


async def test_multiline_headers_cannot_consume_a_measurement(hass):
    station = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    with pytest.raises(csv.Error):
        station._parse_station_csv(
            b'station_abbr;reference_timestamp;tre200s0;"one\ntwo"\nABC;07.04.2031 08:40;3;1\n'
        )
    with pytest.raises(csv.Error):
        parse_aggregate(b'Station/Location;Date;tre200s0;"one\ntwo"\nABC;203104070840;3;1\n')
