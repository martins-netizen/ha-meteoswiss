"""App v3 failures cannot clear a registered warning or refresh its timestamp."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from test_entity_warning_contracts import NOW, fixed_clock, installed_entities
from test_warning_state_clock import advance, states

from custom_components.meteoswiss.alerts import (
    METEOSWISS_APP_API_URL,
    MeteoSwissAlertsAPI,
)
from custom_components.meteoswiss.binary_sensor import ALERT_SENSOR_DESCRIPTIONS
from custom_components.meteoswiss.const import DOMAIN

CLEAR = json.loads(
    (Path(__file__).parent / "fixtures/warnings_v3_clear.json").read_text()
)["response"]
ACTIVE_SAMPLE = json.loads(
    (Path(__file__).parent / "fixtures/warnings_v3_active.json").read_text()
)
ACTIVE = ACTIVE_SAMPLE["response"]
CAPTURED = datetime.fromisoformat(ACTIVE_SAMPLE["received_utc"])
WIND = {"warnType": 0, "warnLevel": 3, "text": "Wind"}


@pytest.mark.parametrize("payload", [CLEAR, {"warnings": []}])
def test_explicit_empty_warning_list(payload):
    assert MeteoSwissAlertsAPI()._parse_alerts(payload, "9997") == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"warnings": None},
        {**CLEAR, "warnings": None},
        {"error": "failed"},
        {"status": 503},
        {"unrecognised": []},
        {"warningsOverview": []},
        {k: v for k, v in CLEAR.items() if k != "warnings"},
        {**CLEAR, "error": "failed"},
        {"warnings": WIND, "errors": ["failed"]},
        {"warnings": None, "success": False},
        {"warnings": [], "unexpected": "failed"},
        {"warnings": [], "warningsOverview": [{"warnType": 0, "warnLevel": 3}]},
        {"warnings": [], "warningsOverview": "failed"},
        {**CLEAR, "forecast": "failed"},
    ],
)
def test_ambiguous_warning_response_is_unavailable(payload):
    with pytest.raises(ValueError):
        MeteoSwissAlertsAPI()._parse_alerts(payload, "9997")


@pytest.fixture
def warning_feed(hass, installed_entities, aioclient_mock):
    coordinator = installed_entities.runtime_data.alerts_coordinator
    ids = {
        description.key: er.async_get(hass).async_get_entity_id(
            "binary_sensor",
            DOMAIN,
            f"{DOMAIN}_{installed_entities.entry_id}_{description.key}",
        )
        for description in ALERT_SENSOR_DESCRIPTIONS
    }

    async def refresh(**response):
        aioclient_mock.clear_requests()
        aioclient_mock.get(METEOSWISS_APP_API_URL, **response)
        await coordinator.async_refresh()
        return states(hass, ids)

    return coordinator, ids, refresh


@pytest.mark.parametrize(
    ("failure", "attempts"),
    [
        ({"json": {"error": "failed"}}, 1),
        ({"json": {"message": "unknown"}}, 1),
        ({"json": {"warnings": "broken"}}, 1),
        ({"text": "{"}, 1),
        ({"status": 429}, 4),
        ({"status": 503}, 4),
        ({"exc": TimeoutError()}, 4),
    ],
)
async def test_wind_warning_failure_and_clear(
    freezer, warning_feed, aioclient_mock, failure, attempts
):
    coordinator, _, refresh = warning_feed
    assert await refresh(json={**CLEAR, "warnings": [WIND]}) == {
        "any_alert": "on", "critical_alert": "on", "upcoming_alert": "off"
    }
    assert coordinator.last_successful_update == NOW
    freezer.move_to(NOW + timedelta(seconds=10))
    with patch(
        "custom_components.meteoswiss.retry.asyncio", SimpleNamespace(sleep=AsyncMock())
    ):
        assert set((await refresh(**failure)).values()) == {"unavailable"}
    assert len(aioclient_mock.mock_calls) == attempts
    assert not coordinator.last_update_success
    assert coordinator.last_successful_update == NOW

    freezer.move_to(NOW + timedelta(seconds=20))
    assert set((await refresh(json=CLEAR)).values()) == {"off"}
    assert coordinator.last_update_success
    assert coordinator.last_successful_update == NOW + timedelta(seconds=20)


async def test_outage_suppresses_upcoming_start_and_recovery_honours_expiry(
    hass, freezer, warning_feed, aioclient_mock
):
    _, ids, refresh = warning_feed
    start = NOW + timedelta(seconds=30)
    end = NOW + timedelta(seconds=60)
    payload = {
        "warnings": {
            **WIND,
            "validFrom": start.timestamp() * 1000,
            "validTo": end.timestamp() * 1000,
        }
    }
    assert (await refresh(json=payload))["upcoming_alert"] == "on"
    await refresh(json={"error": "failed"})
    await advance(hass, freezer, start)
    assert set(states(hass, ids).values()) == {"unavailable"}
    assert (await refresh(json=payload))["critical_alert"] == "on"
    await advance(hass, freezer, end)
    assert states(hass, ids)["critical_alert"] == "on"
    await advance(hass, freezer, end + timedelta(microseconds=1))
    assert set(states(hass, ids).values()) == {"off"}
    assert len(aioclient_mock.mock_calls) == 1


async def test_active_response_with_overview_and_outlook(hass, freezer, warning_feed):
    """A real active warning can lack text. A provider outlook is not an alert."""
    coordinator, ids, refresh = warning_feed
    freezer.move_to(CAPTURED)
    assert set(ACTIVE) == set(CLEAR)
    assert await refresh(json=ACTIVE) == {
        "any_alert": "on", "critical_alert": "on", "upcoming_alert": "off"
    }
    assert coordinator.last_successful_update == CAPTURED
    assert [(a.warn_type, a.warn_level, a.outlook) for a in coordinator.data] == [
        (3, 3, False), (8, 3, False), (0, 3, True)
    ]
    assert coordinator.data[1].description == ""
    assert coordinator.data[2].to_sensor_state() == "outlook"
    attrs = hass.states.get(ids["any_alert"]).attributes
    assert attrs["active_alerts_count"] == 2
    assert attrs["upcoming_alerts_count"] == 0
    assert [(r["warn_type"], r["warn_level"]) for r in attrs["alerts"]] == [
        (r["warnType"], r["warnLevel"]) for r in ACTIVE["warningsOverview"]
    ] == [(3, 3), (8, 3)]
    assert attrs["alerts"][1]["valid_to"] == "2026-12-31T16:00:00+00:00"


@pytest.mark.parametrize("invalid", [
    {**ACTIVE, "error": "failed"},
    {**ACTIVE, "warnings": []},
    {**ACTIVE, "warnings": None},
    {**ACTIVE, "warnings": [ACTIVE["warnings"][0], {"warnType": 8}]},
])
async def test_full_warning_feed_failure_and_recovery(freezer, warning_feed, invalid):
    coordinator, _, refresh = warning_feed
    freezer.move_to(CAPTURED)
    assert (await refresh(json=ACTIVE))["critical_alert"] == "on"
    freezer.move_to(CAPTURED + timedelta(seconds=10))
    assert set((await refresh(json=invalid)).values()) == {"unavailable"}
    assert coordinator.last_successful_update == CAPTURED
    freezer.move_to(CAPTURED + timedelta(seconds=20))
    assert (await refresh(json=ACTIVE))["critical_alert"] == "on"
    assert coordinator.last_successful_update == CAPTURED + timedelta(seconds=20)
    freezer.move_to(CAPTURED + timedelta(seconds=30))
    assert set((await refresh(json=CLEAR)).values()) == {"off"}
    assert coordinator.last_successful_update == CAPTURED + timedelta(seconds=30)


@pytest.mark.parametrize("ambiguous", [{}, {"warnings": None}, {**CLEAR, "warnings": None}])
async def test_ambiguous_empty_after_active_warning(freezer, warning_feed, ambiguous):
    coordinator, _, refresh = warning_feed
    freezer.move_to(CAPTURED)
    assert (await refresh(json=ACTIVE))["critical_alert"] == "on"
    freezer.move_to(CAPTURED + timedelta(seconds=10))
    result = await refresh(json=ambiguous)
    assert set(result.values()) == {"unavailable"}
    assert not coordinator.last_update_success
    assert coordinator.last_successful_update == CAPTURED
    freezer.move_to(CAPTURED + timedelta(seconds=20))
    assert set((await refresh(json=CLEAR)).values()) == {"off"}
    assert coordinator.last_successful_update == CAPTURED + timedelta(seconds=20)
