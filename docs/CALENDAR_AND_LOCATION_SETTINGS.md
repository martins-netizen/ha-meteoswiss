# Calendar-day forecasts and one location-settings dialog

Choose the forecast for tomorrow’s hike while keeping your weather station,
pollen station and warnings at home. Start with
[the settings below](#change-any-or-all-three-locations).
See [how to restore the previous point](FORECAST_LOCATION_SETUP.md#existing-entry)
when you return.

## What the corrections address

The integration keeps the forecast destination separate from your other
locations. It also uses Swiss calendar days for daily forecasts. When clocks
go back, tomorrow’s forecast can include 25 hours. Both occurrences of the
repeated hour count.

[Version 8.3.0](RELEASE_8.3.0.md) introduced the calendar correction and the
shared **Configure** form. Since 8.3.2, **Reconfigure** opens the same form.
The October test record below documents the original correction.

## Change any or all three locations

Open **Settings → Devices & services → MeteoSwiss → Configure** on your entry.

| Setting | What to do for the hike |
|---|---|
| **Weather station** | Keep the station near home for measured temperature, wind and rain. If you use Open-Meteo for current weather, leave the base coordinates unchanged. |
| **Pollen monitoring station** | Keep the station where you want pollen counts measured. |
| **Forecast location** | Choose **Search by postcode, place or point of interest** and enter the destination. |
| **Postcode for warnings** | Keep the four-digit postcode for your home area. Check warnings for the route separately. |

Submit the search, select a result and check the category and elevation.
On the confirmation page, review the destination and your home settings.
Leave **Search again** off and submit to save. Cancelling before you finish
discards the pending changes. You can retry a failed source check.

**Solar forecasts follow the weather forecast.** If you rely on a production
estimate for your roof, keep the forecast location at the panels. To change
only the stations or warnings, choose **Keep the current location** under
**Forecast location**. Submitting that form applies your edits immediately.

With station observations, Home Assistant’s home location is the base for
modelled air quality, modelled pollen, optional UV and the default forecast.
With Open-Meteo current weather, the base is the pair of coordinates you enter.
Choosing a forecast destination leaves these base settings intact.

Existing entity IDs, user names, unknown saved settings and individual legacy
polling intervals are retained. A loaded entry reloads once through its existing
listener; no HA Core restart is needed just to apply a location change.
Automatically generated entry/device labels follow the new station. Personal
names are preserved, so review any name that explicitly mentions the old place.
Old technical IDs may still contain the old station name.

**What happens to history if you change the weather station?** Observation
entities continue their existing history with readings from the new station.
Previous readings stay as recorded. Each station has a separate archive of
completed rain hours. A chart linked to the original archive keeps showing
that station until you select the new archive.

The config entry ID is retained. If a present config-entry unique ID represents
the old observation/postcode combination, it is updated with a deliberate
observation/postcode change to keep duplicate detection correct. Entity unique
IDs are retained. Duplicate entries and concurrent edits are rejected without
partially applying the pending settings.

## Complete Swiss calendar days

Aligned native daily aggregates remain preferred. For a daily bucket with
mismatched Swiss boundaries, the source now aggregates the same ICON response's
complete local calendar day:

- Consecutive midnights in Swiss local time span 23, 24 or 25 physical hours.
- Temperature samples start at the first midnight and stop before the next.
  High, low and mean use all expected hourly samples, including both repeated
  autumn hours. These are hourly-sampled predictions, not finer-resolution
  measured extrema.
- Rain and probability describe the preceding hour: exclude the first
  midnight's bucket and include the next midnight's bucket.
- Completeness is checked separately for each field. A missing, invalid or
  gapped temperature/rain/probability field remains unknown independently;
  zero and negative temperatures remain valid. No missing aligned native field
  is silently replaced by a different basis.

One existing ICON request includes **25 past hours** alongside the **120-hour
rolling forecast**. The client validates at most 145 hours and returns only the
current/future 120 hours; elapsed hours are used internally for whole-day
coverage. There is no additional coordinator, source, cache or polling schedule.
Daily scalars, HGT and the forecast weather entity share the normalized daily
result. Scalar attributes `aggregation` (`provider_daily` or
`hourly_calendar_day`) and `day_hours` identify the basis.

See the provider's [time and timezone parameters](https://open-meteo.com/en/docs)
and [MeteoSwiss model documentation](https://open-meteo.com/en/docs/meteoswiss-api).
The selected model remains `meteoswiss_icon_seamless`.

## Focused HA checks after the new package is announced

**Historical test protocol, October 2026.** The original scenario kept
measurements at the station and selected a different forecast point.
On 24 October, the model’s fixed-offset daily interval did not cover both
midnights of 25 October, a 25-hour day. The original beta left tomorrow’s
high, low and rain unknown. The checks below document the correction.
For the earlier acceptance record see the [8.3.5 guide](ACCEPTANCE_8.3.5.md).
For normal use, [change the forecast location](FORECAST_LOCATION_SETUP.md#existing-entry)
without repeating this protocol.

1. Keep the existing test-system backup and entry. Confirm the new installed
   version; the old b2 package does not contain these changes.
2. Open the gear and check that weather station, measured-pollen station,
   forecast action and warning postcode appear together, with retained defaults.
3. Change all three, begin a forecast search, then cancel. Reopen settings:
   every previous choice must remain.
4. Confirm a deliberate test-station change while keeping pollen and forecast;
   verify new observations, correct station/device labels, existing IDs and
   independent predictions for the selected destination. Then restore the intended station through
   the same dialog. Review any station-specific archive card separately.
5. Exercise a confirmed combined change and forecast reset. Retained custom
   names and individual intervals must survive; no duplicate entry should appear.
6. For an available complete clock-change day, check high, low, rain and HGT
   with their aggregation attributes. Missing source hours must remain unknown,
   not zero. Do not recreate a historical date in the live system for this test;
   deterministic regressions cover both spring and autumn transitions.

The operator's successful **HA 2026.10.3 existing-beta test** is recorded
separately from automated compatibility tests and acceptance of these new
corrections. No stable release, HACS default-catalogue admission or official
Silver/Gold tier is established by this source change alone.

## Validation of this source change

**Historical validation, October 2026.** Both local environments used Python **3.14.8**.

| Home Assistant | Regression result |
|---|---|
| Minimum **2026.8.3** | **1,440 passed + 53 subtests passed** |
| Current local **2026.10.3** | **1,440 passed + 53 subtests passed** |

Both reports retain **99.97671%** combined line/branch coverage: **3,355/3,356
lines and 938/938 branches**. All existing strict module gates pass, including
100% line/branch coverage for the flow, forecast client and scalar summary.
The existing four excluded lines and the previous thresholds are unchanged.
The one uncovered constant line is unchanged. Four complete **178-key**
translations match, English equals strings.json, and Ruff checks pass for the
changed Python files. The unchanged CI matrix still covers 2026.8.3/2026.10.1;
that is distinct from the local 2026.10.3 run and the operator’s beta test.

Regressions include same-form defaults, independent/combined location changes,
retry/cancel/no-partial-write behaviour, duplicate and concurrent edits, all four
languages, forecast reset and one real HA unload/reload preserving entities and
user names while changing station readings. Calendar fixtures cover 23/25-hour
spring/autumn days, a post-transition 24-hour day still misaligned with the
response offset, complete elapsed-today coverage, both repeated autumn hours,
midnight rain attribution, independent missing fields and genuine zero values.
The operator subsequently confirmed the b3 calendar-day values and shared
station changes, followed by positive b4 acceptance. Those reports are separate
from the original local test counts above; see [readiness](RELEASE_READINESS.md).

During original correction preparation, a fresh provider request could not be verified:
the API hostname failed to resolve for both the existing request and the
history-enabled request. This is not evidence that the operator’s provider is
down. This old preparation-host limitation is not a current diagnosis of the operator connection.
