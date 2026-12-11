# Forecast sensors

**Guide version:** 1.12 · **Updated:** 26 November 2026

The daily summaries have been available since [8.3.0](RELEASE_8.3.0.md).
[8.4.0](RELEASE_8.4.0.md) includes the two solar radiation sensors, the
24-hour peak gust sensor and the corresponding hourly series.

## What you get

Eight daily summary sensors make the location forecast available to ordinary
HA cards and automations. The hourly solar and wind outlooks are described below. They belong to
the named forecast device alongside HGT and a separate forecast weather entity,
retaining IDs and personal names. Names ship in
English, German, French and Italian. No extra integration, API key or second
forecast request is needed.

| Sensor | Today | Tomorrow | Unit |
|---|---|---|---|
| Maximum temperature | Whole-day forecast maximum | Whole-day forecast maximum | °C |
| Minimum temperature | Whole-day forecast minimum | Whole-day forecast minimum | °C |
| Precipitation | Whole-day forecast amount | Whole-day forecast amount | mm |
| Highest hourly precipitation probability | Current and upcoming hours | All hours tomorrow | % |

These are **predictions**, not measured daily records. Today's temperature
extremes may already have occurred. Today's rainfall prediction includes the
elapsed part of the day; it is not the amount still expected or already measured.
Native aligned daily fields supply those three full-day values. They are never
reconstructed from only the remaining rolling hours.

**Complete Swiss calendar days:** Open-Meteo’s native daily buckets use one
fixed UTC offset per response. If such a bucket does not match the Swiss
midnight-to-midnight period, the source derives the affected day from complete
hourly coverage of the **23, 24 or 25 physical hours** of that Swiss day. The
same request includes the elapsed part of today. Daily scalar values, HGT and
the weather entity share the validated result. Missing/invalid/gapped fields
remain unknown independently, and zero remains zero. Attributes `aggregation`
(`provider_daily` or `hourly_calendar_day`) and `day_hours` distinguish the basis.
These are hourly-sampled model aggregates; no finer-resolution extrema are
claimed. For the original b1/b2 limitation and its correction see
[calendar-day behaviour](CALENDAR_AND_LOCATION_SETTINGS.md).

The source remains **MeteoSwiss ICON Seamless via Open-Meteo**, at the existing
forecast location. An explicitly saved catalogue point routes these sensors and calculated HGT; local forecast_location attributes identify
its name, category and height. The translated setup/Configure dialog selects it; see [the selection guide](FORECAST_LOCATION_SETUP.md)
and [saved-location contract](SAVED_FORECAST_LOCATION.md). Warning postcode,
forecast location and observation station
have distinct purposes; see [getting started](GETTING_STARTED.md).

## Solar radiation and peak gusts

The forecast device also provides these sensors:

| Sensor | State | Additional data |
|---|---|---|
| Global solar radiation this hour | Mean total shortwave radiation on a horizontal surface, W/m² | Hourly forecast for 24 hours |
| Diffuse solar radiation this hour | Mean diffuse part of that radiation, W/m² | Hourly forecast for 24 hours |
| Peak wind gust over 24 hours | Highest hourly gust in the 24-hour window, km/h in native units | Hourly forecast and the earliest hour reaching the maximum |

At 14:25 the radiation state describes the 14:00–15:00 interval. The window
starts at 14:00 and spans 24 elapsed hours. When the clocks change, the window
can end at a different local clock hour the next day.
A missing value for that interval gives an unknown state. Night-time zero is a
valid forecast. The photovoltaic forecast below uses module-plane irradiance
and installed capacity to estimate electrical production.

For a chart or automation, read the sensor's `hourly_forecast` attribute.
It contains one row per hour with `start`, `end` and `value`. Radiation values
are in W/m² and gust values use the fixed `hourly_forecast_unit` of `km/h`,
regardless of the unit selected for the peak sensor state. Missing samples have
a null value and the series is excluded from Recorder. The gust sensor state
reports its peak when all 24 hours have valid gust data. Its `peak_start` and
`peak_end` locate the peak hour.
Hourly gusts are also available through Home Assistant's `weather.get_forecasts` action.
Station gust and radiation sensors continue to report observations.

These forecasts share the existing hourly ICON Seamless request and the
forecast location selected in the integration. The solar fields and gusts use
the [Open-Meteo MeteoSwiss ICON data](https://open-meteo.com/en/docs/meteoswiss-api).

## Sunshine and photovoltaic module planes

In development, the forecast device shows expected sunshine today and tomorrow
in hours. Today's sensor has a `daily_forecast` series with up to five
calendar days. The regular ICON request includes the sunshine fields.

To add photovoltaic module forecasts, enable **Forecast irradiance on PV
modules** under **Configure**. Enter the inclination from horizontal and the
compass bearing of each module face. The defaults are 10° with bearings 90°
(east) and 270° (west). Both forecasts use the configured weather forecast
location.

Each plane supplies an irradiance sensor in W/m² with `hourly_forecast`
for 24 physical hours starting with the current clock hour and an irradiation
sensor in kWh/m² with `daily_forecast` for up to five calendar days.
Today's total includes model values for the elapsed part of the day. Partial
days have a null value. Open-Meteo projects the direct light onto the module
surface using the solar position and adds diffuse and reflected light.
The module forecasts have their own hourly requests, one per distinct
orientation and tilt.

### Electrical production

To enable the electrical forecast, enter the **Installed module capacity
(kWp)** for each applicable plane in the same configuration dialog. Use the
total DC nameplate capacity of the modules assigned to that plane. A plane
with a blank or zero capacity still provides its irradiance forecast.

**System losses (%)** accepts values from 0 to 100 and applies to both planes.
Leaving it blank uses a 14% loss assumption. An optional **Inverter output
limit (kW)** caps the combined hourly production. Individual plane forecasts
include the configured losses and give the contribution before the shared
inverter cap. The estimate reuses the existing irradiance forecast. Tree or
chimney shade and module temperature can only be reflected in the fixed loss
setting.

The forecast device provides electrical production in kWh for the next full
clock hour and for today, per plane and for the combined system. At 14:25 the
next-hour state covers 15:00–16:00. The `hourly_forecast` attribute begins with
14:00–15:00 and spans 24 physical hours. The `daily_forecast` attribute gives
values for up to five complete Swiss calendar days. Today's estimate includes
forecast values for the elapsed hours. The combined forecast uses planes
with a configured capacity and requires each of them to have a value for the
interval. Incomplete intervals have a null value and a valid night-time zero
remains zero.

To show the forecast alongside measured production, open **Settings →
Dashboards → Energy**, edit the existing solar production entry, and choose
**MeteoSwiss** under **Solar production forecast**. The solar production
entry uses your inverter or energy meter for measured energy. The forecast
sensors are also available in regular dashboards and automations.

## What does an 80% probability mean?

The sensor contains the highest **single hourly probability** in its period.
It is not the probability of rain at any time during the entire day, an average,
or a probability obtained by combining hourly values. Today considers the
current and later hours, so an elapsed morning peak drops out in the afternoon.

The matching time appears in attributes. State `80` with
`peak_start: 2026-10-23T14:00:00+02:00` and
`peak_end: 2026-10-23T15:00:00+02:00` means **80% between 14:00 and 15:00**.
It does not promise rain starts at 14:00. Adjacent equally high hours form one
window. Separate equally high windows are all retained in `peak_periods`;
`peak_start`/`peak_end` describe the first one. A complete series with 0% returns
numeric zero and no peak time. Missing or invalid hours produce `unknown`.

[Open-Meteo's hourly convention](https://open-meteo.com/en/docs) assigns
precipitation probability to the **preceding hour**: a row stamped 15:00 describes
14:00–15:00. Tomorrow's 00:00 row closes today's last hour. The calculation uses
physical UTC hours and Swiss calendar boundaries, including 23-/25-hour days.
Local times carry UTC offsets to distinguish repeated hours.

## Attributes and availability

Find entities under **Settings → Devices & services → MeteoSwiss**. Inspect
attributes in **Settings → Tools → States**. Entity IDs depend on your HA
language and personal renaming; the internal keys below are stable.

| Attribute | Meaning |
|---|---|
| `value_type` | Always `forecast`, distinguishing predictions from observations. |
| `forecast_date` | Target date in Europe/Zurich. |
| `forecast_period` | `full_day`, or `remaining_hours` for today's probability. |
| `source` | MeteoSwiss ICON Seamless via Open-Meteo. |
| `fetched_at` | Snapshot retrieval time in UTC, not model issuance time. |
| `expected_hours`, `valid_hours` | Probability interval coverage for the stated period. |
| `coverage_complete` | Whether every expected probability interval is valid. |
| `peak_start`, `peak_end` | First maximum-probability window, or null. |
| `peak_periods` | All maximum-probability windows as `{start, end}` pairs. |

An available source with a missing field produces `unknown`. A failed source,
missing retrieval timestamp, snapshot older than three hours, or retrieval time
more than ten minutes in the future produces `unavailable`. Old peak times are
not carried into an unavailable state. HA may omit unavailable attributes;
templates should handle their absence.

The existing coordinator refreshes hourly. Local timers update remaining-hour
selection, midnight rollover and the age boundary without network requests.
Unloading the entry removes those listeners.

## Calculated HGT follows the Swiss day

Calculated **HGT 12/20 today (forecast)** is a separate entity on the forecast
device. Approved source #131 publishes its registered value and
`daily_mean_temperature` at Swiss midnight, rather than waiting for the next
hourly source update. It selects the new day from the existing daily snapshot
using `Europe/Zurich`, independently of the server or HA display timezone and
with the actual 23-/25-hour clock-change days.

One entity-owned local callback is active after the entity is added with a
successful nonempty snapshot. A source update replaces it; failed/empty data
cancels it, successful recovery schedules it again, and removal cancels it.
An invalidated queued callback cannot publish or rearm after removal. The
clock also works when entry polling is disabled and makes no provider request.

The HGT sensor retains its existing coordinator-success availability; the
three-hour scalar-sensor age limit described above is not newly applied to it.
Its HGT 12/20 formula, IDs, unit, lack of a statistics state class and explicit
obsolete-archive cleanup remain. It is still a forecast, not official measured
HGT. A missing new-day mean produces the existing missing-value result rather
than repeating yesterday as a fresh observation. See the
[source-correction record](COORDINATOR_CANONICAL_COMPLETION.md) for the
reproduced defect and validation boundary. Native
[registered-state regressions](../tests/test_forecast_hgt_state_clock.py) cover
the local clock and its lifecycle on the supported Core fixtures.

## Cards, automations and history

Use an ordinary entity card or numeric-state condition with the numeric sensor.
A template can show probability plus `peak_start`/`peak_end`; use `peak_periods`
to display every tied window. Check `has_value(entity_id)` before formatting
numbers, and handle an empty peak list.

Keys are `forecast_<metric>_<day>`, where `<day>` is `today`/`tomorrow` and
`<metric>` is `maximum_temperature`, `minimum_temperature`, `precipitation` or
`probability`. Unique IDs include the config-entry ID. Reloads retain entity
IDs; no retained observation, weather or statistic ID is changed.

These sensors have **no measurement/total state class**. Their target date moves
at midnight and predictions change during the day; they must not become measured
daily totals or long-term rainfall statistics. Normal Recorder history can show
how a prediction changed. For measured rainfall use the
[official hourly statistics](SENSORS.md#completed-hourly-precipitation-statistics).
In the released display correction, forecast cards/actions for an explicit
catalogue selection use the new forecast weather entity. The original weather
entity retains current conditions and its ID. Without a catalogue selection,
its legacy forecast interface remains available; see [migration](FORECAST_DISPLAY.md).
