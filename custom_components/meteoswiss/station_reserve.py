"""Optional comparison or live use of the official all-station OGD publication.

Only the explicitly enabled live mode may publish a replacement row.
The optional App file can supply newer temperatures only after both official
OGD sources were considered. Its station schema can change without notice.
"""

from __future__ import annotations

import asyncio
import csv
import json
import math
import re
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from io import StringIO

import aiohttp

CONF_STATION_RESERVE_SHADOW = "station_reserve_shadow"
CONF_STATION_RESERVE_FALLBACK = "station_reserve_fallback"
CONF_STATION_RESERVE_APP_TEMPERATURE = "station_reserve_app_temperature"
APP_HOST = "s3-eu-central-1.amazonaws.com"
APP_URL = f"https://{APP_HOST}/app-prod-static-fra.meteoswiss-app.ch/v1/currentWeather.json"
MAX_APP_BYTES = 2 * 1024 * 1024
AGGREGATE_URL = "https://data.geo.admin.ch/ch.meteoschweiz.messwerte-aktuell/VQHA80.csv"
MAX_AGGREGATE_BYTES = 256 * 1024
PERIOD = 600
POLL_PHASE = 550
MAX_AGE = 1800
MIN_TEMPERATURE = -70
MAX_TEMPERATURE = 65

# Identical parameter IDs and units to the per-station ten-minute files.
# No archived hourly sums, forecast data, or derived values are imported.
_RANGES = {
    "tre200s0": (MIN_TEMPERATURE, MAX_TEMPERATURE),
    "ure200s0": (0, 100),
    "fu3010z0": (0, None),
    "dkl010z0": (0, 360),
    "pp0qffs0": (0, None),
    "rre150z0": (0, None),
    "fu3010z1": (0, None),
    "sre000z0": (0, 10),
    "gre000z0": (0, None),
    "htoauts0": (0, None),
    "tde200s0": (-90, 65),
    "wcc006s0": (0, 2),
}
_INTEGER_FIELDS = {"dkl010z0", "sre000z0", "gre000z0", "htoauts0", "wcc006s0"}
_ANCHORS = {"tre200s0", "ure200s0", "fu3010z0", "dkl010z0",
            "pp0qffs0", "fu3010z1", "gre000z0", "tde200s0"}


# The three-second gust can establish that a row has arrived, but it
# must never be published as the one-second gust or imported from VQHA80.
_GUST_3S = "fu3010z3"
_STATION_FIELDS = (*_RANGES, _GUST_3S)
_STATION_ANCHORS = _ANCHORS | {_GUST_3S}


def _decimal(raw: str) -> Decimal | None:
    """Preserve the supplied digits until range checks are complete."""
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _measurement(parameter: str, value: Decimal | None) -> float | None:
    """Apply the field contract before rounding, derivation or source selection."""
    minimum, maximum = _RANGES["fu3010z1" if parameter == _GUST_3S else parameter]
    if (
        value is None or not value.is_finite() or value < minimum
        or (maximum is not None and value > maximum)
    ):
        return None
    if parameter in _INTEGER_FIELDS:
        # A whole measurement must also round-trip through HA and JS clients.
        if value > 2**53 - 1 or value != value.to_integral_value():
            return None
        return int(value)
    number = float(value)
    if not math.isfinite(number) or (number == 0 and value != 0):
        return None
    return number


def station_value(parameter: str, raw: str | None) -> float | None:
    """Parse an OGD cell without accepting Python digit separators."""
    if not raw or not raw.isascii() or "_" in raw:
        return None
    return _measurement(parameter, _decimal(raw))


def station_measurements(row: dict[str, str]) -> tuple[tuple[str, float], ...]:
    """Compare published measurements independently of CSV number formatting."""
    return tuple(
        (key, value)
        for key in _RANGES
        if (value := station_value(key, row.get(key))) is not None
    )


def has_instantaneous_measurement(row: dict[str, str]) -> bool:
    """Use the same validation for the station type and for row selection."""
    return any(station_value(key, row.get(key)) is not None for key in _STATION_ANCHORS)


def has_reported_fields(row: dict[str, str], *, instantaneous_only: bool) -> bool:
    """Distinguish an empty placeholder from an entirely invalid report."""
    fields = _STATION_ANCHORS if instantaneous_only else _STATION_FIELDS
    return any((row.get(key) or "").strip() for key in fields)


def station_record_key(
    row: dict[str, str], *, individual: bool = False,
) -> tuple[tuple[str, Decimal | None], ...]:
    """Keep omissions distinct from invalid cells and compare before float rounding."""
    fields = _STATION_FIELDS if individual else tuple(_RANGES)
    return tuple(
        (key, _decimal(raw) if station_value(key, raw) is not None else None)
        for key in fields
        if (raw := row.get(key)) and raw.strip()
    )


def station_csv_lines(text: str) -> Iterator[str]:
    """A quoted field must end on the same physical line in both OGD formats."""
    for line in StringIO(text, newline=""):
        if '"' in line:
            # DictReader alone accepts quoted fields spanning multiple records.
            # Give the CSV parser just this line so it cannot consume the next.
            next(csv.reader([line], delimiter=";", strict=True))
        yield line


@dataclass(frozen=True, slots=True)
class AggregateReading:
    """One station row and its own UTC measurement timestamp."""

    timestamp: int
    values: tuple[tuple[str, float], ...]

    def as_station_row(self) -> dict[str, str]:
        """Adapt the same row to the established station parser."""
        return {
            **{key: str(value) for key, value in self.values},
            "reference_timestamp": datetime.fromtimestamp(
                self.timestamp, UTC
            ).isoformat(),
        }


def parse_aggregate(body: bytes) -> dict[str, AggregateReading]:
    """Fail closed on malformed schemas and conflicting duplicate station rows."""
    if len(body) > MAX_AGGREGATE_BYTES:
        raise ValueError("Aggregate budget exceeded")
    reader = csv.DictReader(
        station_csv_lines(body.decode("utf-8-sig")), delimiter=";", strict=True,
    )
    fields = reader.fieldnames or []
    if (
        not {"Station/Location", "Date"} <= set(fields)
        or not set(fields) & _ANCHORS
        or len(set(fields)) != len(fields)
    ):
        raise ValueError("Invalid aggregate schema")
    readings: dict[str, AggregateReading] = {}
    seen: dict[str, dict[str, str]] = {}
    conflicts: set[str] = set()
    for row in reader:
        code, stamp = row.get("Station/Location"), row.get("Date")
        if not code or not re.fullmatch(r"[A-Z0-9]{3}", code):
            continue
        if None in row or any(value is None for value in row.values()):
            conflicts.add(code)
            continue
        if not stamp or not re.fullmatch(r"[0-9]{12}", stamp):
            conflicts.add(code)
            continue
        try:
            timestamp = int(datetime.strptime(stamp, "%Y%m%d%H%M")
                            .replace(tzinfo=UTC).timestamp())
        except (ValueError, OverflowError, OSError):
            conflicts.add(code)
            continue
        if timestamp <= 0 or timestamp % PERIOD:
            conflicts.add(code)
            continue
        values = station_measurements(row)
        if not values:
            conflicts.add(code)
            continue
        if code in seen and (
            readings[code].timestamp != timestamp
            or station_record_key(seen[code]) != station_record_key(row)
        ):
            conflicts.add(code)
        seen[code] = row
        readings[code] = AggregateReading(timestamp, values)
    return {key: value for key, value in readings.items() if key not in conflicts}



def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate App field")
        result[key] = value
    return result


def parse_app_temperatures(body: bytes) -> dict[str, AggregateReading]:
    """Parse explicitly timestamped temperatures for exact station IDs only."""
    if len(body) > MAX_APP_BYTES:
        raise ValueError("App budget exceeded")
    try:
        document = json.loads(body, object_pairs_hook=_unique_json_object, parse_float=_decimal)
    except RecursionError as err:
        raise ValueError("App JSON nesting too deep") from err
    data = document.get("data") if isinstance(document, dict) else None
    if not isinstance(data, dict):
        raise ValueError("Invalid App station schema")
    readings = {}
    for code, row in data.items():
        if not re.fullmatch(r"[A-Z0-9]{3}", code) or not isinstance(row, dict):
            continue
        ms, raw = row.get("smnTime"), row.get("temperature")
        if type(ms) is not int or not 0 < ms < 253402300800000 or ms % (PERIOD * 1000):
            continue
        # Only JSON numbers are eligible. Booleans and strings are not readings.
        if type(raw) is int:
            raw = Decimal(raw)
        if isinstance(raw, Decimal):
            temperature = _measurement("tre200s0", raw)
            if temperature is not None:
                readings[code] = AggregateReading(ms // 1000, (("tre200s0", temperature),))
    return readings


def latest_due_target(now: float) -> int:
    """Observation expected since the earliest allowed start of the current poll."""
    return int((now - POLL_PHASE + 5) // PERIOD) * PERIOD


def aligned_target(start: float) -> int | None:
    """Target the expected observation for a regular x9:10 polling window."""
    target = latest_due_target(start)
    return target if -5 <= start - target - POLL_PHASE <= 15 else None


def select_reserve(
    reading: AggregateReading | None,
    *,
    primary: datetime | None,
    previous: int | None,
    target: int,
    now: float,
) -> AggregateReading | None:
    """Only a strictly newer, non-regressing, genuine and recent station row."""
    if reading is None:
        return None
    stamp = reading.timestamp
    if not 0 <= now - stamp <= MAX_AGE or stamp > target:
        return None
    if primary is not None and stamp <= primary.timestamp():
        return None
    if previous is not None and stamp < previous:
        return None
    return reading


class SharedAggregate:
    """One bounded attempt per regular slot, even with concurrent stations."""

    def __init__(
        self, fetch: Callable[[], Awaitable[dict[str, AggregateReading]]]
    ) -> None:
        self._fetch = fetch
        self._lock = asyncio.Lock()
        self._slot = -1
        self._readings: dict[str, AggregateReading] = {}
        self.failed = False

    async def read(self, target: int, station: str) -> AggregateReading | None:
        """Keep failed windows closed; cancellation must never trigger retry."""
        async with self._lock:
            if target < self._slot:
                return None
            if target > self._slot:
                self._slot = target
                self._readings = {}
                self.failed = True
                try:
                    async with asyncio.timeout(5):
                        self._readings = await self._fetch()
                except (TimeoutError, ValueError, OSError, csv.Error, aiohttp.ClientError):
                    return None
                else:
                    self.failed = False
            return self._readings.get(station.upper())
