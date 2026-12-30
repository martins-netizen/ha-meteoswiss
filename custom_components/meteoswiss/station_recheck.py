"""Revisit a delayed ten-minute station file without moving the main HA poll."""

from __future__ import annotations

import asyncio
import csv
from collections.abc import Callable
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.update_coordinator import UpdateFailed

from . import app_temperature as app
from .cache import get_current_weather_cache
from .const import DOMAIN, SENSOR_TEMPERATURE, STAC_COLLECTION
from .hgt_ogd import HgtError, station_code
from .http import MAX_CSV_BYTES, OGD_HOST, async_get_bytes
from .station_reserve import PERIOD, POLL_PHASE, aligned_target
from .weather_data import forecast_datetime

if TYPE_CHECKING:
    from .coordinator import MeteoSwissDataUpdateCoordinator


def _caught_up(row: dict[str, Any], target: int) -> bool:
    """A backup reaching the target says nothing about the station file."""
    return (
        row.get("observation_source") == "ogd_station"
        and app.stamp(row) >= target
        and (row.get(SENSOR_TEMPERATURE) is not None or bool(row.get("station_without_temperature")))
    )


def _temperature_time(row: dict[str, Any]) -> int:
    reading = row.get("temperature_override") or row
    return app.stamp(reading) if reading.get(SENSOR_TEMPERATURE) is not None else 0


class _StationSlot:
    """Entries sharing a station (e.g. different postcodes) share even failures."""

    def __init__(self) -> None:
        self.lock = asyncio.Lock()
        self.due = 0
        self.row: dict[str, Any] | None = None


class StationRechecks:
    """Two absolute UTC deadlines for each late, scheduled live-mode poll."""

    def __init__(self, owner: MeteoSwissDataUpdateCoordinator) -> None:
        self._owner = owner
        self._cancel: list[Callable[[], None]] = []
        self._target = 0
        self._attempts = self._shared = self._failed = 0
        self._updated = self._newer_temperature = self._caught_up = 0

    @property
    def enabled(self) -> bool:
        """Only the two opt-in live reserve modes use station rechecks."""
        return self._owner._live_reserve is not None

    def summary(self) -> dict[str, int]:
        """Only fixed counters since setup, never station IDs or weather values."""
        return {
            "requests": self._attempts, "shared": self._shared, "failed": self._failed,
            "updated": self._updated, "newer_temperature": self._newer_temperature,
            "caught_up": self._caught_up,
        }

    def cancel(self) -> None:
        """Invalidate in-flight results as well as pending timers."""
        self._target = 0
        for remove in self._cancel:
            remove()
        self._cancel.clear()

    def _needed(self, target: int, now: float) -> bool:
        owner = self._owner
        return (
            self.enabled and self._target == target
            and not owner._shutdown_requested and not owner.hass.is_stopping
            and bool(owner._listeners)
            and not (owner.config_entry and owner.config_entry.pref_disable_polling)
            and not (owner._circuit_open_until and owner._circuit_open_until.timestamp() > now)
            and not (owner.last_update_success and _caught_up(owner.data or {}, target))
        )

    def plan(self, start: float) -> None:
        """Never replay a missed deadline or start on setup/manual refresh."""
        target = aligned_target(start)
        if target is None:
            return
        self._target = target
        now = datetime.now(UTC).timestamp()
        for offset in (180, 360):
            due = target + POLL_PHASE + offset
            # A temporary source pause may end between the two deadlines.
            if due > now and self._needed(target, due):
                self._cancel.append(async_track_point_in_utc_time(
                    self._owner.hass, partial(self._run, target, due),
                    datetime.fromtimestamp(due, UTC),
                ))

    async def _run(self, target: int, due: int, _when: datetime) -> None:
        owner = self._owner
        async with owner._debounced_refresh.async_lock():
            now = datetime.now(UTC).timestamp()
            if not self._needed(target, now) or not due - 1 <= now <= due + 15:
                return
            slot: _StationSlot = owner.hass.data.setdefault(DOMAIN, {}).setdefault(
                "station_rechecks", {}
            ).setdefault(owner.station_id, _StationSlot())
            async with slot.lock:
                now = datetime.now(UTC).timestamp()
                if slot.due > due or not self._needed(target, now) or now > due + 15:
                    return
                if slot.due == due:
                    self._shared += 1
                else:
                    slot.due, slot.row = due, None
                    slot.row = await self._read()
                now = datetime.now(UTC).timestamp()
                if not self._needed(target, now) or not due - 1 <= now <= due + 20:
                    return
                if slot.row is None:
                    self._failed += 1
                    return
                self._accept(slot.row, now, target)

    async def _read(self) -> dict[str, Any] | None:
        """One bounded GET of the individual now asset. No STAC or retry loop."""
        owner = self._owner
        try:
            code = station_code(owner.station_id)
            if owner._session is None:
                return None
            url = f"https://{OGD_HOST}/{STAC_COLLECTION}/{code}/ogd-smn_{code}_t_now.csv"
            self._attempts += 1
            async with asyncio.timeout(5):
                body = await async_get_bytes(
                    owner._session, url, host=OGD_HOST, max_bytes=MAX_CSV_BYTES
                )
                row = await owner.hass.async_add_executor_job(owner._parse_station_csv, body)
                if not row:
                    return None
                measured = forecast_datetime(row.get("last_update"))
                if (measured is None or measured.timestamp() % PERIOD
                        or not 0 <= (datetime.now(UTC) - measured).total_seconds() < 3600):
                    return None
                temperature = row.get(SENSOR_TEMPERATURE)
                if temperature is not None and not -70 <= temperature <= 65:
                    return None
                return row
        except (HgtError, UpdateFailed, aiohttp.ClientError, TimeoutError, ValueError, TypeError, csv.Error):
            return None

    def _accept(self, primary: dict[str, Any], now: float, target: int) -> None:
        """Advance the official row without rolling back a newer temperature."""
        owner = self._owner
        previous = owner.data or {}
        stamp = app.stamp(primary)
        stored = 0 if previous.get("observation_source") == app.APP_SOURCE else app.stamp(previous)
        if stamp < max(stored, owner._ogd_floor):
            return
        if stamp == stored and previous.get("observation_source") == "ogd_station":
            # A confirmed row can restore availability after a transport error.
            # Never replace a complete station reading with an incomplete one.
            had_temperature = previous.get(SENSOR_TEMPERATURE) is not None
            if primary.get(SENSOR_TEMPERATURE) is None and had_temperature:
                return
            if owner.last_update_success and (had_temperature or primary.get(SENSOR_TEMPERATURE) is None):
                return
        saved = previous if previous.get("observation_source") == app.APP_SOURCE else (
            previous.get("temperature_override") or {}
        )
        row = app.combine(
            {**primary, "observation_source": "ogd_station"}, saved, owner._temperature_floor, now
        )
        before, after = _temperature_time(previous), _temperature_time(row)
        if after < before and owner.last_update_success:
            return

        # A manual refresh must see the validated station row, never the override.
        cache = get_current_weather_cache()
        key = f"station:{owner.station_id}:exact"
        if app.stamp(cache.get(key) or {}) <= stamp:
            cache.set(key, primary, ttl=target + PERIOD + POLL_PHASE - 10 - now)
        owner._ogd_floor = stamp
        owner._temperature_floor = max(owner._temperature_floor, after)
        owner._consecutive_failures = 0
        owner._circuit_open_until = None
        owner.data = owner._schedule_snapshot(row)
        owner.last_update_success = True
        owner.last_exception = None
        self._updated += 1
        self._newer_temperature += int(after > before)
        if _caught_up(row, target):
            self._caught_up += 1
            self.cancel()
        # async_set_updated_data would reschedule the regular ten-minute poll.
        owner.async_update_listeners()
