"""Local, capacity-weighted horizons for hourly module-plane forecasts."""

from __future__ import annotations

import json
import math
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from astral import Observer  # type: ignore[import-untyped]
from astral.sun import zenith_and_azimuth  # type: ignore[import-untyped]

from .panel_forecast import PANEL_SLOTS, PanelGeometry, parse_panel_forecast

CONF_PANEL_SHADING_PROFILE = "panel_shading_profile"
_MAX_BYTES = 2 * 1024 * 1024
_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json")


@dataclass(frozen=True, slots=True)
class Horizon:
    """One subarray. Sorted heights describe fractions of the same area."""

    weight: float
    bearings: tuple[float, ...]
    heights: tuple[tuple[float, ...], ...]
    diffuse_loss: float | None

    def _bracket(self, bearing: float) -> tuple[tuple[float, ...], tuple[float, ...], float]:
        """Interpolate through north, including for a one-point horizon."""
        i = bisect_right(self.bearings, bearing) % len(self.bearings)
        start = self.bearings[i - 1]
        span = (self.bearings[i] - start) % 360 or 360
        return self.heights[i - 1], self.heights[i], (bearing - start) % 360 / span

    def visible(self, bearing: float, elevation: float) -> float:
        """Fraction of direct light above the combined local silhouettes."""
        left, right, t = self._bracket(bearing)
        # The interpolated heights stay sorted. Avoid scanning every module.
        n = len(left)
        return (
            bisect_left(range(n), elevation, key=lambda j: left[j] + t * (right[j] - left[j]))
            / n
        )

    def sky_loss(self, plane: PanelGeometry) -> float:
        """Integrate the obscured isotropic sky, weighted by front-side incidence."""
        if self.diffuse_loss is not None:
            return self.diffuse_loss
        tilt = math.radians(plane.tilt)
        a = math.cos(tilt)
        total = 0.0
        for index in range(360):
            az = index + 0.5
            b = math.sin(tilt) * math.cos(math.radians(az - plane.azimuth))
            # Integrate (a sin h + b cos h) cos h from the first front-facing ray.
            low = max(0.0, math.atan2(-b, a))
            left, right, t = self._bracket(az)
            for x, y in zip(left, right, strict=True):
                high = math.radians(x + t * (y - x))
                if high > low:
                    total += a * (math.sin(high) ** 2 - math.sin(low) ** 2) + b * (
                        high - low + (math.sin(2 * high) - math.sin(2 * low)) / 2
                    )
        return min(1.0, max(0.0, total / (180 * len(self.heights[0]) * (1 + a))))


def _number(value: object, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError
    if not 0 <= value <= maximum:
        raise ValueError
    return float(value)


def _group(item: Any) -> Horizon:
    if not isinstance(item, dict) or item.keys() - {
        "horizon",
        "weight",
        "diffuse_loss_percent",
        "label",
    }:
        raise ValueError
    if not isinstance(item.get("label", ""), str):
        raise TypeError
    weight = _number(item.get("weight", 1), 1e9)
    if weight == 0:
        raise ValueError
    diffuse = (
        _number(item["diffuse_loss_percent"], 100) / 100
        if "diffuse_loss_percent" in item
        else None
    )
    rows = item.get("horizon")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1440:
        raise ValueError
    bearings: list[float] = []
    heights: list[tuple[float, ...]] = []
    for row in rows:
        if not isinstance(row, list) or not 2 <= len(row) <= 65:
            raise ValueError
        bearing = _number(row[0], 360)
        if bearing == 360 or (bearings and bearing <= bearings[-1]):
            raise ValueError
        angles = tuple(_number(h, 90) for h in row[1:])
        if angles != tuple(sorted(angles)) or (heights and len(angles) != len(heights[0])):
            raise ValueError
        bearings.append(bearing)
        heights.append(angles)
    return Horizon(weight, tuple(bearings), tuple(heights), diffuse)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def load_shading_profile(directory: str, filename: str) -> dict[str, tuple[Horizon, ...]]:
    """Validate one bounded local file off the event loop. Never expose user data."""
    try:
        if not isinstance(filename, str) or not _FILENAME.fullmatch(filename):
            raise ValueError
        folder = Path(directory)
        path = folder / filename
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError
        with path.open("rb") as handle:
            raw = handle.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(obj, dict) or obj.keys() != {"version", "planes"}:
            raise ValueError
        if type(obj["version"]) is not int or obj["version"] != 1:
            raise ValueError
        planes = obj["planes"]
        if not isinstance(planes, dict) or not planes or planes.keys() - set(PANEL_SLOTS):
            raise ValueError
        result = {}
        for slot, groups in planes.items():
            if not isinstance(groups, list) or not 1 <= len(groups) <= 64:
                raise ValueError
            result[slot] = tuple(_group(group) for group in groups)
        return result
    except (OSError, RecursionError, TypeError, ValueError):
        raise ValueError("Invalid local PV shading profile") from None


def _beam_fraction(
    end: datetime, observer: Observer, plane: PanelGeometry, groups: tuple[Horizon, ...]
) -> float:
    """Weight twelve UTC subintervals by projected sunlight on this plane."""
    tilt = math.radians(plane.tilt)
    total = visible = 0.0
    weight = math.fsum(group.weight for group in groups)
    for minute in range(0, 60, 5):
        instant = end - timedelta(minutes=minute, seconds=150)
        zenith, azimuth = zenith_and_azimuth(observer, instant, with_refraction=False)
        if zenith >= 90:
            continue
        z = math.radians(zenith)
        incidence = math.cos(z) * math.cos(tilt) + math.sin(z) * math.sin(tilt) * math.cos(
            math.radians(azimuth - plane.azimuth)
        )
        if incidence <= 0:
            continue
        total += incidence
        visible += (
            incidence
            * math.fsum(group.weight * group.visible(azimuth, 90 - zenith) for group in groups)
            / weight
        )
    # A provider may resolve a sliver of sunrise that all midpoints miss.
    return min(1.0, visible / total) if total else 1.0


def shaded_forecast(
    payload: Any,
    plane: PanelGeometry,
    groups: tuple[Horizon, ...],
    latitude: float,
    longitude: float,
) -> dict[datetime, float]:
    """Preserve provider GTI, subtract only hidden beam and sky irradiance."""
    gti = parse_panel_forecast(payload)
    if not gti:
        return {}
    ghi = parse_panel_forecast(payload, "shortwave_radiation")
    dhi = parse_panel_forecast(payload, "diffuse_radiation")
    observer = Observer(latitude, longitude)
    sky_view = (1 + math.cos(math.radians(plane.tilt))) / 2
    sky_loss = math.fsum(g.weight * g.sky_loss(plane) for g in groups) / math.fsum(
        g.weight for g in groups
    )
    values = {}
    for end, value in gti.items():
        if value == 0:
            values[end] = 0.0
            continue
        if end not in ghi or end not in dhi:
            continue
        # Open-Meteo's isotropic GTI includes ground reflection at albedo 0.2.
        ground = min(value, 0.2 * ghi[end] * (1 - sky_view))
        sky = min(value - ground, dhi[end] * sky_view)
        beam = value - ground - sky
        hidden = sky * sky_loss
        if beam > 0:
            hidden += beam * (1 - _beam_fraction(end, observer, plane, groups))
        values[end] = max(0.0, value - hidden)
    return values
