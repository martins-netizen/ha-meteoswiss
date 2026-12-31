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


@pytest.fixture(params=["off", "compare", "aggregate", "app"])
async def station_mode(hass, request):
    """Exercise the real station parser with each supported source policy."""
    mode = request.param
    aggregate = AsyncMock(return_value={})
    app = AsyncMock(return_value={})
    source = MeteoSwissDataUpdateCoordinator(
        hass, "abc", 600,
        reserve=SharedAggregate(aggregate) if mode != "off" else None,
        reserve_fallback=mode in ("aggregate", "app"),
        app_reserve=SharedAggregate(app) if mode == "app" else None,
    )
    yield source, mode, aggregate, app
    await source.async_shutdown()


def _station_csv(columns, rows, reverse):
    """Swap publication order without changing the observation times."""
    ordered = rows[::-1] if reverse else rows
    body = "".join(f"ABC;{row}\n" for row in ordered)
    return f"station_abbr;reference_timestamp;{columns}\n{body}".encode()


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("repeat", [False, True])
async def test_chronology_uses_utc_not_file_order(station_mode, reverse, repeat):
    source, *_ = station_mode
    rows = ["07.04.2031 12:10;62", "2031-04-07T14:00:00+02:00;0"]
    if repeat:
        rows.insert(0, "07.04.2031 12:00;0.0")
    row = source._parse_station_csv(_station_csv("fu3010z1", rows, reverse))
    assert row["last_update"] == "2031-04-07T12:10:00+00:00"
    assert row["wind_gust"] == 62
    assert row["source_status"] == "current" and row["pending_rows"] == 0


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("gust", ["", "-1", "NaN", "0"])
async def test_chronology_valid_gust_is_required_for_rain_update(station_mode, reverse, gust):
    source, *_ = station_mode
    rows = ["07.04.2031 12:00;62;1", f"07.04.2031 12:10;{gust};0"]
    row = source._parse_station_csv(_station_csv("fu3010z1;rre150z0", rows, reverse))
    if gust == "0":
        assert row["wind_gust"] == row["precipitation"] == row["pending_rows"] == 0
        assert row["source_status"] == "current"
        assert row["last_update"] == "2031-04-07T12:10:00+00:00"
    else:
        assert row["wind_gust"] == 62 and row["precipitation"] == 1
        assert row["source_status"] == "partial_update" and row["pending_rows"] == 1
        assert row["last_update"] == "2031-04-07T12:00:00+00:00"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("later", ["invalid", "07.04.2031 12:20", "2031-04-07"])
async def test_chronology_history_is_strictly_older(station_mode, reverse, later):
    source, mode, *_ = station_mode
    rows = ["07.04.2031 12:00;4;0;0", "unknown;;34;1", f"{later};;15;2",
            "07.04.2031 12:10;3;;"]
    row = source._parse_station_csv(_station_csv("tre200s0;htoauts0;wcc006s0", rows, reverse))
    assert row["last_update"] == "2031-04-07T12:10:00+00:00"
    expected = 0 if mode in ("off", "compare") else None
    assert row["snow_depth"] == row["foehn_index"] == expected
    assert row["pending_rows"] == int(later == "07.04.2031 12:20")


@pytest.mark.parametrize("reverse", [False, True])
async def test_chronology_undated_rows_cannot_establish_observation(station_mode, reverse):
    source, *_ = station_mode
    with pytest.raises(UpdateFailed):
        source._parse_station_csv(_station_csv(
            "fu3010z1", ["invalid;62", "broken;0"], reverse,
        ))


@pytest.mark.parametrize("day", ["2031-04-07", "20310407", "2031-W15-1"])
async def test_chronology_date_is_not_midnight(station_mode, day):
    source, *_ = station_mode
    with pytest.raises(UpdateFailed):
        source._parse_station_csv(_station_csv("tre200s0", [f"{day};0"], False))
    assert source._parse_csv_row({"reference_timestamp": day})["last_update"] is None


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("pair", [("62;;0", "0;;0"), (";4;0", ";;0"), (";;0", ";;1")])
async def test_chronology_conflict_in_latest_or_pending_slot(station_mode, reverse, pair):
    source, *_ = station_mode
    rows = [f"07.04.2031 12:10;{pair[0]}", f"2031-04-07T14:10:00+02:00;{pair[1]}",
            "07.04.2031 12:00;0;;0"]
    with pytest.raises(UpdateFailed) as err:
        source._parse_station_csv(_station_csv("fu3010z1;fu3010z3;rre150z0", rows, reverse))
    assert err.value.translation_key == "station_data_unreadable"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("within", [False, True])
async def test_chronology_count_unique_pending_and_historical_slots(station_mode, reverse, within):
    source, mode, *_ = station_mode
    rows = ["07.04.2031 11:20;5;1;8", "07.04.2031 11:40;5;1;", "07.04.2031 11:50;5;1;",
            "2031-04-07T14:00:00+02:00;5;1;", "07.04.2031 12:00;5;1;",
            "07.04.2031 12:10;62;1;", "07.04.2031 12:20;;0;", "2031-04-07T12:20Z;;0.0;"]
    if not within:
        rows.insert(1, "07.04.2031 11:30;5;1;")
    row = source._parse_station_csv(_station_csv("fu3010z1;rre150z0;htoauts0", rows, reverse))
    assert row["wind_gust"] == 62 and row["pending_rows"] == 1
    assert row["snow_depth"] == (8 if within and mode in ("off", "compare") else None)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("case", ["rain", "pending", "conflict"])
async def test_chronology_regular_poll_respects_backup_policy(
    station_mode, reverse, case, freezer, monkeypatch,
):
    source, mode, aggregate, app = station_mode
    freezer.move_to("2031-04-07T12:19:10Z")
    backup = parse_aggregate(b"Station/Location;Date;tre200s0;fu3010z1\nABC;203104071210;0;41\n")
    aggregate.return_value = {} if mode == "app" else backup
    app.return_value = backup
    rows = {
        "rain": ["invalid;0;62;", "07.04.2031 12:10;;;0"],
        "pending": ["07.04.2031 12:00;4;62;1", "07.04.2031 12:10;;-1;0"],
        "conflict": ["07.04.2031 12:10;4;62;1", "2031-04-07T12:10Z;4;0;1",
                     "07.04.2031 12:00;3;2;0"],
    }[case]
    body = _station_csv("tre200s0;fu3010z1;rre150z0", rows, reverse)

    async def primary(_expires):
        return source._parse_station_csv(body)

    monkeypatch.setattr(source, "_async_station_observation", primary)
    await source.async_refresh()
    live = mode in ("aggregate", "app")
    assert aggregate.await_count == int(live and case != "rain")
    assert app.await_count == int(mode == "app" and case != "rain")
    if case == "conflict" and not live:
        assert not source.last_update_success and source.data is None
        return
    assert source.last_update_success
    row = source.data
    if case == "rain":
        assert row["precipitation"] == 0 and row["temperature"] is None
        assert row["last_update"] == "2031-04-07T12:10:00+00:00"
    elif mode == "aggregate":
        assert row["observation_source"] == "ogd_aggregate"
        assert row["temperature"] == 0 and row["wind_gust"] == 41
    elif case == "conflict":
        assert row["observation_source"] == "app_station" and row["temperature"] == 0
        assert row.get("wind_gust") is None
    else:
        assert row["last_update"] == "2031-04-07T12:00:00+00:00"
        assert row["wind_gust"] == 62 and row["pending_rows"] == 1
        if mode == "app":
            override = row["temperature_override"]
            assert override["temperature"] == 0 and override["observation_source"] == "app_station"
            assert override["last_update"] == "2031-04-07T12:10:00+00:00"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("stamp", ["invalid", "2031-04-07", "2031-04-07T14:10:00+02:00",
                                   "07.04.2031 12:20"])
async def test_chronology_optional_fields_require_an_earlier_utc_time(hass, stamp, reverse):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    previous = [
        {"reference_timestamp": stamp, "htoauts0": "8", "wcc006s0": "2"},
        {"reference_timestamp": "07.04.2031 12:00", "htoauts0": "0", "wcc006s0": "0"},
    ]
    if reverse:
        previous.reverse()
    data = source._parse_csv_row_with_fallback([
        {"reference_timestamp": "07.04.2031 12:10", "tre200s0": "3"}, *previous,
    ])
    assert data["snow_depth"] == data["foehn_index"] == 0


@pytest.mark.parametrize("stamp", ["2031-04-07T00:00Z", "20310407T0000", "07.04.2031 00:00"])
async def test_chronology_explicit_midnight_remains_valid(station_mode, stamp):
    source, *_ = station_mode
    row = source._parse_station_csv(_station_csv("rre150z0", [f"{stamp};0"], False))
    assert row["last_update"] == "2031-04-07T00:00:00+00:00"
    assert row["precipitation"] == 0


@pytest.mark.parametrize("stamp", ["2031-04-07+01:00", "2031-04-07T13:10:00+00:60",
                                   "2031-04-07T12:10:00.0000001Z"])
async def test_chronology_ambiguous_iso_format_is_rejected(station_mode, stamp):
    source, *_ = station_mode
    with pytest.raises(UpdateFailed):
        source._parse_station_csv(_station_csv("tre200s0", [f"{stamp};0"], False))


async def test_chronology_unknown_primary_has_no_history(hass):
    source = MeteoSwissDataUpdateCoordinator(hass, "abc", 600)
    data = source._parse_csv_row_with_fallback([
        {"reference_timestamp": "invalid", "tre200s0": "3"},
        {"reference_timestamp": "07.04.2031 12:00", "htoauts0": "8", "wcc006s0": "1"},
    ])
    assert data["last_update"] is None
    assert data["snow_depth"] is None and data["foehn_index"] is None


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("field,bad", [
    ("rre150z0", "-1"), ("sre000z0", "-1"), ("htoauts0", "-1"), ("wcc006s0", "1.5"),
])
async def test_chronology_bad_sparse_value_does_not_erase_previous_wind(
    station_mode, reverse, field, bad,
):
    source, *_ = station_mode
    rows = ["07.04.2031 12:00;62;", f"07.04.2031 12:10;;{bad}"]
    row = source._parse_station_csv(_station_csv(f"fu3010z1;{field}", rows, reverse))
    assert row["last_update"] == "2031-04-07T12:00:00+00:00"
    assert row["wind_gust"] == 62 and row["pending_rows"] == 1
    assert row["source_status"] == "partial_update"


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("stamp,complete", [
    ("2031-W15T12:10", False), ("2031W15T1210", False),
    ("2031-W15-1T12:10", True), ("2031W151T1210", True),
])
async def test_chronology_iso_week_needs_a_weekday(station_mode, reverse, stamp, complete):
    source, *_ = station_mode
    rows = ["07.04.2031 12:00;62", f"{stamp};0"]
    row = source._parse_station_csv(_station_csv("fu3010z1", rows, reverse))
    assert row["last_update"] == (
        "2031-04-07T12:10:00+00:00" if complete else "2031-04-07T12:00:00+00:00"
    )
    assert row["wind_gust"] == (0 if complete else 62)
    assert row["source_status"] == "current" and row["pending_rows"] == 0
