"""App v3 failures cannot clear a registered warning or refresh its timestamp."""

import json
from datetime import timedelta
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
WIND = {"warnType": 0, "warnLevel": 3, "text": "Wind"}


@pytest.mark.parametrize("payload", [CLEAR, {}, {"warnings": None}, {"warnings": []}])
def test_clear_v3_and_legacy_empty_envelopes(payload):
    assert MeteoSwissAlertsAPI()._parse_alerts(payload, "9997") == []


@pytest.mark.parametrize(
    "payload",
    [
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
