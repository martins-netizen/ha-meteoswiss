"""Exercise synthetic horizons without exposing any private survey or profile."""

import json
import math
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from astral import Observer
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.meteoswiss import coordinator
from custom_components.meteoswiss.coordinator import PanelForecastCoordinator
from custom_components.meteoswiss.forecast_location_config import ForecastTarget
from custom_components.meteoswiss.panel_forecast import PanelGeometry
from custom_components.meteoswiss.panel_shading import (
    _beam_fraction,
    load_shading_profile,
    shaded_forecast,
)

NOON = datetime(2026, 3, 20, 12, tzinfo=UTC)
HOUR = timedelta(hours=1)
FLAT = PanelGeometry(0, 180, 4)
CLEAR = {"horizon": [[0, 0]]}
BLOCK = {"horizon": [[0, 90]], "diffuse_loss_percent": 0}


def write_profile(path, groups):
    path.write_text(json.dumps({"version": 1, "planes": groups}), encoding="utf-8")
    return load_shading_profile(str(path.parent), path.name)


def profile(tmp_path, *groups):
    return write_profile(tmp_path / "roof.json", {"a": list(groups)})["a"]


def data(gti, ghi, dhi):
    return {
        "hourly": {
            "time": [(NOON + i * HOUR).timestamp() for i in range(len(gti))],
            "global_tilted_irradiance": gti,
            "shortwave_radiation": ghi,
            "diffuse_radiation": dhi,
        }
    }


@pytest.mark.parametrize(
    "name",
    [
        "../roof.json",
        "/tmp/roof.json",
        "missing.json",
        "a.b.json",
        "x.yml",
        "",
        None,
    ],
)
def test_file_boundaries(tmp_path, name):
    with pytest.raises(ValueError, match="^Invalid local PV shading profile$"):
        load_shading_profile(str(tmp_path), name)


@pytest.mark.parametrize(
    "raw",
    [
        b"not json",
        b"\xff",
        b"{}",
        b'{"version":1,"version":2,"planes":{}}',
        b'{"version":true,"planes":{}}',
        b'{"version":1,"planes":{"c":[]}}',
        b'{"version":1,"planes":{}}',
        b'{"version":1,"planes":{"b":[]}}',
        b" " * (2 * 1024 * 1024 + 1),
    ],
    ids=["text", "encoding", "empty", "duplicate", "boolean", "slot", "planes", "rows", "size"],
)
def test_bad_files_are_rejected_without_disclosing_details(tmp_path, raw):
    (tmp_path / "private.json").write_bytes(raw)
    with pytest.raises(ValueError, match="^Invalid local PV shading profile$"):
        load_shading_profile(str(tmp_path), "private.json")


def test_no_symlinks(tmp_path):
    path = tmp_path / "roof.json"
    write_profile(path, {"a": [CLEAR]})
    (tmp_path / "alias.json").symlink_to(path)
    with pytest.raises(ValueError):
        load_shading_profile(str(tmp_path), "alias.json")


@pytest.mark.parametrize(
    "bad",
    [
        [],
        {},
        {"unknown": 1},
        {"label": False},
        {"weight": True},
        {"weight": 0},
        {"weight": -1},
        {"diffuse_loss_percent": 101},
        {"diffuse_loss_percent": math.inf},
        {"horizon": []},
        {"horizon": [[0]]},
        {"horizon": [[360, 0]]},
        {"horizon": [[90, 1], [90, 2]]},
        {"horizon": [[0, 1], [80, 2, 3]]},
        {"horizon": [[170, 35, 14]]},
        {"horizon": [[0, 91]]},
        {"horizon": [[0, math.nan]]},
    ],
)
def test_group_validation(tmp_path, bad):
    group = {**CLEAR, **bad} if isinstance(bad, dict) and bad else bad
    with pytest.raises(ValueError):
        profile(tmp_path, group)


def test_north_wrap_partial_shade_and_projected_sky(tmp_path):
    (group,) = profile(tmp_path, {"horizon": [[10, 0, 40], [350, 0, 20]]})
    assert group.visible(0, 25) == 0.5
    assert group.visible(0, 31) == 1
    assert group.visible(350, 20) == 0.5
    assert group.visible(360, 25) == group.visible(0, 25)
    (uniform,) = profile(tmp_path, {"horizon": [[0, 30]]})
    assert uniform.sky_loss(FLAT) == pytest.approx(0.25)
    (full,) = profile(tmp_path, {"horizon": [[0, 90]]})
    assert full.sky_loss(PanelGeometry(90, 90)) == pytest.approx(1, abs=0.0001)
    assert full.sky_loss(FLAT) == pytest.approx(1)


def test_split_beam_sky_and_ground_and_never_exceed_gti(tmp_path):
    groups = profile(tmp_path, {**BLOCK, "diffuse_loss_percent": 50})
    plane = PanelGeometry(60, 180)
    # 30 reflected, 150 sky (half visible), 320 beam (blocked).
    rows = data([500, 100, 1, 0], [600, 600, 600, None], [200, 200, 200, None])
    assert list(shaded_forecast(rows, plane, groups, 30, 0).values()) == pytest.approx(
        [105, 65, 1, 0]
    )


def test_gaps_never_shift_or_zero_other_hours(tmp_path):
    groups = profile(tmp_path, CLEAR)
    rows = data([500, 50, 10, 0], [500, None, 10], [100, 10])
    assert shaded_forecast(rows, FLAT, groups, 30, 0) == {NOON: 500, NOON + 3 * HOUR: 0}
    assert shaded_forecast(None, FLAT, groups, 30, 0) == {}


def test_subintervals_precede_end_and_weight_the_sunlit_side(tmp_path, monkeypatch):
    groups = profile(tmp_path, {"horizon": [[0, 25]]})
    stamps = []

    def sun(observer, instant, *, with_refraction):
        stamps.append(instant)
        assert not with_refraction
        if instant.minute < 15:
            return 95, 180
        if instant.minute < 30:
            return 70, 0  # behind a vertical south-facing plane
        return (70 if instant.minute < 45 else 30), 180

    monkeypatch.setattr("custom_components.meteoswiss.panel_shading.zenith_and_azimuth", sun)
    result = _beam_fraction(NOON, Observer(), PanelGeometry(90, 180), groups)
    assert result == pytest.approx(0.5 / (0.5 + math.cos(math.radians(20))))
    assert sorted(stamps) == [
        NOON - HOUR + timedelta(minutes=i * 5, seconds=150) for i in range(12)
    ]


def test_night_without_incidence_is_neutral(tmp_path):
    groups = profile(tmp_path, BLOCK)
    assert _beam_fraction(NOON - 12 * HOUR, Observer(30, 0), FLAT, groups) == 1


async def test_shared_provider_separate_shadows_before_loss_and_clipping(
    hass, tmp_path, monkeypatch
):
    path = tmp_path / "roof.json"
    await hass.async_add_executor_job(
        write_profile, path, {"a": [{**BLOCK, "weight": 3}, CLEAR], "b": [CLEAR]}
    )
    calls = []

    async def get_json(session, url, *, host):
        calls.append(parse_qs(urlsplit(url).query))
        return data([500], [500], [100])

    monkeypatch.setattr(coordinator, "async_get_json", get_json)
    monkeypatch.setattr(
        coordinator,
        "load_shading_profile",
        lambda directory, filename: load_shading_profile(str(tmp_path), filename),
    )
    source = PanelForecastCoordinator(
        hass,
        Mock(),
        ForecastTarget("legacy", 30, 0),
        {"a": FLAT, "b": FLAT},
        loss_percent=10,
        inverter_power_kw=2,
        shading_profile=path.name,
    )
    source.data = await source._async_update_data()
    assert len(calls) == 1
    assert calls[0]["hourly"] == [
        "global_tilted_irradiance,shortwave_radiation,diffuse_radiation"
    ]
    assert "roof" not in str(calls)
    assert source.data == {"a": {NOON: 200}, "b": {NOON: 500}}
    assert source.energy_wh("a") == {NOON: 720}
    assert source.energy_wh("b") == {NOON: 1800}
    assert source.energy_wh() == {NOON: 2000}

    # File loss must not silently turn shading off. Next refresh can recover.
    await hass.async_add_executor_job(path.unlink)
    with pytest.raises(UpdateFailed) as error:
        await source._async_update_data()
    assert error.value.translation_key == "panel_shading_profile_unavailable"
    assert error.value.__suppress_context__
    assert len(calls) == 1
    await hass.async_add_executor_job(write_profile, path, {"a": [BLOCK]})
    assert await source._async_update_data() == {"a": {NOON: 100}, "b": {NOON: 500}}


async def test_missing_forecast_target_skips_profile_and_provider(hass, monkeypatch):
    provider = Mock(side_effect=AssertionError("Unexpected provider request"))
    monkeypatch.setattr(coordinator, "async_get_json", provider)
    source = PanelForecastCoordinator(
        hass,
        Mock(),
        ForecastTarget("invalid", None, None),
        {"a": FLAT, "b": FLAT},
        shading_profile="missing.json",
    )
    assert await source._async_update_data() == {"a": {}, "b": {}}
    provider.assert_not_called()
