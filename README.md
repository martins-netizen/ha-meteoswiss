# MeteoSwiss for Home Assistant — maintained fork

<img src="custom_components/meteoswiss/brand/icon.png" alt="MeteoSwiss community integration" width="96" height="96">

See current observations from a Swiss weather station, check forecasts
and warnings, and plan when to use solar power. You can also track pollen
and air quality. The interface is available in English, German, French
and Italian. Setup requires no API key or terminal commands.

## Start here

| What do you want to do? | Where to start |
| --- | --- |
| Install MeteoSwiss for the first time | [Step-by-step setup](docs/GETTING_STARTED.md) |
| Update an existing installation | [Check your version and keep your entry](docs/GETTING_STARTED.md#updating-an-existing-installation) |
| Switch from another repository | [Migration guide](docs/MIGRATION.md) |
| Show weather and solar forecasts | [Dashboard examples in English and German](#forecast-dashboard) |
| Find out why a reading is missing | [Data sources, settings and troubleshooting](docs/USAGE.md) |

## Release status

**For everyday use**, choose the [latest stable release](https://github.com/martins-netizen/ha-meteoswiss/releases/latest).
The [8.6.0 guide](docs/RELEASE_8.6.0.md) covers station measurement times,
apparent temperature in the shade and five days of hourly PV estimates.

**For testing**, [8.6.1b3](docs/RELEASE_8.6.1b3.md) checks a late station
file again after three minutes and, if needed, after six. This applies
when you [use a backup for station readings](#when-station-readings-are-late).
Your choice from 8.6.1b2 carries over. App temperature remains optional.

Check the [release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
for available downloads. The [changelog](CHANGELOG.md) lists changes by
version, including work awaiting publication.

## Installation and updates

For 8.6.0 and 8.6.1b3, use **Home Assistant Core 2026.12.2 or newer**.
First make and verify a full backup. Keep a downloaded copy and your
backup emergency kit safe. Back up an external Recorder database separately.

- **First installation** — Open **Settings → Marketplace** and search for
  **MeteoSwiss**. Check that the source is `martins-netizen/ha-meteoswiss`.
  Install the stable release and follow the setup prompts. If the repository
  is missing, [add it from its link](docs/GETTING_STARTED.md#if-the-repository-is-not-listed).
- **Update from this repository** — Check the installed version. Open
  **Settings → Updates**, install the update and restart Home Assistant
  when prompted. Keep your existing entry. Check your sensors, charts and
  automations afterwards.
- **Change settings** — Open **Settings → Devices & services → MeteoSwiss
  → Configure**. New station entries refresh every ten minutes. Existing
  entries retain their saved interval. The dialog has no interval field.

If you need to go back, [restore your verified backup](docs/RELEASE_8.6.0.md#restore-the-previous-version).
A restore can undo later changes.

<a id="when-station-readings-are-late-861b2"></a>

## When station readings are late

A delayed station file can leave a gap in your temperature chart. This
beta lets you choose whether to use a second official open data (OGD)
file and, as a last resort, a newer temperature from the MeteoSwiss app.

For a MeteoSwiss station on the ten-minute schedule, open **Configure →
Backup for station observations (experimental)**.

| Choice | What reaches the existing sensors, charts and automations |
| --- | --- |
| Off (default) | Only the individual station file. |
| Compare the OGD backup only | The same readings as Off. You can see the comparison with the all-station file in diagnostics. |
| Use the OGD backup | The station file first, then a newer reading from the official all-station file or a complete row for the same time if temperature is missing. |
| Use the OGD backup and app temperature if needed | Both OGD sources first. If both lack the expected temperature, the app can supply a newer **temperature only** for the same station. |

**Upgrading from 8.6.1b1?** If you enabled both switches, you keep
**Use the OGD backup**. Select the last option to allow app temperature.

To check a reading, open the station temperature sensor in **Developer
tools → States**. Look at `measurement_time` (UTC) and `observation_source`
(`ogd_station`, `ogd_aggregate` or `app_station`). An app reading expires
30 minutes after measurement. An official temperature takes over when
it catches up.

On the weather entity, use `temperature_observation_source` and
`temperature_measurement_time` when present. The ordinary attributes can
still describe older OGD readings for wind and humidity.

For example, a regular check at 16:29 expects the 16:20 measurement.
If the station file still shows 16:10, the integration checks the
all-station file. In the last mode it also checks the app if both files
lack the expected temperature. Each backup file is requested at most
once per ten-minute window. A manual refresh does not trigger a backup
request.

**New in 8.6.1b3.** With either live backup option, a delayed
station file gets up to two extra checks. For example, after 16:29 the
integration checks again at 16:32 and, if needed, 16:35. The next regular
poll stays at 16:39. Only the individual station file is checked again.
A newer backup temperature keeps its original measurement time and expiry.
[How the checks work](docs/STATION_TEMPERATURE_RESERVE.md#station-rechecks).

Earlier gaps stay visible. The app cannot supply wind, humidity or rain
to this integration. Hourly rainfall totals come from a separate file.
[Read about source checks, limits and recovery](docs/STATION_TEMPERATURE_RESERVE.md).

## Four places: what each one is used for

| Location | What it controls |
| --- | --- |
| Home or base | Modelled air quality, pollen and optional UV. This is also the default forecast location. |
| Pollen station | Measured pollen concentrations. |
| Weather station | Measured temperature, wind and rain. The [weather symbol](docs/STATION_WEATHER_CONDITION.md) is modelled for that station. |
| Forecast location | Hourly and daily weather, sunshine duration, solar radiation, forecast heating degree days and optional PV production. |

The **warning postcode** selects the warning area independently. Searching
for a forecast by postcode leaves your warnings unchanged. For station
observations the base is your Home Assistant home. If you choose the
Open-Meteo model for current weather, the coordinates you enter set the base.

**Planning a hike?** [Change the forecast location](docs/FORECAST_LOCATION_SETUP.md#existing-entry)
to see hourly weather for your destination. Current station readings stay
at home. Check warnings for the trail separately. Each entry has one
forecast point, so changing it also moves its PV forecast. Keep the point
at your panels if you rely on the home production estimate.

## Forecast dashboard

**Both complete dashboards require the [Button Card frontend extension](https://github.com/custom-cards/button-card)
(`custom:button-card`), even without PV.** It powers the interactive 24-hour
forecast and the card for solar radiation and gusts. You can use the 5-day
forecast and either sunshine table with built-in Home Assistant cards alone.

Choose a complete dashboard or individual cards. Replace the example
entity IDs with those on your MeteoSwiss forecast device. Both previews
use the same fictional data.

| Language | Setup and YAML | Preview |
|---|---|---|
| English | [Dashboard guide and cards](examples/forecast-dashboard/README.md) | [English preview](examples/forecast-dashboard/preview.png) |
| Deutsch | [Anleitung und Karten](examples/forecast-dashboard/de/README.md) | [German preview](examples/forecast-dashboard/preview-de.png) |

[<img src="examples/forecast-dashboard/preview.png" width="560" alt="Forecast dashboard with fictional hourly weather, radiation, gusts, five daily forecasts and a sunshine and PV table">](examples/forecast-dashboard/preview.png)

In the Energy dashboard, select the existing MeteoSwiss entry once for the
[combined PV forecast](docs/FORECAST_SENSORS.md#electrical-production),
even for two module planes. Keep your meter or inverter as the source of
measured production.

You can plot hourly production for today and the next four days without
a production meter. Corrections for [local shade](docs/PV_SHADING.md)
and [module temperature](docs/FORECAST_SENSORS.md#electrical-production)
are optional and off by default.

## Data and compatibility

- **Current weather** — SwissMetNet stations supply observations. Enable
  [apparent temperature in the shade](docs/SENSORS.md#apparent-temperature-in-the-shade)
  to see how temperature, humidity and wind feel together.
- **Forecasts** — MeteoSwiss ICON Seamless via Open-Meteo supplies the
  [weather forecast](docs/FORECAST_DISPLAY.md). Use the
  [forecast sensors](docs/FORECAST_SENSORS.md) to find likely rain windows,
  peak gusts and hours of sunshine.
- **Warnings** — The MeteoSwiss postcode feed covers active and upcoming
  warnings, including flood and avalanche alerts where supplied. An unavailable
  feed gives no all-clear. Review [warning codes](docs/WARNING_CODES.md)
  before updating automations. Use numeric `warn_type` and `warn_level`.
  For wind, thunderstorms and rain the types are `[0, 1, 2]`. Type 4 means
  slippery roads.
- **Privacy and coverage** — Availability varies by station and area. See
  [what providers receive](docs/GETTING_STARTED.md#location-privacy-before-setup)
  before choosing a location.

The domain stays `meteoswiss`. Retained entities and statistics keep their
IDs. The [migration guide](docs/MIGRATION.md) explains the retired seasonal
heating degree day forecast and how to check your existing automations.

## Quality goals: Bronze, Silver and Gold

The [quality review](docs/QUALITY_SCALE.md) and [rule index](docs/quality_rules.json)
document this community project's own assessment. Home Assistant has not
awarded the fork an official quality tier.

## Development and operation

The maintained branch is `development`. The `main` branch tracks upstream.
See the [developer guide](DEVELOPMENT.md), [architecture](docs/ARCHITECTURE.md),
[cache statistics](docs/USAGE.md#cache-statistics-what-the-numbers-mean)
and [dependency audits](docs/DEPENDENCY_ADVISORIES.md).
[Report security concerns privately](SECURITY.md).

This independent community integration continues
[LNKtwo/ha-meteoswiss](https://github.com/LNKtwo/ha-meteoswiss) under its
[MIT licence](LICENSE). It is unaffiliated with MeteoSwiss.
