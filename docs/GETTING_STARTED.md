# Set up MeteoSwiss

## Choose a published version

Choose the [latest published stable release](https://github.com/martins-netizen/ha-meteoswiss/releases/latest).
The [release catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
lists all available versions. The [8.6.0 guide](RELEASE_8.6.0.md) covers
apparent temperature and five days of hourly solar forecasts. The [8.4.0 release notes](RELEASE_8.4.0.md) explain
the shorter forecast location search, Swiss-language place names and the hourly
solar radiation and wind gust forecasts.

## Location privacy before setup

The integration requests data from external providers. Each provider can see
your public IP and the station, postcode or coordinates in its requests.
Open-Meteo’s [API privacy notice](https://open-meteo.com/en/terms#privacy)
describes its technical logs. An optional solar forecast also sends each
distinct module tilt and direction to Open-Meteo. Home Assistant calculates
production locally from the forecast and your system settings.
See [data sources](API_SOURCES.md) and the [privacy review](PRIVACY_SECURITY_REVIEW.md).

You do not need an API key, MeteoSwiss account or terminal commands.
**Already using MeteoSwiss?** Keep your existing HA entry and follow the
[update steps below](#updating-an-existing-installation).

## What this fork provides

The integration brings Swiss weather, forecasts, natural-hazard warnings,
pollen and air quality into Home Assistant. It is an independent community
variant of the [original project](https://github.com/LNKtwo/ha-meteoswiss),
with reviewed corrections and German, English, French and Italian UI text.

| Benefit | What to expect |
|---|---|
| Current weather | Measured temperature, rain, wind and other values from a selected Swiss station. Its weather symbol is modelled for that station, not measured. |
| Apparent temperature in the shade | Since [8.6.0](RELEASE_8.6.0.md), you can enable this optional sensor on your current weather device to see how warm or cold it feels outside. |
| Forecasts for another place | A town/postcode or POI such as a mountain, with named forecast entities and today/tomorrow values. |
| Solar radiation and wind gusts | Hourly global and diffuse radiation and the gust outlook for 24 hours. See [forecast sensors](FORECAST_SENSORS.md#solar-radiation-and-peak-gusts). |
| Sunshine and photovoltaic modules | From 8.5.0. Expected sunshine and optional forecasts for two [configurable module planes](FORECAST_SENSORS.md#sunshine-and-photovoltaic-module-planes). |
| Local shade and module temperature | [8.6.0](RELEASE_8.6.0.md) adds two optional corrections to PV forecasts. Leave both off to keep your current calculation. |
| Five days of hourly PV estimates | [8.6.0](RELEASE_8.6.0.md) lets dashboards read the combined PV forecast without setting up a production meter in Energy. |
| Natural hazards | Active/upcoming postcode warnings, including flood and avalanche warnings when supplied by the shared feed. |
| Pollen and air quality | Measured pollen from an independently selected station, alongside modelled pollen and air quality. |
| Less manual maintenance | Bundled translations, retained settings/IDs and ordinary HA cards; no additional weather card is required. |

The fork retains the original MIT licence and attribution. It is not an official
MeteoSwiss product. Forecasts depend on providers and are not a guarantee of the
most accurate model in every situation. A failed warning feed is not an all-clear.

## Updating an existing installation

Keep your existing entry, station and options. Create and verify a full
backup before updating. When 8.6.0 appears under **Settings → Updates**,
follow the [update guide](RELEASE_8.6.0.md#update-an-existing-installation)
and restart Home Assistant. To return to an earlier version,
[restore the backup](RELEASE_8.6.0.md#restore-the-previous-version).

For earlier releases, see the
[8.4.2 update guide](RELEASE_8.4.2.md) for wind statistics, the
[8.4.1 maintenance notes](RELEASE_8.4.1.md) for current-weather outages or the
[8.4.0 update guide](ACCEPTANCE_8.4.0.md) for the release you choose.
For older installations, see [migration](MIGRATION.md). If an existing repair
offers to remove obsolete HGT forecasts, review the
[cleanup instructions](UPGRADING_8.3.5.md) before confirming.

## 1. Check prerequisites

- Use Home Assistant **2026.12.2 or newer** with internet access.
  MeteoSwiss 8.6.1b3, 8.6.1b2, 8.6.1b1, 8.6.0, 8.6.0b3, 8.6.0b2, 8.6.0b1, 8.5.0 and 8.5.0b1 require this [Core security update](../DEVELOPMENT.md#supported-home-assistant-versions).
  Published versions 8.3.5 through 8.4.2 declared a minimum of 2026.11.0.
- **HA 2026.11 and newer** uses the built-in **Settings → Marketplace**.
- Published **8.3.4** declared a minimum of **HA 2026.8.3**. Its HACS steps
  below apply when using it on HA 2026.8.3 through 2026.10.x.
- Check the [latest published stable release](https://github.com/martins-netizen/ha-meteoswiss/releases/latest)
  and its release notes.
- Verify your [full backup](https://www.home-assistant.io/common-tasks/general/backups/),
  download a copy and store the emergency kit with its encryption key securely.

<a id="2-download-through-hacs"></a>

## 2. Install a published release

The maintained fork is in the community catalogue following
[admission on 24 October 2026](HACS_ACCEPTANCE.md#hacs-catalogue-admission).
Verify **martins-netizen/ha-meteoswiss**, rather than the upstream project or
separate radar integration. Already configured from another source? Follow
[migration](MIGRATION.md) before replacing files.

### HA 2026.11 and newer: Marketplace

1. Open **Settings → Marketplace** and acknowledge the community-code notice
   if prompted. Search for **MeteoSwiss** and verify the repository above.
2. Select the announced published stable release, then choose **Install**.
   A development branch is not a release.
3. On a first installation, Marketplace opens setup and can load this integration
   without restarting HA. Continue with the location choices below. If setup
   does not open, use **Settings → Devices & services → Add integration**.
4. For an **existing installation**, keep the configured entry. Updates appear
   under **Settings → Updates** and still require an HA restart; follow the
   repair notice after installing. Do not create a second entry.

Upgrading HA to 2026.11 migrates existing HACS repositories automatically.
Do not reinstall HACS, re-add the repository or recreate the integration just
because the menu moved. Catalogue installs and updates do not require a GitHub
connection. See the [official Marketplace guide](https://www.home-assistant.io/integrations/marketplace/).

### Older HA: HACS

These steps apply to the published 8.3.4 release. Upgrade HA to 2026.12.2 or
later before installing the next MeteoSwiss release.

1. Open **HACS** in the sidebar, search for **MeteoSwiss** and verify the owner.
2. Open **Download/Redownload → Need a different version? → Release** and choose
   [8.3.4](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.3.4).
3. If it is missing, refresh repository information and check the tagged release page.
   **Update information** refreshes metadata; it does not install files.
4. Actually download the selected release, restart HA and wait for it to return.
   New users then add **MeteoSwiss** under **Settings → Devices & services**;
   existing users keep their entry.

### If the repository is not listed

First refresh the catalogue/page and search again. Custom registration is a
fallback; it is normally unnecessary for this listed fork.

- **HA 2026.11+:** open **Settings → Marketplace → Add from link**. Connect
  GitHub if prompted (required for custom repositories), enter
  `https://github.com/martins-netizen/ha-meteoswiss` and choose **Add**.
  The type is detected automatically; choose **Integration** only if asked.
- **Older HA:** open **HACS → three-dot menu → Custom repositories**. Add the
  same URL with type **Integration**.

Return to the catalogue, open the fork and install the selected release as
above. If it is already listed, use that listing. Adding a URL alone does not
install files. An upstream source switch follows the
[source-switch procedure](MIGRATION.md#4-switch-hacs-software-ownership);
keep the configured HA entry and one software owner for `meteoswiss`.

## 3. Select pollen, weather and warning locations

Continue the setup opened by Marketplace, or open
**Settings → Devices & services → Add integration → MeteoSwiss** for a new entry.

For a home weather dashboard, start with the measurements you want to see.
You can choose a different forecast location in the next step.

1. Under **Current weather**, select **MeteoSwiss station measurements**.
   Choose a **Pollen monitoring station** near home. You can use a different
   station for weather observations.
2. In the next form, choose a **Weather station**. To find one nearby, open
   the [measurement-network map](https://www.meteoswiss.admin.ch/services-and-publications/applications/measuring-networks.html),
   view SwissMetNet and select the station by name in Home Assistant.
3. Under **Postcode for warnings**, enter the four-digit Swiss postcode for the area
   where you want warnings. If the source check fails, retry in the same form.

New observation entries refresh every ten minutes. Existing entries keep
their saved interval.

**Prefer modelled current weather?** In step 1, select **Open-Meteo model at
your coordinates** and choose a pollen station. Enter the latitude, longitude
and warning postcode in the next form. Those coordinates become the base
for modelled pollen, air quality, optional UV and the default forecast.
With station observations, your Home Assistant home location is the base.

## 4. Choose the forecast location

**For a forecast at home**, choose **Keep the current location**
during initial setup. This uses the base described above.

**For a hike tomorrow**, keep the stations and warning postcode you just
chose. Under **Forecast location**, choose **Search by postcode, place or point of interest**.
Enter the name of the destination, submit the form and choose a result.
Check its category and elevation. A station and a point of interest
can share a name. Confirm the point that matches your route.

The forecast device now shows the weather expected at your destination.
Your warning area stays at home. Check warnings for your route separately.
Air quality, modelled pollen and UV continue to use the base location.

**If you use solar forecasts**, the same choice moves the expected sunshine
and PV production, including the Energy dashboard forecast. Keep the forecast
at the panels when you need an estimate for your roof.

See [which location controls which values](../README.md#four-places-what-each-one-is-used-for)
and [how to change or restore the forecast](FORECAST_LOCATION_SETUP.md#existing-entry).

## 5. Check pollen station and initial values

Open **Settings → Devices & services → MeteoSwiss**. Find the weather and
measured-pollen devices and check the station names. On the forecast device,
check the destination and open **Highest hourly precipitation probability
tomorrow**. The [peak time](FORECAST_SENSORS.md#what-does-an-80-probability-mean)
helps you decide when to set out. Optional sources can take different amounts
of time to return their first values.

To correct a choice, open **Configure** on the same entry. Cancelling before
saving discards pending changes. A confirmed change reloads the entry without
a Home Assistant restart.

| Display | Meaning |
|---|---|
| `0` | A real zero, for example no measured rain. |
| `unknown` | No usable individual value, including an unavailable optional station-condition code. |
| `unavailable` | The relevant source failed or its current data could not be validated. |
| Warning off | No matching alert in a successfully read feed. |

Some stations omit pressure, foehn index or snow depth. A missing value alone
does not indicate a setup failure. If measured pollen is missing, check the
[pollen station list](POLLEN_STATIONS.md). Older entries without an explicit
choice keep the original default until you select a station.

### What “Precipitation (10 minutes)” means

The latest published measured amount over one ten-minute interval. Its timestamp
marks the interval's end; it is not a continuously updated current-hour sum.
MeteoSwiss updates the station files every ten minutes. A measurement may
arrive after the next refresh. The official archive covers completed hours. The alternative Open-Meteo source is explicitly modelled and
exposes its interval length. See [sensors](SENSORS.md).

## 6. Use the data and get help

Use existing HA cards; translations ship with the integration. Some compatibility
attributes and provider names remain English. With a selected forecast point,
an older forecast card/action may need [one target change](FORECAST_DISPLAY.md).
The [forecast sensor guide](FORECAST_SENSORS.md) explains complete Swiss days
and the times of maximum hourly rain probability. [Cache Statistics](USAGE.md#cache-statistics-what-the-numbers-mean)
counts local cache lookups, not forecast accuracy or network requests.

For problems retain the entry and record version, time and affected value.
Use [troubleshooting](USAGE.md#quick-troubleshooting) or the
[fork issue tracker](https://github.com/martins-netizen/ha-meteoswiss/issues).
Use [private reporting](https://github.com/martins-netizen/ha-meteoswiss/security/advisories)
for confidential vulnerabilities. Never post backups or credentials.

Further references: [settings](USAGE.md), [migration](MIGRATION.md),
[acceptance evidence](RELEASE_READINESS.md) and
[official Marketplace guide](https://www.home-assistant.io/integrations/marketplace/) (HA 2026.11+) and
[legacy HACS controls](https://www.hacs.xyz/docs/use/repositories/dashboard/).
