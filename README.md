# MeteoSwiss for Home Assistant — maintained fork

<img src="custom_components/meteoswiss/brand/icon.png" alt="Weather icon of the maintained fork" width="96" height="96">

**Will it rain on tomorrow’s hike?** Check the hourly forecast for your
destination while keeping your weather observations, pollen readings and
warnings close to home. [Choose what each location controls](#four-places-what-each-one-is-used-for)
or [set up the integration](docs/GETTING_STARTED.md).

This fork continues [LNKtwo/ha-meteoswiss](https://github.com/LNKtwo/ha-meteoswiss)
and brings reviewed corrections together in one maintained version. The original
project provides the foundation; its MIT licence and attribution are retained.
This is an independent community project, not an official MeteoSwiss product.

**Start with the [latest published stable release](https://github.com/martins-netizen/ha-meteoswiss/releases/latest).**
The [8.5.0 guide](docs/RELEASE_8.5.0.md) explains expected sunshine,
optional PV forecasts and comparison with measured production in Energy.
See the [forecast dashboard](#forecast-dashboard) for a preview and card requirements.

**Testing [8.6.0b3](docs/RELEASE_8.6.0b3.md)?** You can now chart hourly PV
production estimates for today and the next four days without a production
meter. Read `plant_hourly_forecast` on **Total PV yield (next hour)**.

Since [8.6.0b2](docs/RELEASE_8.6.0b2.md), you can use a [local shading
profile](docs/PV_SHADING.md) or [hourly module temperature](docs/FORECAST_SENSORS.md#electrical-production)
for PV production. Both settings are off by default.

Since [8.6.0b1](docs/RELEASE_8.6.0b1.md), you can enable **Apparent temperature
in the shade** on your current weather device to compare it with the air
temperature. This optional sensor is off by default.

The [8.4.2 maintenance notes](docs/RELEASE_8.4.2.md) cover circular wind
statistics and retained Recorder histories. The [8.4.1 notes](docs/RELEASE_8.4.1.md)
cover startup during a current-weather outage.

**MeteoSwiss 8.4.0** brings a simpler forecast location search, Swiss-language
place names and hourly forecasts for solar radiation and wind gusts.
See the [8.4.0 release notes](docs/RELEASE_8.4.0.md) and
[Marketplace update guide](docs/ACCEPTANCE_8.4.0.md).

**[Stable 8.3.6](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.3.6) was published on 20 November 2026.**
It checks ownership before changing older wind and heating-degree-day statistics,
reports rain probabilities as whole percentages and parses station and pollen
data in the background. See the [8.3.6 release notes](docs/RELEASE_8.3.6.md)
and the [update guide for existing installations](docs/ACCEPTANCE_8.3.6.md).

**About 8.3.5:** this version brings together official measured heating degree
days, more private diagnostics, reliable local state clocks and our engineering
evidence through Gold. It uses the reviewed source in
[PR #131](https://github.com/martins-netizen/ha-meteoswiss/pull/131), signed merge
`115ddad474dcae15aa49fb5f368cbed600adf80d`. The
[cumulative release notes](docs/RELEASE_8.3.5.md) explain changes since stable 8.3.4.
Choose an actually published package from the
[release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
or [latest-stable page](https://github.com/martins-netizen/ha-meteoswiss/releases/latest).
This publication does not establish an installed version. Published beta
packages and earlier releases remain immutable.

The [pre-stable source review](docs/COORDINATOR_CANONICAL_COMPLETION.md) corrected
the ninth coordinator's canonical placement and
[calculated HGT at Swiss midnight](docs/FORECAST_SENSORS.md#calculated-hgt-follows-the-swiss-day).
Native registered-state tests cover the new HGT clock and lifecycle, including
23-/25-hour days and disabled polling. The stable package changes only two
component version fields relative to that approved source; its other 50
component files and all existing security/quality policies remain.

Already accepted b7 behavior needs no repeated migration, failure exercise or
operator observation window. When choosing published stable 8.3.5,
update the existing entry normally and complete its ordinary update restart
once; follow the [stable guide](docs/ACCEPTANCE_8.3.5.md).
Earlier users need no intermediate beta or entry recreation. Keep the station,
options, names, dashboards and retained IDs. The [dated record](docs/RELEASE_EVIDENCE_8.3.5.md)
records completed source, package and publication checks separately from installation.

**Official measured HGT:** a distinct last-observed-day sensor and station-specific
daily/monthly/annual statistics import official SwissMetNet products, backfill
available observations and continue corrections. Forecasts remain predictions.
[Chart, source and removal guidance](docs/HGT_OGD_PLAN.md) explains UTC periods,
gaps, real zero and ownership. Removing the final integration entry removes its
owned OGD-HGT products; ordinary sensor history and unrelated statistics remain.

**Obsolete HGT forecasts:** the native **Settings → System → Repairs → Remove
obsolete HGT forecast statistics** repair recommends complete removal of
attributable old forecasts after explicit confirmation. Opening/cancelling
deletes nothing. Completed cleanup leaves no unused replacement HGT archive.
The deliberately retained [wind arithmetic archive](docs/WIND_STATISTICS_MIGRATION.md)
is separate historical data. Read [upgrade and recovery boundaries](docs/UPGRADING_8.3.5.md)
before deletion. Accepted b3 cleanup and b5/b6/b7 reports stay complete.

| Package | Required HA Core |
|---|---|
| 8.6.0b3, 8.6.0b2, 8.6.0b1, 8.5.0, 8.5.0b1 and the development branch | 2026.12.2 or newer |
| 8.4.2 series, 8.4.1, 8.4.0 series, 8.3.6, 8.3.6b1, 8.3.5 and 8.3.5b1–b7 | 2026.11.0 or newer |
| Earlier stable 8.3.4 | 2026.8.3 or newer |

**Update Home Assistant Core to 2026.12.2 or newer** for the
[JSON security fix](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/),
even if you keep your existing MeteoSwiss release. The minimum and current
[CI environments](DEVELOPMENT.md#supported-home-assistant-versions) test 2026.12.2 and 2026.12.3 respectively.

On supported HA, open **Settings → Marketplace**, search **MeteoSwiss** and
check **martins-netizen/ha-meteoswiss**. Existing HACS installations migrate
with HA 2026.11; do not reinstall HACS or recreate the entry. Marketplace can
show the stable release's minimum beside an installed beta; the
[display guide](docs/MARKETPLACE_VERSION_DISPLAY.md) records that earlier case.

## Four places: what each one is used for

Imagine you are planning a hike. You want to know how warm it is at home now
and whether you will need a rain jacket on the trail tomorrow.

1. In **Settings → Devices & services → MeteoSwiss → Configure**, leave both
   stations, the warning postcode and any current-weather coordinates as they are.
2. Under **Forecast location**, choose **Search by postcode, place or point of interest**.
   Search for your destination, check the category and elevation, then confirm.
3. Use the **station** weather entity for current readings at home. On the
   **forecast** device, check tomorrow’s hourly forecast for the hike.
   [Choose the right entity for each card](docs/FORECAST_DISPLAY.md).

**One entry has one forecast location.** If you choose a hiking destination,
the Energy dashboard will estimate production as if your panels were there.
For a home PV forecast, keep the forecast location at your panels. Check
warnings for the trail separately.

| Location | What it controls |
|---|---|
| **Home or base** | Modelled air quality, pollen and optional UV stay here. This is also the default location for weather, sunshine duration, solar radiation and optional PV forecasts. |
| **Pollen station** | Measured pollen concentrations. Choose the station that best represents your area. |
| **Weather station** | Measured temperature, wind and rain. The [weather symbol](docs/STATION_WEATHER_CONDITION.md) is modelled for that station. |
| **Forecast location** | Hourly and daily weather, including the estimate for the current hour. Sunshine duration, solar radiation, forecast heating degree days and optional PV production follow the same point. A postcode uses the point assigned by the provider. |

The **warning postcode** has a separate job. It selects the area for warnings.
Typing a postcode into the forecast search leaves this setting unchanged.

With station observations, the base is your Home Assistant home location.
With **Open-Meteo model at your coordinates**, the coordinates you enter set the
base and supply modelled current weather. Change the HA home location in
Home Assistant’s general settings.

Find a station on the official
[MeteoSwiss measurement-network map](https://www.meteoswiss.admin.ch/services-and-publications/applications/measuring-networks.html).
See [first setup](docs/GETTING_STARTED.md#3-select-pollen-weather-and-warning-locations),
[change or restore a forecast point](docs/FORECAST_LOCATION_SETUP.md#existing-entry),
[settings and clock changes](docs/CALENDAR_AND_LOCATION_SETTINGS.md)
and the [data reference](docs/USAGE.md).

## Why choose this fork?

- **Less manual patching.** Reviewed fixes and German, English, French and Italian
  UI catalogues ship together. You do not need to copy translation files after
  each update.
- **Warnings with a checked meaning.** The current App v3 source and verified
  warning catalogue address the old wind-code mismatch and the demonstrated
  omission of drought in v1. Active and upcoming warnings retain their severity,
  validity and event text. See the [evidence and limits](docs/WARNING_CODES.md).
- **Understand missing data.** A real zero, a missing individual value and an
  unavailable source are distinct. A failed warning source is not an all-clear;
  an optional pollen or air-quality outage does not block station setup.
- **Build on your existing installation.** Existing setup and the IDs of retained
  entities and statistics are preserved. The [migration guide](docs/MIGRATION.md)
  explains the retired seasonal heating-degree entity, warning-filter changes,
  backup and recovery.
- **See how changes are checked.** Public review history, automated HA tests,
  CodeQL, SonarCloud and HACS validation accompany changes. The [overall review](docs/RELEASE_REVIEW_2026-10-24.md)
  records evidence and remaining work; the fork has its own support and private
  security-reporting routes.

On an older installation, check which fixes it already contains; not every
listed capability is new compared with every upstream version or local patch.
Forecasts and warning availability still depend on the external data providers.

Read the [plain-language overview](docs/GETTING_STARTED.md#what-this-fork-provides).

## Quality goals: Bronze, Silver and Gold

The [matrix](docs/QUALITY_SCALE.md) covers all **51 Home Assistant rules through
Gold**, comprising 20 Bronze, 10 Silver and 21 Gold. The
[8.3.5 review](docs/COORDINATOR_CANONICAL_COMPLETION.md) covered the nine
coordinators at that time, timing and privacy, service lifecycle, metadata
and four languages. Version 8.5.0 adds a tenth, optional coordinator for
[solar forecasts](docs/COORDINATOR_EXAMPLES.md#choose-the-existing-data-family).
The earlier missed ninth-coordinator judgment and its concrete correction stay
visible in the [dated evidence](docs/RELEASE_EVIDENCE_8.3.5.md).

The exact [rule index](docs/quality_rules.json),
[fresh-evidence contract](docs/GOLD_EVIDENCE_CONTRACT.md) and
[completion review](docs/GOLD_COMPLETION_REVIEW.md) distinguish 26 automated
verifications, 16 documented reviews and nine reasoned exemptions. An automated
reference check does not itself perform a human review. This is the project's
engineering assessment, without an official HA quality-tier award or
independent security certification.

B7 publication and bounded sight acceptance are complete; prior b3/b5/b6/b7
reports stay closed. [Current evidence](docs/RELEASE_EVIDENCE_8.3.5.md) keeps
source, package and publication gates separate.
[Security boundaries](docs/GOLD_SECURITY_BOUNDARIES.md) retain provider
retention, host controls and independent assurance. The owner-only inventory
remains dated **11 November 2026**, not a fresh alert clearance.

[HACS catalogue admission](docs/HACS_ACCEPTANCE.md#hacs-catalogue-admission),
[four-language names](docs/ENTITY_NAME_TRANSLATIONS.md), [icons](docs/ICON_TRANSLATIONS.md),
[errors](docs/EXCEPTION_TRANSLATIONS.md), [shared diagnostic ownership](docs/SHARED_DIAGNOSTIC_LIFECYCLE.md)
and [conservative native device removal](docs/DEVICE_REMOVAL.md) retain their
contracts. CI runs strict type checks on every Python module in the integration and on
the retry decorator’s call-site contract.
The [developer guide](DEVELOPMENT.md#strict-type-checking) shows how to run them. The dependency audit covers both HA fixtures and the type checker.

## Start here

| Your situation | Guide |
|---|---|
| First installation | [Step-by-step setup](docs/GETTING_STARTED.md) |
| Existing MeteoSwiss installation | [Update the existing entry](docs/GETTING_STARTED.md#updating-an-existing-installation) or [switch repositories](docs/MIGRATION.md) |
| Experienced HA user | [Data and settings](docs/USAGE.md), [warning codes](docs/WARNING_CODES.md), [architecture](docs/ARCHITECTURE.md) |
| Settings, missing data or troubleshooting | [English usage reference](docs/USAGE.md) |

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

## Release status

The [release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
lists available packages. To update an existing installation, follow the
[8.5.0 update guide](docs/RELEASE_8.5.0.md#update-an-existing-installation).
Keep your existing MeteoSwiss entry when updating from 8.4.2 or 8.5.0b1.

Stable 8.3.6 supports a direct update from 8.3.5 or 8.3.6b1. The
[release evidence](docs/RELEASE_EVIDENCE_8.3.6.md) records the station and
forecast checks on 8.3.6b1 and the subsequent upgrade to stable 8.3.6.

The [cumulative release notes](docs/RELEASE_8.3.5.md) cover measured HGT, consented
obsolete-forecast cleanup, circular wind history, translated names/shared
lifecycle, bounded precipitation, diagnostics privacy and local state clocks.
For historical 8.3.4 installations, see the
[tagged setup guide](https://github.com/martins-netizen/ha-meteoswiss/blob/8.3.4/docs/GETTING_STARTED.md).
Completed b3 cleanup and b5/b6/b7 operator reports stay closed; no intermediate
package, repeated migration or new observation window is required.

## Data and compatibility

- SwissMetNet observations and hourly precipitation statistics.
- [Apparent temperature in the shade](docs/SENSORS.md#apparent-temperature-in-the-shade)
  (since 8.6.0b1, disabled by default). The integration estimates how
  it feels outdoors using current air temperature, humidity and wind speed.
- MeteoSwiss ICON Seamless forecasts via Open-Meteo.
- [Eight forecast sensors](docs/FORECAST_SENSORS.md)
  for today/tomorrow, including matching maximum-probability rain windows.
- [Hourly solar radiation and gust forecasts](docs/FORECAST_SENSORS.md#solar-radiation-and-peak-gusts)
  in a 24-hour outlook.
- Version 8.5.0 adds [forecast sunshine, photovoltaic module
  irradiance and electrical production](docs/FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes).
- Active/upcoming weather and natural-hazard warnings through the MeteoSwiss
  postcode feed, with explicit feed availability. This includes flood (BAFU)
  and avalanche (SLF) warnings when supplied for the selected postcode; it is
  not a separate river-gauge or full avalanche-bulletin integration.
- Measured pollen, pollen forecasts and air quality.
- Complete German, English, French and Italian UI catalogues.

The integration domain remains `meteoswiss`. Existing config entries and the
IDs of retained entities/statistics are preserved. The obsolete forecast-only
season-HGT entity is intentionally retired; review that exception in the
[migration guide](docs/MIGRATION.md). Warning automations should use numeric `warn_type`
and `warn_level`, and must treat an unavailable source separately from no alert.

Warnings use the App v3 source and its [verified thirteen-family catalogue](docs/WARNING_CODES.md).
Before updating an existing installation, review warning filters: **0 is Wind,
4 is Slippery Roads**; wind/thunderstorm/rain uses `[0, 1, 2]`. Detailed messages
distinguish storm/heavy-rain/snowfall events. Thaw (6) is recognized if supplied.
Dashboard and automation migration is a separate deployment step.

## Cache Statistics

The optional **Cache Statistics** diagnostic shows how often a local lookup
reuses data still within its cache lifetime. A higher hit rate can mean fewer
repeated downloads; it does not measure forecast accuracy or service health.
There is no target percentage to achieve. See [what the counters mean](docs/USAGE.md#cache-statistics-what-the-numbers-mean).

## Installation and updates

An existing installation must first be checked for its source and installed
commit/version. Do not remove or recreate the integration/config entry.
For installation or update:

1. Create and verify a full Home Assistant backup, download a copy and
   keep the encryption key safe. To return to an earlier version,
   [restore the backup](docs/RELEASE_8.5.0.md#restore-the-previous-version).
   Existing users first read the [migration and warning-consumer checks](docs/MIGRATION.md).
2. On **HA 2026.11+**, open **Settings → Marketplace**, acknowledge the community-code
   notice if prompted, and search for **MeteoSwiss**. Verify
   **martins-netizen/ha-meteoswiss**. For 8.3.4 on older HA, open **HACS**.
   For a different installed source, follow migration first. The
   [custom-repository fallback](docs/GETTING_STARTED.md#if-the-repository-is-not-listed)
   explains **Add from link** and the older HACS menu.
3. Select a published stable release that supports your HA version. For an **update**,
   use **Settings → Updates** on HA 2026.11+, then restart through the resulting
   repair notice. For 8.3.4 on older HA, use **Download/Redownload → Need a
   different version? → Release** in HACS, then download and restart.
   Refreshing metadata alone does not install files. Keep one software owner
   for `meteoswiss`.
4. **New users only:** Marketplace opens setup after the first installation;
   no restart is normally needed for an integration not previously loaded.
   Alternatively use **Settings → Devices & services → Add integration → MeteoSwiss**.
   On older HA, restart after the HACS download before adding the integration.
   Choose weather source, measured-pollen station, observation station/base
   coordinates, warning postcode and the independent forecast town/POI.
5. Existing users retain their HA entry. **Configure** edits the weather
   station/base, measured-pollen station, forecast point and warning postcode
   together; the HA home location remains in HA's own settings.

New observation entries refresh automatically every **600 seconds**; existing
individual intervals remain effective. No polling field is shown. The
[forecast selection guide](docs/FORECAST_LOCATION_SETUP.md) explains search,
confirmation and reset. With an explicit catalogue forecast, update an existing
forecast card/action target once as described in [display migration](docs/FORECAST_DISPLAY.md).
UI languages ship with the software; no API key or terminal command is required.
`development` is the maintained default branch; `main` tracks upstream.

The optional [shared warning template](examples/button-card-warnings.yaml) uses
labels supplied by the integration. It can replace duplicated dashboard warning
dictionaries after a separate dashboard check; it is not installed automatically.

See [setup, all parameters, removal and troubleshooting](docs/USAGE.md).

## Development and operation

- [Location/POI implementation plan and later quality work](docs/NEXT_RELEASE_PLAN.md)
- [Overall release review of 24 October 2026](docs/RELEASE_REVIEW_2026-10-24.md)
- [Historical review of 17 October 2026](docs/REVIEW_2026-10-17.md)
- [Quality roadmap and measured gaps](docs/QUALITY_SCALE.md)
- [Architecture and data contracts](docs/ARCHITECTURE.md)
- [Maintenance, acceptance and releases](docs/MAINTENANCE.md)
- [HACS publication checklist and release-note outline](docs/PUBLISHING.md)
- [Branch policy](DEVELOPMENT.md)
- [Changes](CHANGELOG.md)

Follow the [local compatibility checks](DEVELOPMENT.md#local-compatibility-checks)
in separate environments for both supported HA fixtures. The shared recipe
includes the Python/pip bootstrap check, constrained CA-bundle installation,
offline uv policy, translations and full line/branch coverage gates.

`development` is the protected integration branch; `main` tracks upstream.
Use this fork's [issue tracker](https://github.com/martins-netizen/ha-meteoswiss/issues)
for ordinary problems and
[private vulnerability reporting](https://github.com/martins-netizen/ha-meteoswiss/security/advisories)
for confidential security reports. Bug reports should
include the installed fork version/commit, HA version, relevant states and
redacted logs. Do not upload full private backups or credentials.
Existing development PRs remain the review record.
Provider outages must remain distinguishable from a valid empty/no-danger value.
