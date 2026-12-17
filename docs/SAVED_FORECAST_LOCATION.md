# Saved forecast location and ICON routing

Use **Configure** to [choose or restore your forecast location](FORECAST_LOCATION_SETUP.md#existing-entry).
Home Assistant saves the selection with the existing entry. You can leave
its storage files alone. The [release record](RELEASE_READINESS.md)
documents earlier checks.

## What a selected location means

Suppose you have selected a point on tomorrow’s hiking route. After a
restart, the forecast still refers to that destination. The measurements and
warnings you configured for home remain there.

| Data | Location |
|---|---|
| Hourly and daily weather, sunshine, radiation, gusts and calculated heating degree days | Selected forecast point, including its catalogue elevation when available |
| Optional panel irradiance and production, including the Energy dashboard estimate | Same forecast point. For a home solar forecast, select the location of your panels. |
| Weather observations and completed rain hours | Your observation station |
| Alternative Open-Meteo current weather | The coordinates entered for current weather |
| Modelled air quality, pollen and optional UV | Your base coordinates |
| Measured pollen | Your pollen monitoring station |
| Warnings | Your independently chosen warning postcode. Check warnings for the hiking route separately. |

To verify the selection, open the forecast weather entity. Its
`forecast_location` attribute shows the selected name, category and
catalogue elevation when available. At the base location this attribute
is absent. The original station weather entity keeps reporting current
conditions for the station. See [how to choose the right card](FORECAST_DISPLAY.md).

A forecast change preserves your Home Assistant home coordinates, existing
entity and unique IDs, custom names and history. The forecast history follows
the entry as you switch destinations.

## Offline, versioned selection contract

forecast_location_config.py serializes the immutable selection from the
[catalogue source](FORECAST_LOCATION_CATALOGUE.md) into the entry-data key
forecast_location. Its schema is version 1 and its named CRS is EPSG:4326:

- Fixed provider and source URL; point type and opaque ID together.
- Original name, WGS84 latitude/longitude and optional altitude_masl.
- Station abbreviation only for station points; four ASCII postcode digits
  only for postcode points. A point ID is never converted into a warning code.
- Raw catalogue SHA-256 and original aware retrieval timestamp, normalized to UTC.

The decoder validates the exact key set, version, role constraints, text limits,
finite numeric coordinates/heights, WGS84 bounds, hash and timestamp. Boolean
coordinates, unknown versions, injected URLs, missing keys and malformed fields
are rejected privately. The hash identifies the downloaded bytes; it does not
cryptographically authenticate a provider record.

Ordinary setup and reload read this saved selection **without fetching the
catalogue**. A temporary catalogue outage cannot move an already selected point.
An entry without a `forecast_location` key uses its base coordinates.
For station observations these come from Home Assistant’s home location.
For modelled current weather they come from the configured coordinates.
Older entries fall back to Home Assistant independently for each missing
coordinate. Polling migration leaves the selection alone.

If the saved selection is invalid, weather and solar forecasts for that entry
are unavailable. Current observations, warnings and pollen retain their own
availability. Diagnostics distinguish `legacy`, `catalogue` and `invalid`.

To recover, open **Configure**. Choose a new forecast point or **Use the base
coordinates again**, then confirm. This reloads the entry without deleting it.
Version 8.2.0 ignored the added key, so a downgrade to that version used
the original base even after a destination had been saved.

## Height and request/cache identity

The [Open-Meteo API documentation](https://open-meteo.com/en/docs) describes
elevation as the target height for statistical downscaling and explicitly
supports mountain peaks. Apply the finite catalogue altitude in metres,
including real zero and negative heights. If the catalogue height is missing,
omit elevation and retain the provider's automatic DEM selection. Never send
elevation=nan: that would disable downscaling rather than request automatic
height. Keep the existing cell_selection default and explicit
models=meteoswiss_icon_seamless. This is not adoption of processed OGD/App
local-forecast products or an accuracy guarantee.

Legacy/automatic-height requests retain the existing v3 coordinate cache key.
An explicit-height request uses a v4 key containing the coordinates **and the
normalized requested height**. Different heights and automatic-height requests
cannot share a cached response. Equivalent int/float heights can share the same
request; names, IDs and catalogue hashes do not change the forecast payload and
are not cache dimensions. Cache TTL, failure/circuit handling, optional startup,
polling and borrowed-session ownership remain unchanged.

## Privacy, validation and remaining work

Local HA entity metadata identifies the selection. Downloaded diagnostics
redact the entire saved object in both data and options, including unexpected
nested fields. Only fixed status and elevation-mode labels are exported. Logs
and formatted source/storage errors include no selected names, coordinates,
point IDs, altitude, hashes or payloads. Existing source destination, TLS,
redirect, response-size and retry protections remain in force.

Regression tests cover JSON round trips for all point roles, missing/zero/
negative height, invalid selections, exact request parameters, elevation cache
isolation, both current-weather providers, real HA setup/reload/unload,
forecast-service output, local metadata, private diagnostics and recovery after
a corrected selection.

**Historical source check, 23 October 2026.** The
[dated provider probe](evidence/selected_forecast_location_2026-10-23.json)
at 18:42:00 UTC returned 120 hourly rows and daily aggregates for a postal
point and three points of interest using their catalogue heights.
The original record preserves the public catalogue details. This checked
request compatibility. Forecast accuracy and the operation of a particular
Home Assistant installation were outside its scope.

For the historical implementation and acceptance records, see the
[coordinator review](COORDINATOR_CANONICAL_COMPLETION.md) and the
[8.3.5 guide](ACCEPTANCE_8.3.5.md).
