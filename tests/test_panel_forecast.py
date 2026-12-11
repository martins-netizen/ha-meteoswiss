"""Test fixed-source PV forecasts, physical hour windows and Swiss day totals."""

from datetime import UTC, date, datetime, time, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from custom_components.meteoswiss import coordinator
from custom_components.meteoswiss.coordinator import PanelForecastCoordinator
from custom_components.meteoswiss.forecast import CALENDAR_PAST_HOURS, FORECAST_HOURS
from custom_components.meteoswiss.forecast_location_config import ForecastTarget
from custom_components.meteoswiss.panel_forecast import (
    CONF_PANEL_FORECAST_ENABLED,
    PanelGeometry,
    panel_day_totals,
    panel_geometries,
    panel_window,
    parse_panel_forecast,
)
from custom_components.meteoswiss.weather_data import FORECAST_TIME_ZONE

START = datetime(2026, 10, 24, 22, tzinfo=UTC)
ONE_HOUR = timedelta(hours=1)


@pytest.mark.parametrize(
    ("bearing", "expected"),
    [(0, -180), (90, -90), (180, 0), (270, 90), (360, 180)],
)
def test_provider_azimuth_convention(bearing, expected):
    assert PanelGeometry(10, bearing).provider_azimuth == expected


@pytest.mark.parametrize("enabled", [False, True, None, "true", 1])
def test_require_explicit_opt_in_and_valid_saved_geometry(enabled):
    options = {
        CONF_PANEL_FORECAST_ENABLED: enabled,
        "panel_a_tilt": 10,
        "panel_a_azimuth": 360,
        "panel_b_tilt": 30.5,
        "panel_b_azimuth": 240.5,
    }
    expected = {"a": PanelGeometry(10, 0), "b": PanelGeometry(30.5, 240.5)}
    assert panel_geometries(options) == (expected if enabled is True else {})


@pytest.mark.parametrize(
    ("field", "invalid"),
    [("tilt", -1), ("tilt", 90.1), ("tilt", True), ("azimuth", -1),
     ("azimuth", 360.1), ("azimuth", float("nan")), ("azimuth", None)],
)
def test_invalid_geometry_is_omitted_without_disrupting_the_other_plane(field, invalid):
    options = {
        CONF_PANEL_FORECAST_ENABLED: True,
        "panel_a_tilt": 10,
        "panel_a_azimuth": 90,
        "panel_b_tilt": 20,
        "panel_b_azimuth": 270,
        f"panel_a_{field}": invalid,
    }
    assert panel_geometries(options) == {"b": PanelGeometry(20, 270)}


def payload(times, values):
    return {"hourly": {"time": times, "global_tilted_irradiance": values}}


@pytest.mark.parametrize("raw", [None, {"hourly": []}, payload(None, []), payload([], None)])
def test_parse_no_usable_hourly_series(raw):
    assert parse_panel_forecast(raw) == {}


def test_parse_preserves_zero_and_skips_non_hour_values():
    values = parse_panel_forecast(payload(
        [
            START.timestamp(),
            (START + ONE_HOUR).isoformat(),
            (START + 2 * ONE_HOUR).timestamp(),
            (START + 3 * ONE_HOUR).timestamp(),
            (START + timedelta(minutes=8)).timestamp(),
            None,
        ],
        [0, 4.5, float("nan"), -1, 600, 100],
    ))
    assert values == {START: 0, START + ONE_HOUR: 4.5}


def test_parse_bounds_number_of_points():
    rows = FORECAST_HOURS + CALENDAR_PAST_HOURS
    times = [(START + index * ONE_HOUR).timestamp() for index in range(rows + 1)]
    assert len(parse_panel_forecast(payload(times, [20] * (rows + 1)))) == rows


def test_window_preserves_distinct_clock_hours_during_dst_fall_back():
    first = datetime(2026, 10, 25, 0, tzinfo=UTC)
    values = {first + ONE_HOUR: 0, first + 2 * ONE_HOUR: 47}
    series = panel_window(values, first + timedelta(minutes=31))
    assert len(series) == 24
    assert series[:2] == [
        {"start": "2026-10-25T02:00:00+02:00",
         "end": "2026-10-25T02:00:00+01:00", "value": 0},
        {"start": "2026-10-25T02:00:00+01:00",
         "end": "2026-10-25T03:00:00+01:00", "value": 47},
    ]
    assert series[2]["value"] is None
    assert datetime.fromisoformat(series[-1]["end"]).astimezone(UTC) == (
        first + timedelta(hours=24)
    )


@pytest.mark.parametrize(("day", "hours"), [
    (date(2026, 3, 29), 23), (date(2026, 4, 1), 24), (date(2026, 10, 25), 25),
])
def test_daily_totals_integrate_complete_dst_days_and_include_ending_midnight(day, hours):
    midnight = datetime.combine(day, time.min, FORECAST_TIME_ZONE).astimezone(UTC)
    values = {midnight + i * ONE_HOUR: 200 for i in range(1, hours + 1)}
    values[midnight] = 900
    days = panel_day_totals(values, midnight + timedelta(hours=9))
    assert len(days) == 5
    assert days[0] == {"date": day.isoformat(), "value": pytest.approx(hours * 0.2)}
    assert days[-1] == {"date": (day + timedelta(days=4)).isoformat(), "value": None}
    del values[midnight + hours * ONE_HOUR]
    assert panel_day_totals(values, midnight)[0]["value"] is None


async def test_provider_requests_have_bounded_fixed_source_and_per_plane_geometry(hass, monkeypatch):
    requests = {}
    marker = object()

    async def fake_get_json(session, url, *, host):
        assert session is marker
        assert host == "api.open-meteo.com"
        parsed = urlsplit(url)
        assert (parsed.scheme, parsed.netloc, parsed.path) == (
            "https", "api.open-meteo.com", "/v1/forecast"
        )
        params = parse_qs(parsed.query)
        bearing = params.pop("azimuth")[0]
        requests[bearing] = params
        return payload([START.timestamp()], [100 if bearing == "-90" else 200])

    monkeypatch.setattr(coordinator, "async_get_json", fake_get_json)
    target = ForecastTarget("catalogue", 46, 7, 550)
    source = PanelForecastCoordinator(
        hass, marker, target, {"a": PanelGeometry(10, 90), "b": PanelGeometry(24, 270)}
    )
    assert await source._async_update_data() == {"a": {START: 100}, "b": {START: 200}}
    expect = {
        "latitude": ["46"],
        "longitude": ["7"],
        "elevation": ["550"],
        "models": ["meteoswiss_icon_seamless"],
        "hourly": ["global_tilted_irradiance"],
        "past_hours": [str(CALENDAR_PAST_HOURS)],
        "forecast_hours": [str(FORECAST_HOURS)],
        "timezone": ["Europe/Zurich"],
        "timeformat": ["unixtime"],
    }
    assert requests == {"-90": {**expect, "tilt": ["10"]}, "90": {**expect, "tilt": ["24"]}}


async def test_request_recovery_and_no_elevation_override_for_legacy_location(hass, monkeypatch):
    timeout = True

    async def fake_get_json(session, url, *, host):
        query = parse_qs(urlsplit(url).query)
        assert "elevation" not in query
        if timeout and query["azimuth"] == ["-90"]:
            raise TimeoutError
        return payload([START.timestamp()], [70])

    monkeypatch.setattr(coordinator, "async_get_json", fake_get_json)
    source = PanelForecastCoordinator(
        hass, object(), ForecastTarget("legacy", 46, 7),
        {"a": PanelGeometry(10, 90), "b": PanelGeometry(10, 270)},
    )
    assert await source._async_update_data() == {"a": {}, "b": {START: 70}}
    timeout = False
    assert await source._async_update_data() == {"a": {START: 70}, "b": {START: 70}}


async def test_identical_geometry_shares_one_request_and_fans_out(hass, monkeypatch):
    calls = 0

    async def fake_get_json(*args, **kwargs):
        nonlocal calls
        calls += 1
        return payload([START.timestamp()], [0])

    monkeypatch.setattr(coordinator, "async_get_json", fake_get_json)
    plane = PanelGeometry(10, 90)
    source = PanelForecastCoordinator(
        hass, object(), ForecastTarget("legacy", 46, 7), {"a": plane, "b": plane}
    )
    assert await source._async_update_data() == {"a": {START: 0}, "b": {START: 0}}
    assert calls == 1
