# Coordinator examples for contributors

To add a dashboard value, first find the coordinator that owns its data.
A hiking destination changes the weather and solar forecasts. Current
observations, warnings and pollen still use their own sources.
See [architecture](ARCHITECTURE.md) and [sensors](SENSORS.md).

**Historical context.** The [coordinator placement review](COORDINATOR_CANONICAL_COMPLETION.md)
covers the nine classes in the source reviewed for #131. The
[release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases),
[cumulative notes](RELEASE_8.3.5.md) and [dated evidence](RELEASE_EVIDENCE_8.3.5.md)
document publication separately. Version 8.5.0 adds an optional coordinator
for solar panels.

## Choose the existing data family

The integration defines ten coordinator classes in
[coordinator.py](../custom_components/meteoswiss/coordinator.py).
[hgt_ogd_coordinator.py](../custom_components/meteoswiss/hgt_ogd_coordinator.py)
re-exports the same measured heating degree day class for compatibility.
Setup stores entry-owned instances in [typed runtime data](../custom_components/meteoswiss/runtime_data.py).
It chooses one current-weather provider. The hourly rain import and its
archive use two instances of one class when Recorder is available.

| Class | What it provides | Normal refresh | Who uses it |
|---|---|---|---|
| `MeteoSwissDataUpdateCoordinator` | Latest measured temperature, wind and ten-minute rain at the observation station | Configured interval, default and minimum 600 seconds | Station weather entity and observation sensors |
| `OpenMeteoDataUpdateCoordinator` | Modelled current conditions at the configured base | Same current-weather interval | Alternative current-weather entity and sensors |
| `MeteoSwissForecastCoordinator` | ICON predictions for the selected destination or the base | Hourly | Weather forecasts, daily summaries, sunshine, radiation, gusts and calculated heating degree days |
| `PanelForecastCoordinator` | Optional irradiance for each distinct panel orientation at the forecast location | Hourly | Panel sensors and, with capacity configured, electrical production estimates and the Energy dashboard |
| `MeteoSwissStationConditionCoordinator` | Modelled condition at the weather station’s coordinates and height | Normally 600 seconds, sooner at a provider interval boundary | Station weather icon. A failed request leaves numeric observations intact. |
| `MeteoSwissAlertsCoordinator` | App v3 warnings for the independently configured postcode | 600 seconds | Warning entities and validity windows |
| `MeteoSwissPollenCoordinator` | Measured pollen at the chosen pollen station | Hourly | Pollen measurement sensors |
| `OpenMeteoPollenCoordinator` | Modelled pollen, air quality and optional UV at the base | 1,800 seconds | Air quality, pollen and UV sensors |
| `MeteoSwissHourlyPrecipitationCoordinator` | Completed rain hours for the observation station | Current files hourly, recent and historical files every seven days with a thirteen-month lookback | Station-specific Recorder statistics |
| `MeteoSwissHgtCoordinator` | Official daily, monthly and annual heating degree days for the observation station | Six hours after verified success. Transient failures retry after a minute, backing off to 15 minutes. | Last observed day and station-specific histories |

A refresh can return a cached observation. Reading from the cache does not
extend its expiry. Keep measurement time, retrieval time and refresh interval
distinct. See [source and time contracts](ARCHITECTURE.md#sources-and-time)
and [polling options](ARCHITECTURE.md#polling-and-options-migration).

## Example: consume one existing forecast, without another request

A consumer receives the entry instead of creating another client, cache or
poller. This minimal read illustrates ownership, not the full entity lifecycle:

```python
from .runtime_data import MeteoSwissConfigEntry


def forecast_snapshot(entry: MeteoSwissConfigEntry):
    coordinator = entry.runtime_data.forecast_coordinator
    if coordinator is None or not coordinator.last_update_success:
        return None
    return coordinator.data
```

An actual entity must also enforce its applicable freshness/missing-field
contract and register/clean up listeners through HA. See
[weather.py](../custom_components/meteoswiss/weather.py),
[forecast sensor entities](../custom_components/meteoswiss/sensor.py) and
their [real registration/rollover tests](../tests/test_forecast_summary_entities.py).
The eight forecast sensors derive values from the same snapshot. They do not
request ICON once per sensor or turn a missing probability into zero.

## Example: exercise a source without a Home Assistant coordinator

For an offline test, pass a session with mocked responses and coordinates
from an independent synthetic fixture. Keep the fixture separate from Home
Assistant settings. The caller owns the session.

```python
from aiohttp import ClientSession

from .forecast import IconForecastClient


async def read_icon_source(
    session: ClientSession, *, latitude: float, longitude: float
):
    client = IconForecastClient(latitude, longitude, session)
    return await client.async_get_data()
```

The client makes a request through the supplied session. A real session would
send the coordinates to Open-Meteo. Normal entities use the entry’s coordinator.
Source errors hide response contents and cancellation propagates.
See [ICON client tests](../tests/test_forecast_client.py),
[alternative-current tests](../tests/test_openmeteo_client.py),
[measured-pollen tests](../tests/test_measured_client.py) and
[modelled-pollen/AQ/UV tests](../tests/test_pollen_openmeteo_client.py).

## Example: distinguish missing data from an outage

| Scenario | Expected result and example evidence |
|---|---|
| The station file ends with an incomplete row. | Keep the latest valid observation and its real measurement time; do not mark old data as newly measured. An expired observation eventually fails freshness. See [observation-gap tests](../tests/test_observation_gaps.py). |
| Warning request fails, then recovers. | Warning availability fails and subsequently recovers; the outage is not an empty all-clear. A successfully validated empty feed is different. See [warning/lifecycle tests](../tests/test_reliability.py). |
| Measured pollen contains a valid zero but another species is absent. | Zero remains zero; the missing species remains unknown while a valid source stays available. A source-wide failure is unavailable. See [measured-pollen tests](../tests/test_measured_client.py). |
| AQ is valid but the optional UV request fails. | AQ/pollen stay usable; UV is unavailable. A valid UV response without a number instead yields unknown. UV value/status use the same AQ cache result and original 1800-second TTL. See [UV/TTL tests](../tests/test_pollen_openmeteo_client.py) and [entity semantics](../tests/test_uv_availability.py). |

## Example: import and correct a completed rain hour

Suppose a test CSV contains 0.4 mm for the hour ending at 07:00 UTC.
The statistic starts at 06:00 UTC and has a mean, minimum and maximum of
0.4 mm. A correction to 0.7 mm updates the same station and hour.

The identifier follows the pattern
`meteoswiss:<station_id>_precipitation_hourly`. Use the identifier from the
[Recorder adapter](../custom_components/meteoswiss/precipitation_recorder.py).
Each station keeps its own history. The parser returns the start and amount.
The adapter queues the import. A queued import can still be awaiting a database
commit.

If one archive file fails, keep valid files and report a partial import. If
all data is invalid, fail the update and queue nothing.
The hardened source/importer first enforce a canonical, deduplicated four-file
plan and one 300-second source/parser-wait budget. Prior completed values can
be queued as partial data after expiry; a cancelled import cannot queue a late
parser result. Partial status does not certify every file/hour. See
[the resource contract](PRECIPITATION_RESOURCE_BOUNDS.md). Recorder is optional;
setup creates the two import instances only when it is loaded. Because external
statistics have no entity listener, setup retains entry-owned listeners to keep
these coordinators polling and removes them on unload. Do not add another
background loop. See [setup ownership](../custom_components/meteoswiss/__init__.py),
[source/adapter boundary tests](../tests/test_precipitation_boundaries.py),
[real Recorder semantics](../tests/test_precipitation_semantics.py) and
[source/import regressions](../tests/test_precipitation_sources.py).

## Extending one family

Keep transport/parsing in the relevant source client and HA scheduling,
cache/availability and listener ownership in the real coordinator. Reuse
the HA-owned session, fixed HTTPS destinations and enforced response limits.
Test the affected source contract plus meaningful HA failure/recovery and
reload/unload behaviour. Do not return fabricated zeros or suppress
cancellation, expose coordinate URLs in errors, create duplicate pollers, or
change retained entity/statistic identities to simplify a refactor.

Canonical placement closes one specific layout finding. The station
observation coordinator still contains source-processing logic; canonical
definitions alone are not a complete Silver/Gold or architectural-purity claim.

## Route an explicitly confirmed catalogue point

The [saved-location contract](SAVED_FORECAST_LOCATION.md) supplies versioned
encode/decode and resolve_forecast_target helpers. Setup resolves a saved
selection offline, then passes its latitude, longitude and optional elevation
to the weather forecast coordinator. The optional panel coordinator uses
the same target. To check this routing in a test, pass a confirmed synthetic
selection and a session with mocked responses.

```python
async def selected_forecast_example(session, confirmed_location):
    from .forecast import IconForecastClient
    from .forecast_location_config import encode_forecast_location, resolve_forecast_target

    saved = encode_forecast_location(confirmed_location)
    target = resolve_forecast_target({"forecast_location": saved}, None, None)
    client = IconForecastClient(
        target.latitude, target.longitude, session, elevation=target.elevation
    )
    return await client.async_get_data()
```

Require an explicit selection, even if there is only one search result. This probe creates no HA entry or session.
Known height is sent explicitly; absent height leaves automatic DEM active.
Warnings, observations and modelled AQ/pollen are not rerouted by this helper.
The implemented HA flows own confirmed persistence and user-visible reconfiguration;
see [the selection guide](FORECAST_LOCATION_SETUP.md).
