# Forecast sensors

Planning tomorrow’s hike? Open **Settings → Devices & services → MeteoSwiss**
and select the forecast device for your destination. Check the hourly weather
for the hours you plan to walk. Check the [chance of rain](#what-does-an-80-probability-mean),
[peak gusts](#solar-radiation-and-peak-gusts) and [expected sunshine](#sunshine-and-photovoltaic-module-planes).
Changing the forecast leaves your warning area unchanged.

## What you get

The [eight daily summary sensors](RELEASE_8.3.0.md) give you four values each
for today and tomorrow. They share the ICON request with the weather forecast,
the calculated heating degree days (HGT) and the
[solar radiation and gust sensors](RELEASE_8.4.0.md).

| Sensor | Today | Tomorrow | Unit |
|---|---|---|---|
| Maximum temperature | Whole-day forecast maximum | Whole-day forecast maximum | °C |
| Minimum temperature | Whole-day forecast minimum | Whole-day forecast minimum | °C |
| Precipitation | Whole-day forecast amount | Whole-day forecast amount | mm |
| Highest hourly precipitation probability | Current and upcoming hours | All hours tomorrow | % |

At 14:25, today’s forecast rain amount includes the morning, even if the rain
has already passed. The probability sensor considers the current and remaining
hours. Use the hourly forecast to judge conditions during the hike itself.
All times below are Swiss local time.

A Swiss calendar day can have 23, 24 or 25 hours. If the provider’s day does
not match the local day, the integration uses all hours from midnight to
midnight. A gap leaves the affected value unknown. The `day_hours` and
`aggregation` attributes show the day length and whether a value came from
the daily summary (`provider_daily`) or the hourly forecast
(`hourly_calendar_day`). See [how clock changes work](CALENDAR_AND_LOCATION_SETTINGS.md).

The source is **MeteoSwiss ICON Seamless via Open-Meteo**.
Use [Configure](FORECAST_LOCATION_SETUP.md) to change the forecast point.
For a saved catalogue point, `forecast_location` identifies the place,
category and elevation. See [saved locations](SAVED_FORECAST_LOCATION.md)
and [getting started](GETTING_STARTED.md).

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

From 8.5.0, **Expected sunshine duration today** and **Expected sunshine
duration tomorrow** show hours of sunshine. Today’s `daily_forecast` covers
up to five Swiss calendar days. These estimates use the usual ICON request.
You can use them without solar panels.

**Check the forecast location before estimating rooftop production.** If you
selected a hiking destination, [switch back to the location of your panels](FORECAST_LOCATION_SETUP.md#existing-entry).
The optional solar forecast and the Energy dashboard use the same point as
the weather forecast.

1. Open **Configure** on the existing entry and turn on **Forecast irradiance
   on PV modules**.
2. A *plane* is a group of panels with the same tilt and direction. Enter
   **Module tilt A** from horizontal and **Module azimuth A** clockwise from
   north. Repeat for plane B.
   The defaults are 10° tilt for both planes, with A facing east (90°) and B
   west (270°).
3. For one roof face, enter the same tilt and direction for both planes and
   leave B’s installed capacity blank. Identical orientations share one
   hourly Open-Meteo request. For two different orientations, each has its
   own request.

The **irradiance** sensor shows mean solar power on the panels this hour
in W/m². Its `hourly_forecast` spans 24 hours. **Irradiation** is the energy
per square metre over the day in kWh/m². The `daily_forecast` covers up to
five calendar days. A partial day has no total.

### Electrical production

Enter **Installed module capacity A (kWp)** and, if needed, **Installed module
capacity B (kWp)**. Use the rated DC power for each plane. A blank or zero
capacity leaves the sunlight forecast available and excludes that plane from
electrical production.

With temperature correction off, set **System losses (%)** for both planes.
Enter 0–100% or leave the field
blank for 14%. The optional **Inverter output limit (kW)** caps the combined
output after losses. Leave it blank or enter zero for no limit. Select
**Keep the current location** if the point already matches your
panels and submit the form.

**Optional [local shading profile](PV_SHADING.md).** Leave the profile
blank to keep the original calculation. With a profile, enter only system
losses that remain after local shading. The 14% default has no specified
shade share. The same local correction applies to irradiance, PV yield
and the Energy dashboard.

**Optional hourly module temperature.** Enable **Adjust PV yield for
module temperature** to account for heating and cooling. This works with
or without a shading profile. The settings apply to both orientations.

1. Enter the signed Pmax temperature coefficient in %/°C from the module
   datasheet. For example, enter −0.35 for a 0.35% loss per degree above
   25 °C. Values from −1 up to, but excluding, 0 are supported.
2. Enter the module height above ground in metres. Keep **Free airflow
   behind modules** on for open racks. Turn it off for restricted airflow.
3. Enter **Remaining system losses (%)** explicitly. Include inverter,
   cables and other unmodelled losses. Exclude temperature and any shading
   already accounted for by the profile. This replaces the ordinary loss
   setting. Turn off temperature correction to use that setting again.

The integration adds air temperature and wind speed to the existing
hourly request per distinct orientation. It estimates module temperature
from the irradiance on each plane after any local shading. The temperature
factor changes electrical production only. The shared inverter limit
applies last. The energy sensors report the remaining percentage in
`loss_percent` and set `temperature_correction` to true while active.

For each preceding hour, the model averages the instantaneous 2 m air
temperatures and 10 m wind speeds in m/s at the two UTC boundaries.
Missing inputs leave a gap in daytime yield. Zero irradiance still means
zero yield. The [Faiman model for crystalline silicon](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/general-information/data-sources-calculation-methods_en)
uses U₀ / U₁ of 26.9 / 6.2 for free airflow or 20 / 3.2 for restricted
airflow. [Wind at module height](https://www.mdpi.com/1996-1073/8/6/5159)
is approximated by multiplying 10 m wind speed by (height / 10)⁰·².
The calculation uses hourly plane averages. Individual row temperatures,
roof turbulence and thermal lag can differ from this estimate.

**Example for a single roof face.** At 14:25, you want to know how much
electricity your roof could generate between 15:00 and 16:00. Suppose the
forecast for a 4.0 kWp array averages 500 W/m² for that hour. That is half the
reference irradiance of 1,000 W/m². With 10% losses and no inverter limit,
the estimate is **4.0 kW × 0.50 × 0.90 × 1 h = 1.80 kWh**.
Actual production can vary as shade and panel temperature change.

| At 14:25 | What the forecast covers |
|---|---|
| **Total PV yield (next hour)** | 15:00–16:00. This is the second value in `hourly_forecast`, which starts at 14:00. |
| **Total PV yield (today)** | The entire calendar day, including estimates for the hours already past. |
| Individual plane yields | Production after losses, before the shared inverter limit. |

Production estimates are in kWh. The 24-hour series starts with the current
hour. The daily series covers up to five days. A combined hour needs a value
from every plane with a positive capacity. Missing hours leave gaps and
incomplete days have no total. A night-time forecast of zero is valid.

From [8.6.0b3](RELEASE_8.6.0b3.md), **Total PV yield (next hour)** also exposes
`plant_hourly_forecast` for a dashboard without a production meter. It
uses the same cached, combined forecast as the Energy dashboard, including
configured corrections and the shared inverter limit. No extra requests
or Energy dashboard settings are needed. The existing `hourly_forecast`
still spans 24 hours.

The additional series starts at Swiss midnight today and ends at midnight
after the fifth calendar day. Each row has ISO 8601 `start` and `end` times
with UTC offsets and a `value` in kWh (`plant_hourly_forecast_unit`).
Use the offset to distinguish the two autumn hours. There are 119, 120
or 121 rows. Missing intervals, including any beyond the available
forecast, have a null value. Check entity availability before using
the series. Earlier hours remain estimates. Both hourly series are
excluded from Recorder history.

To show the forecast alongside measured production, open **Settings →
Dashboards → Energy** and edit the existing solar production entry. Under
**Solar production forecast**, select the checkbox for your MeteoSwiss
entry once and save. The checkbox may show the entry’s custom name.
If you configured two module planes, MeteoSwiss combines their forecasts.
To change their tilt, azimuth or capacity, edit the MeteoSwiss settings.
In Home Assistant 2026.12, **Add forecast** starts a separate Forecast.Solar setup.

Keep your inverter or meter as the source of measured energy. Without a
meter you can still use the sensors in automations or on a
[regular dashboard](../examples/forecast-dashboard/README.md).

## What does an 80% probability mean?

Suppose you plan to finish your hike by noon. **Highest hourly precipitation
probability tomorrow** shows **80%**. Open the sensor and check `peak_start`
and `peak_end`. If the peak is **14:00–15:00**, the 80% applies to that hour.
Check the morning hours separately. They may still have rain in the forecast.

Adjacent hours tied for the highest probability form one window.
`peak_periods` lists all tied windows, while `peak_start` and `peak_end`
describe the first. A complete series with a maximum of 0% has no peak time.
Missing or invalid hours produce `unknown`.

[Open-Meteo's hourly convention](https://open-meteo.com/en/docs) assigns
precipitation probability to the **preceding hour**. A row stamped 15:00 covers
14:00–15:00. Tomorrow's 00:00 row closes today's last hour. The calculation uses
physical UTC hours and Swiss calendar boundaries, including 23-/25-hour days.
Local times carry UTC offsets to distinguish repeated hours.

## Attributes and availability

Find entities under **Settings → Devices & services → MeteoSwiss**. Inspect
attributes in **Settings → Tools → States**. The table below covers the
eight daily summary sensors. Entity IDs vary with language and personal names.

| Attribute | Meaning |
|---|---|
| `value_type` | Always `forecast`, distinguishing predictions from observations. |
| `forecast_date` | Target date in Swiss local time. |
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

Look for **Heating degree days 12/20 today (forecast)** on the forecast
device. For the last measured day, look for **Heating degree days 12/20
last observed day** in the [station data](HGT_OGD_PLAN.md).

At midnight Swiss time, the sensor selects the new day’s mean temperature
from the saved forecast. This works across clock changes and even when
polling is disabled. A missing mean leaves the new value unknown.
The HGT sensor follows the success of the last forecast update. The
three-hour limit for the eight daily summary sensors applies separately.

See the [calculation history](COORDINATOR_CANONICAL_COMPLETION.md) and
[clock tests](../tests/test_forecast_hgt_state_clock.py) for technical details.

## Cards, automations and history

To show the rain forecast on a dashboard, add the highest hourly precipitation
probability sensor to an entity card. A template can show `peak_start` and
`peak_end` or list all tied windows from `peak_periods`. Check
`has_value(entity_id)` before formatting numbers and handle an empty list.

The eight daily sensors use `forecast_<metric>_<day>` as internal keys.
The day is `today` or `tomorrow`. The metric is `maximum_temperature`,
`minimum_temperature`, `precipitation` or `probability`. Choose the entity
from your forecast device to get its actual Home Assistant ID.

Recorder history shows how the prediction changed. The target day changes
at midnight, so these sensors have no measurement or total state class.
For measured rainfall, use the [official hourly statistics](SENSORS.md#completed-hourly-precipitation-statistics).
For weather cards and `weather.get_forecasts`, see
[which entity to use](FORECAST_DISPLAY.md).
