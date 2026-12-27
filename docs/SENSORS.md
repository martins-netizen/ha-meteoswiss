# Sensor reference

For **8.5.0**, see the [sunshine and solar forecast guide](FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes)
for the next full hour, the whole day and the Energy dashboard.
In [8.6.0b2](RELEASE_8.6.0b2.md), a [local horizon](PV_SHADING.md) changes
panel irradiance and yield. [Module temperature](FORECAST_SENSORS.md#electrical-production)
affects yield only. Both options use the existing forecast entities.

From [8.6.0b3](RELEASE_8.6.0b3.md), **Total PV yield (next hour)** includes
`plant_hourly_forecast` for today and the next four Swiss calendar days.
The sensor state still estimates the next full hour in kWh.

The measured sunshine sensor below reports minutes over a ten-minute interval.
The forecast sensors report hours of sunshine per day.

## Current contracts and 8.3.5 scope

Published b7 supplies the official measured-HGT, circular-wind, native metadata
and local warning/forecast clock contracts below. The
[canonical coordinator correction](COORDINATOR_CANONICAL_COMPLETION.md) changes
internal class placement and publishes calculated forecast HGT at Swiss
midnight, without a new sensor migration. It is approved and merged as #131;
its actual source is the separate stable packaging baseline.
[Cumulative release notes](RELEASE_8.3.5.md) and [dated evidence](RELEASE_EVIDENCE_8.3.5.md)
keep cumulative changes, source/package checks and publication distinct. Use the
[release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
for availability and [ordinary update guide](ACCEPTANCE_8.3.5.md) when choosing
the stable label. Accepted b3/b5/b6/b7 scopes are not reopened.

**HGT upgrade policy:** 8.3.5b3 includes the [recommended native cleanup](UPGRADING_8.3.5.md).
After confirmed removal, no unused HGT forecast archive remains. Current
forecasts and ordinary history continue. Published b2 itself keeps its historical
archive-and-keep behaviour. The existing explicit repair applies when obsolete
forecast statistics are found; completed cleanup does not need repeating.

This describes the current maintained code, not every feature in older upstream
releases. Keys are internal description keys, not fixed entity IDs. HA derives
entity IDs on first addition; retained entities keep their existing identity.
For setup use [GETTING_STARTED.md](GETTING_STARTED.md); existing users use [MIGRATION.md](MIGRATION.md).

## Weather entity

Current temperature, humidity, pressure, wind and precipitation follow the
chosen observation source: SwissMetNet measurements or explicitly selected
Open-Meteo modelled current weather. The Swiss station's qualitative condition
is independently modelled at its own catalogue coordinates/height; it never
borrows a different POI's forecast condition. Numeric observations remain
available if only that optional condition fails. See [source details](STATION_WEATHER_CONDITION.md).

Hourly/daily forecasts use **MeteoSwiss ICON Seamless via Open-Meteo**, refreshed
hourly, projected to up to 24 hours/five Swiss calendar days. For station entries
the legacy forecast point is HA's home location; for Open-Meteo entries it is the
existing configured base location. A deliberately
saved catalogue point overrides the weather forecast only; see
[the selection guide](FORECAST_LOCATION_SETUP.md). Weather/forecast scalars/HGT expose the
selected name, category and height locally. Measured current weather keeps the selected station; modelled AQ/pollen/UV
keep their base location, and a selected point cannot supply the current-weather
forecast fallback. See [the saved-location contract](SAVED_FORECAST_LOCATION.md). The warning postcode does not move the forecast. Native units are °C,
hPa, km/h and mm; HA converts weather attributes to the user's selected units.
Forecast failure returns an empty forecast while valid observations remain usable.

## Distinct forecast device

A [display correction](FORECAST_DISPLAY.md) places the eight scalars, HGT and a
new forecast weather entity on a named forecast device. Its current-hour values
are modelled ICON data for that point. The existing current-condition weather
entity stays on its station/base-source device and, for an explicit catalogue
selection, no longer exposes forecast features. Existing base entries retain
that interface for compatibility; forecast cards/actions can use the new entity
for an explicit source role. Existing IDs/options are preserved. This correction
is not included in published 8.3.0b1.

## Forecast summary sensors

Eight numeric entities expose today's and tomorrow's
maximum/minimum temperature, native full-day precipitation, and highest hourly
precipitation probability with matching time windows. Today's probability covers
current/upcoming hours; daily temperature/rain values describe the whole day.
See the [forecast sensor guide](FORECAST_SENSORS.md) for examples, missing-data
behaviour, attributes and the distinction from measured rainfall.

The [8.4.0 forecast device](RELEASE_8.4.0.md) also exposes hourly global and
diffuse solar radiation and a peak gust sensor with the hourly gust series for
a 24-hour window. See
[solar radiation and peak gusts](FORECAST_SENSORS.md#solar-radiation-and-peak-gusts)
for units, interval boundaries and chart data.

## Observation sensors

The integration polls at the configured interval (default/minimum ten minutes).
MeteoSwiss also updates the station files every ten minutes. Individual
measurements can arrive later. Values depend
on what the selected station actually measures.

| Key | Meaning | Native unit | Station parameter |
|---|---|---|---|
| `temperature` | Air temperature | °C | `tre200s0` |
| `humidity` | Relative humidity | % | `ure200s0` |
| `wind_speed` | Ten-minute mean wind | km/h | `fu3010z0` |
| `wind_direction` | Wind direction | ° | `dkl010z0` |
| `wind_gust` | Maximum one-second gust | km/h | `fu3010z1` |
| `pressure` | QFF sea-level pressure | hPa | `pp0qffs0` |
| `precipitation` | Latest available measured ten-minute amount | mm | `rre150z0` |
| `dew_point` | Measured dew point, with Magnus fallback | °C | `tde200s0` or calculation |
| `sunshine_duration` | Ten-minute sunshine total | min | `sre000z0` |
| `global_radiation` | Ten-minute mean global radiation | W/m² | `gre000z0` |
| `snow_depth` | Snow depth, if measured | cm | `htoauts0` |
| `foehn_index` | Foehn index, if measured | Code | `wcc006s0` |

Numeric observation descriptions normally have state class `measurement`.
**8.3.5 test-line wind metadata:** wind direction uses device class `wind_direction`
and state class `measurement_angle` only after verifying that Recorder can start
a circular series. Older arithmetic statistics are archived without deleting
rows; the entity ID stays the same. Preparation/conflicts leave the state class
unset and expose a status/repair notice. A zero wind speed means direction is
unknown; missing/invalid directions never become a false north. See
[wind history and chart migration](WIND_STATISTICS_MIGRATION.md).
Attributes
include `measurement_time`, `source_status` and `pending_rows`. Missing fields
stay unknown; a stale/failed whole source is unavailable. The station rain name
is **Precipitation (10 minutes)**, with `measurement_interval_seconds=600` and
`measurement_time` marking the interval's end. For example, end time 12:20
means the ten minutes ending at 12:20, even when downloaded at 12:35. It is
neither the rainfall since 12:00 nor a total for the previous whole hour.

For Open-Meteo current weather the name is **Precipitation (modelled interval)**.
Its amount covers `measurement_interval_seconds` (normally 900 seconds), not
an hourly total or a precipitation rate. An absent provider duration remains
unknown. It is not labelled as a measured ten-minute value. Names are bundled
in DE/EN/FR/IT; the `precipitation` unique key and existing entity IDs are stable.
Station-only parameters stay unknown when absent; archived hourly statistics
are not supplied for the alternative source.
Soil-temperature sensor descriptions are not part of the current platform.

### Completed hourly precipitation statistics

With Recorder loaded, the station importer stores completed-hour totals
separately from the ten-minute sensor's history.

To chart these totals, open **Settings → Tools → Statistics** and search for
`precipitation_hourly`. Find the row for your measurement station. Its ID
follows the pattern `meteoswiss:<station>_precipitation_hourly`, where `<station>`
stands for the lowercase station code. If the **Statistic ID** column is
hidden, try a wider screen. Copy the full ID into your **Statistics graph**
card under `entities`. Set `period: hour` and `stat_types: [mean]` to show
one amount per completed hour. A daily mean would average the hourly amounts.

The importer shifts interval ends to UTC interval starts, applies corrections
without duplicate hours and does not invent zeros for gaps. The archive looks
back 13 calendar months at initial import and normally weekly; the current-hourly
file is checked hourly. Existing mean/min/max metadata is retained; this is not
a cumulative `total_increasing` counter.

The importer hardening included in **8.3.5b6** validates canonical station assets and a
deduplicated maximum four-file plan, with a shared five-minute source/parser
wait budget. Valid completed files survive later failure as partial data;
partial status is not proof of every historical hour. The 13-month lookback
does not purge older statistics. See [failure and resource limits](PRECIPITATION_RESOURCE_BOUNDS.md).

### Removed derived running-hour sensor

`precipitation_current_hour` is retired before the first maintained beta release.
It was a local sum of already published intervals since the current hour began,
not an official completed-hour value or a rolling last-60-minutes amount. Data
publication delays caused repeated unknown states and missing intermediate
intervals could leave an unmarked partial sum. It is no longer calculated or
created. On setup/reload, only the retired entity belonging to that entry is
removed from the entity registry; no Recorder purge is performed. Existing
raw measurements, other entries, independently created Utility Meter helpers
and official archive statistics are not deleted. Review old dashboard and
automation references before updating; see [migration](MIGRATION.md).

## Apparent temperature in the shade

**New in [8.6.0b1](RELEASE_8.6.0b1.md).** This optional sensor is disabled by default.
On your MeteoSwiss **current weather** device, show disabled entities, open
**Apparent temperature in the shade** and enable it in the entity settings.
Add it alongside **Temperature** on your dashboard. You can use the standard
Home Assistant Entities card.

For example, with **8 °C** air temperature, **80%** relative humidity and
**18 km/h** wind, the estimate is **3.3 °C**. These figures are fictional.
Sun on your skin, clothing and shelter from the wind can change how you feel.

The integration calculates this estimate locally. It takes all three inputs
from one update of the selected current weather source. SwissMetNet provides
station measurements with a ten-minute mean wind speed. Open-Meteo provides
modelled current conditions when selected instead. The sensor never uses a
gust or a separate forecast location. It makes no extra requests and leaves
the original air temperature unchanged.

The [Bureau of Meteorology's Steadman approximation](https://www.bom.gov.au/info/thermal_stress/)
for shade uses air temperature `T` in °C, relative humidity `RH` in percent and
wind speed `v` at 10 m in m/s. The integration divides km/h by 3.6.

```text
Vapour pressure (hPa)  e = (RH / 100) × 6.105 × exp(17.27 × T / (237.7 + T))
Apparent temperature (°C) = T + 0.33 × e − 0.70 × v − 4.00
```

The sensor key is `apparent_temperature`. The attributes `calculated: true`
and `method: steadman_shade` identify the estimate. The sensor retains the
source's measurement time and status. A missing or invalid input gives
`unknown`. Zero wind is valid. The integration rejects non-finite inputs and
values outside −100 to 100 °C, 0 to 100% humidity or 0 to 500 km/h wind as
data errors. If the source fails, the sensor becomes `unavailable`.

## Pollen, air quality and UV

Modelled and measured pollen are user-facing environmental sensors. Both appear
under **Sensors** on their respective Home Assistant device pages, alongside the
other environmental values. After updating the integration, setup/reload also
corrects previously registered pollen entities from **Diagnostic** to **Sensors**;
their entity/unique IDs, history and personal settings are retained. Technical
cache and station-catalogue helpers remain under **Diagnostic**. This grouping
does not change whether a value is modelled or measured.

### Modelled pollen

| Description key | Pollen | Display thresholds, grains/m³ |
|---|---|---|
| `birch_pollen` | Birch | 10 / 50 / 200 |
| `alder_pollen` | Alder | 10 / 50 / 200 |
| `grass_pollen` | Grass | 5 / 20 / 50 |
| `mugwort_pollen` | Mugwort | 10 / 50 / 200 |
| `ragweed_pollen` | Ragweed | 5 / 20 / 50 |

Keys differ from some translation keys, such as `pollen_ambrosia`. These are
Open-Meteo AQ model values, not local measurements. The client selects the
actual current hour and refreshes every 30 minutes. Thresholds are the existing
display categories, not personalised medical advice. English compatibility
`level_name` values distinguish a valid zero (`None`) from missing data (`No data`).

### Air quality and optional UV

| Key | Meaning | Native unit |
|---|---|---|
| `pm25` | PM2.5 | µg/m³ |
| `pm10` | PM10 | µg/m³ |
| `nitrogen_dioxide` | NO₂ | µg/m³ |
| `ozone` | O₃ | µg/m³ |
| `uv_index` | Optional current modelled UV | Existing `UV Index` label |

AQ follows the same 30-minute coordinator. UV is requested separately; failure
makes only UV unavailable while valid AQ/pollen stays usable. A successful
response with a missing UV value remains unknown. It is not the daily
maximum UV. An empty/failed primary feed makes that family unavailable, while
valid individual zeros remain zero.

### Measured MeteoSwiss pollen

The separately selected pollen station refreshes hourly. Seven keys are supplied:
`ms_pollen_birch`, `ms_pollen_alder`, `ms_pollen_hazel`, `ms_pollen_beech`,
`ms_pollen_ash`, `ms_pollen_grass`, `ms_pollen_oak`. Their columns are `kabetuh0`, `kaalnuh0`,
`kacoryh0`, `kafaguh0`, `kafraxh0`, `khpoach0`, `kaquerh0`.

A public hourly pollen file and the OGD parameter inventory confirmed on
17 October 2026 that the source measures oak pollen. Ambrosia and mugwort are
not present in that hourly schema; their existing Open-Meteo entities remain
modelled. Older/partial CSVs without oak retain valid existing values and leave
only the missing oak value unknown. Existing six unique IDs stay unchanged;
oak adds one measured entity per integration entry, with DE/EN/FR/IT names.

Values are measured concentrations, with the compatibility `unit` attribute
`No/m³`. Attributes include `station`, `source`, `history_24h`, `last_update`.
History contains up to 24 source rows, not a guarantee of 24 consecutive hours.
These descriptions do not declare a new long-term-statistics state class or
silently migrate units. Missing individual counts stay unknown; a source older
than four hours is rejected on refresh.

## Daily heating degree days

The b3 cleanup provides `hgt_legacy_cleanup_required` while a temporary
HGT archive remains. The native confirmation removes that archive and its
metadata completely, then clears both the attribute and the cleanup notice.
The published 8.3.5b4 [measured OGD HGT feature](HGT_OGD_PLAN.md) adds a separate
`heating_degree_days_observed` unique-ID suffix. Its translated latest-day
sensor belongs to the existing measurement-station device, with `°C·d`, no
measurement state class and explicit UTC-day/source/statistic-ID attributes.
It is unavailable when the latest observed day is older than two UTC days,
future/current-day or the source/Recorder verification fails. Official external
statistics provide the separate daily/monthly/annual long-term history. This
feature is not in published b3 and does not alter the forecast below.

`heating_degree_days` is a **forecast-based HGT 12/20 estimate for today**.
The pre-stable correction advances its registered value and daily mean at
Swiss midnight using the retained snapshot, without waiting for another poll.
Its existing availability and no-LTS policy remain. See the
[local HGT clock](FORECAST_SENSORS.md#calculated-hgt-follows-the-swiss-day).
Historical published b2 adds
`hgt_statistics_status` and `forecast_statistics_archive`. Compatible older
statistics are retained under `sensor.meteoswiss_hgt_forecast_archive_<registry_id>`
using the same metadata row; Core then recomputes and clears the resolved
state-class Repair. The live forecast keeps its original identity and never
regains a measurement state class. Published b1 does not include this archival
step. B3 and later instead use the explicit cleanup policy above.

**Published 8.3.5b1 metadata correction:** the current source omits the HGT measurement
state class. Current values, IDs and ordinary history continue, and existing
statistic rows are retained; new forecasts no longer enter measured long-term
statistics. Existing HGT statistics charts stop gaining points. Published stable
8.3.4 retains the earlier declaration. See the [metadata review and history
boundary](SENSOR_METADATA.md). The b2 archival fix resolves the
live-sensor state-class Repair by retaining old statistics separately, not by
pretending the forecast is a measurement.
At a forecast daily mean of at most 12 °C, the result is **20 minus that mean**;
above 12 °C it is zero. A mean of 10 °C gives 10 °C·d, not 2 °C·d. Missing or
invalid temperatures stay unknown. Attributes identify the forecast/calculation;
the native unit is °C·d.

There is no measured seasonal accumulation entity. The obsolete forecast-only
`season_hgt` registry entity is removed if present. This does not instruct users
to purge historical data; consumers of that old entity need migration review.
Season helpers in `calc.py` are not a persisted HA seasonal counter.

## Warning sensors

| Description key | On means |
|---|---|
| `any_alert` | At least one active, non-outlook warning |
| `critical_alert` | An active warning at level 3 or higher |
| `upcoming_alert` | A published, non-outlook warning with a future start |

All three expose active `alerts`, separate `upcoming_alerts`, counts,
`next_alert_start`, `last_successful_update`, `data_status`, and the four-language
`warning_labels` catalogue. A failed source is not off or an all-clear. Original
numeric types/levels and provider text remain intact.

The postcode feed carries weather and natural-hazard warnings. Avalanche (8)
and flood (11) warnings are processed by these same sensors when supplied for
the selected postcode. They do not require the inactive standalone SLF/BAFU
modules. A custom dashboard or automation can still exclude these families
with its own filters. See [scope and official source](WARNING_CODES.md#natural-hazard-scope).

Use the [verified catalogue](WARNING_CODES.md#numeric-warning-families):
**0 is Wind; 4 is Slippery Roads.** Severity is a separate number from 1 to 5.
The critical sensor's threshold is not a universal threshold for an awning.
Own automations need availability, severity, timing and relevant-family rules.
Warning sources refresh every ten minutes. Each warning entity owns its next
validity-boundary callback, which updates the registered state between provider
polls without another HTTP request. This is not a second-by-second poll.
See [the state-clock contract](WARNING_STATE_CLOCK.md).

## Shared diagnostics and inactive modules

`meteoswiss_stations_map` is the shared catalogue helper's unique ID, not a fixed
entity ID: station count, GeoJSON and catalogue status. It is not another weather
station and can stay disabled. `meteoswiss_cache_stats` is the shared cache
helper's unique ID. Existing entity names can differ. Integration diagnostics
download a redacted technical summary.

**8.3.5 test-line diagnostic naming:** both helper entity names and shared device
labels are translated in DE/EN/FR/IT. Personal names, IDs, areas, aliases and
enabled/disabled choices stay intact. Their technical string states and
attributes remain unchanged; [compatibility and tests](DIAGNOSTIC_TRANSLATIONS.md).
The [Cache Statistics guide](USAGE.md#cache-statistics-what-the-numbers-mean)
explains hit rate, lookups, expiry and why these are not API-request counters.

**8.3.5 test-line diagnostic defaults:** newly registered station-catalogue and cache
helpers start disabled. Existing registry choices remain unchanged, including
enabled helpers. To use a helper, open its entity settings under
**Settings → Devices & services → Entities**, include disabled entities in the
filter and enable it. This does not enable another weather station or change
the source configuration. Ordinary weather, warning, forecast, pollen and air
quality entities remain enabled by default. The virtual device groups are
marked as services; their existing IDs and manufacturer/model labels remain.
See [the scope and regression evidence](DIAGNOSTIC_DEFAULTS.md). This development
change is not part of published stable 8.3.3.

Camera/radar, standalone SLF and standalone BAFU clients were inactive
placeholders in 8.2.0 and created no additional entities. The 8.3 runtime
removes those unused files. Avalanche/flood warnings supplied through the
postcode feed remain supported. Standalone river-gauge measurements and full
avalanche-bulletin products remain outside this integration's supported scope;
a separately installed radar integration is unaffected.
