# 8.3.0b2 — forecast display test prerelease

**Prepared candidate:** 24 October 2026. This file does not establish publication
or practical HA acceptance. Use only the explicitly announced GitHub prerelease.

This community fork builds on LNKtwo/ha-meteoswiss and retains its MIT licence
and attribution. It is not an official MeteoSwiss product.

## Why this follow-up

In the 8.3.0b1 test, selecting a station or point of interest worked.
The device and combined weather row still showed the observation station’s
name for the destination forecast.
This package contains the reviewed display separation from PR #61, source
**781ba3a41fafc2e8dd5bc5f867f55c646c4a2412**, plus the b2 version fields.
Its 36 other component files, HACS metadata and workflows match that source.
It keeps the earlier location/POI, forecast-sensor and architecture work.

## Distinct places and source roles

- **Current-condition device:** retains the station/base-source values and
  original weather entity. SwissMetNet readings are observations; the optional
  Open-Meteo current source remains modelled current conditions.
- **Named forecast device:** the name includes the selected place. The
  English, German, French and Italian versions group the eight existing
  forecast values, daily HGT and a separate forecast weather entity here.
- **Forecast weather entity:** the current model hour and hourly and daily
  predictions all use ICON for the selected point. Missing model fields stay
  empty. The original weather entity retains the observations.

The forecast group reuses the existing HGT device identity. The update retains
entity IDs, unique IDs, statistic IDs, custom names, settings and areas.
An older entity ID may still include the previous place name. A custom name
takes precedence over an automatic label. Changing the location updates this
entry’s forecasts without creating a separate history for each place.

## One change for forecast cards and actions

After an explicit catalogue choice, the original current-condition weather
entity **does not advertise forecast features**. In a forecast card or
`weather.get_forecasts` action, select the new weather entity from the named
forecast device. Keep the original station entity for current readings.
The [display and migration guide](FORECAST_DISPLAY.md) shows the exact steps.

Without a catalogue selection, the original combined weather interface remains
available for compatibility. The new forecast entity is available there too,
labelled as the base location. No dashboard or automation is rewritten.

## What keeps its meaning

ICON Seamless remains supplied through Open-Meteo; this is no model change or
accuracy guarantee. All projections reuse the existing forecast coordinator
and snapshot: no extra forecast request, cache or poller. Forecast selection
affects ICON weather/scalars/HGT, not observation, warning postcode, measured
pollen station or modelled AQ/pollen/UV base location. App v3 warnings retain
their independent verified-code/postcode feed.

The clock-change limit is unchanged: fixed-offset native daily buckets that
do not span the exact Swiss calendar day are withheld. Around **25 October
2026**, temperature/rain/HGT daily values can be `unknown` while hourly
forecasts remain usable. Complete hourly probability windows keep their
correct UTC-offset timestamps. No fabricated zero or partial-day estimate.

In this beta, the catalogue accepts the provider’s place name and postcode.
Other language variants of the same name may be missing. See the
[current search guide](FORECAST_LOCATION_SETUP.md) for newer releases.

## Install and check only in the existing temporary HA

Keep its existing entry and backup. After actual publication, refresh the
already-added fork in HACS and explicitly download **8.3.0b2**, then restart
HA once. Confirm the loaded version and the named forecast group before
changing a test card. The [focused b2 protocol](ACCEPTANCE_8.3.0b2.md) covers
the changed display, retained IDs, point changes/reset and remaining b1 checks.
Completed clean-install/restore evidence is retained; no blanket new 24-hour
wait is introduced. A source outage alone is not a demonstrated regression.

This is a **test prerelease**, not stable promotion or HACS default-list
admission. Stable **8.2.0** remains Latest; 8.3.0b1 and earlier tags are retained.
Minimum HA stays **2026.8.3**, CI **2026.8.3 / 2026.10.1**, with local testing
also on **2026.10.2**. No official Silver/Gold tier is claimed.

## Recovery

Record the prior HACS version and chosen locations before testing. Return the
forecast to the original base coordinates explicitly if that is the desired
context. To recover the exact former test installation, restore its retained
backup. Downloading the preceding 8.3.0b1 alone retains saved point data, but
restores its ambiguous combined display and lacks the new forecast weather
entity. Cards/actions changed to that new entity must target the old entity
again or be restored from backup. Do not delete the integration or purge history.
Stable 8.2.0 uses its earlier base-location routing, not the saved catalogue POI.
