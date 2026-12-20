"""Check optional temperature corrections with synthetic hourly weather."""

import math
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from custom_components.meteoswiss import coordinator
from custom_components.meteoswiss.coordinator import PanelForecastCoordinator
from custom_components.meteoswiss.forecast_location_config import ForecastTarget
from custom_components.meteoswiss.panel_forecast import PanelGeometry
from custom_components.meteoswiss.panel_shading import Horizon
from custom_components.meteoswiss.panel_temperature import (
    PanelTemperature,
    temperature_model,
    thermal_factors,
)
from test_forecast_summary import NOW
from test_panel_forecast_entities import (
    PANEL_OPTIONS,
    sensor_id,
    setup_panels,  # noqa: F401 - shared native setup fixture
)

NOON = datetime(2026, 3, 20, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
MODEL = PanelTemperature(-0.35, 10, True, 10)
OPTIONS = {
    "panel_temperature_enabled": True,
    "panel_temperature_coefficient": -0.35,
    "panel_temperature_height": 10,
    "panel_temperature_loss_percent": 10,
}


def weather(end=NOON):
    """The first GTI is missing. Its timestamp still bounds the next interval."""
    return {
        "hourly_units": {"temperature_2m": "°C", "wind_speed_10m": "m/s"},
        "hourly": {
            "time": [(end + i * HOUR).timestamp() for i in (-1, 0, 1)],
            "temperature_2m": [10, 20, 30],
            "wind_speed_10m": [0, 0, 2],
            "global_tilted_irradiance": [None, 538, 0],
            "shortwave_radiation": [None, 538, 0],
            "diffuse_radiation": [None, 269, 0],
        },
    }


def test_model_is_opt_in_and_independent_of_static_losses():
    assert temperature_model({}) is None
    assert temperature_model({**OPTIONS, "panel_temperature_enabled": False}) is None
    assert temperature_model({**OPTIONS, "panel_loss_percent": 75}) == MODEL
    assert temperature_model({
        **OPTIONS,
        "panel_temperature_coefficient": -1,
        "panel_temperature_height": 500,
        "panel_temperature_ventilated": False,
        "panel_temperature_loss_percent": 0,
    }) == PanelTemperature(-1, 500, False, 0)


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("coefficient", None),
        ("coefficient", False),
        ("coefficient", -1.01),
        ("coefficient", 0),
        ("coefficient", 0.01),
        ("coefficient", math.nan),
        ("height", None),
        ("height", 0),
        ("height", 501),
        ("height", math.inf),
        ("ventilated", 1),
        ("loss_percent", None),
        ("loss_percent", -1),
        ("loss_percent", 101),
        ("loss_percent", True),
    ],
)
def test_invalid_temperature_settings(field, bad):
    options = OPTIONS.copy()
    if bad is None:
        del options[f"panel_temperature_{field}"]
    else:
        options[f"panel_temperature_{field}"] = bad
    with pytest.raises(ValueError):
        temperature_model(options)


def test_wind_height_mounting_and_signed_temperature_response():
    assert MODEL.module_c(331, 22, 1) == pytest.approx(32)
    assert MODEL.factor(269, 15, 0) == pytest.approx(1)
    assert MODEL.factor(269, 25, 0) == pytest.approx(0.965)
    assert MODEL.factor(269, -5, 0) == pytest.approx(1.07)
    low = PanelTemperature(-0.35, 2, False, 10)
    assert low.module_c(500, 18, 4) == pytest.approx(18 + 500 / (20 + 3.2 * 4 * 0.2**0.2))
    assert low.module_c(500, 18, 4) < low.module_c(500, 18, 0)


def test_preceding_hour_uses_both_bounds_across_repeated_local_hour():
    end = datetime(2026, 10, 25, 1, tzinfo=UTC)
    gti = {end - HOUR: 300, end: 269, end + HOUR: 331}
    # The first interval lacks its starting weather. The other two are distinct.
    assert thermal_factors(gti, weather(end), MODEL) == pytest.approx({
        end: 1.0,
        end + HOUR: 0.965,
    })


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("time", None),
        ("time", (NOON - HOUR).timestamp()),
        ("time", NOON.timestamp() + 1),
        ("wind_speed_10m", -1),
        ("wind_speed_10m", math.nan),
        ("temperature_2m", True),
        ("temperature_2m", None),
    ],
)
def test_damaged_weather_sample_does_not_bridge_or_shift_intervals(key, value):
    payload = weather()
    payload["hourly"][key][1] = value
    assert thermal_factors({NOON: 500, NOON + HOUR: 100}, payload, MODEL) == {}


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {"hourly": {}},
        {"hourly": {}, "hourly_units": weather()["hourly_units"]},
        {**weather(), "hourly_units": {"temperature_2m": "°C", "wind_speed_10m": "km/h"}},
        {**weather(), "hourly_units": {"temperature_2m": "°F", "wind_speed_10m": "m/s"}},
    ],
)
def test_missing_or_wrong_units_preserve_only_nighttime_zeros(payload):
    assert thermal_factors({NOON: 200, NOON + HOUR: 0}, payload, MODEL) == {NOON + HOUR: 1}


async def test_shade_then_temperature_per_plane_before_shared_clipping(hass, monkeypatch):
    payload = weather()
    requests = []

    async def provider(session, url, *, host):
        requests.append(parse_qs(urlsplit(url).query))
        return payload

    monkeypatch.setattr(coordinator, "async_get_json", provider)
    block_beam = Horizon(1, (0,), ((90,),), 0)
    monkeypatch.setattr(
        coordinator, "load_shading_profile", lambda *_: {"a": (block_beam,)}
    )
    source = PanelForecastCoordinator(
        hass,
        Mock(),
        ForecastTarget("legacy", 30, 0),
        {"a": PanelGeometry(0, 180, 4), "b": PanelGeometry(0, 180, 2)},
        shading_profile="example.json",
        temperature=MODEL,
        loss_percent=75,
        inverter_power_kw=1.8,
    )
    source.data = await source._async_update_data()
    assert len(requests) == 1
    query = requests[0]
    assert set(query["hourly"][0].split(",")) == {
        "global_tilted_irradiance", "shortwave_radiation", "diffuse_radiation",
        "temperature_2m", "wind_speed_10m",
    }
    assert query["temperature_unit"] == ["celsius"]
    assert query["wind_speed_unit"] == ["ms"]
    # A receives only the diffuse component at 25 °C. B reaches 35 °C.
    assert source.energy_wh("a")[NOON] == pytest.approx(269 * 4 * 0.9)
    assert source.energy_wh("b")[NOON] == pytest.approx(538 * 2 * 0.9 * 0.965)
    assert source.energy_wh() == {NOON: 1800, NOON + HOUR: 0}
    expected = {
        "a": {NOON: 269, NOON + HOUR: 0},
        "b": {NOON: 538, NOON + HOUR: 0},
    }
    assert source.data == expected

    # A new incomplete response must not reuse the previous temperature factors.
    payload["hourly"]["temperature_2m"][1] = None
    source.data = await source._async_update_data()
    assert source.data == expected
    assert source.energy_wh() == {NOON + HOUR: 0}


async def test_native_setup_applies_temperature_without_a_shading_profile(
    hass, setup_panels, monkeypatch  # noqa: F811 - shared native setup fixture
):
    setup, provider, _ = setup_panels
    for key, value in {**OPTIONS, "panel_a_peak_power": 3, "panel_loss_percent": 75}.items():
        monkeypatch.setitem(PANEL_OPTIONS, key, value)
    provider.side_effect = None
    end = NOW.replace(minute=0, second=0, microsecond=0) + 2 * HOUR
    provider.return_value = weather(end)
    entry = await setup()
    source = entry.runtime_data.panel_forecast_coordinator
    assert source.loss_percent == 10
    assert source.temperature == MODEL
    assert source.data["a"][end] == 538
    assert source.energy_wh("a")[end] == pytest.approx(538 * 3 * 0.9 * 0.965)
    assert source.energy_wh("b") == {}
    assert source.energy_wh() == source.energy_wh("a")
    energy = hass.states.get(sensor_id(hass, entry, "forecast_pv_energy_next_hour"))
    assert float(energy.state) == pytest.approx(538 * 3 * 0.9 * 0.965 / 1000)
    assert energy.attributes["temperature_correction"] is True
    assert energy.attributes["loss_percent"] == 10
    light = hass.states.get(sensor_id(hass, entry, "forecast_panel_a_irradiance_next_hour"))
    assert "temperature_correction" not in light.attributes
