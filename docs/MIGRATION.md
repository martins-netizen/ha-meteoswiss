# Switch to this maintained fork

Use this guide when MeteoSwiss is already configured. The fork replaces its
software while retaining the existing HA configuration:
**do not delete MeteoSwiss under Devices & services or add it again afterwards.**

Check [release status](../README.md#release-status) first. A branch or open PR
is not a released version; this guide is not permission to install an unapproved
candidate.

## When switching is useful

Choose this fork to receive reviewed fixes and bundled translations from one
maintained source instead of local file patches. See the
[plain-language overview](GETTING_STARTED.md#what-this-fork-provides).

For experienced users:

- [Verified warnings](WARNING_CODES.md): Wind is 0, Slippery Roads 4; App v3 also
  supplies the demonstrated drought warning missing from v1 for the example
  postcode. Avalanche 8 and Flood 11 are handled when supplied.
- Failures, stale data and valid zeros remain distinct.
  [Tests and review](REVIEW_2026-10-17.md) document evidence and remaining work.
- Retained configuration/entity/statistic IDs survive. The deliberate exceptions
  and necessary consumer changes are described below.
- DE/EN/FR/IT ship together; local translation patches are unnecessary.

Compare with the actual installed version. Existing fixes are not a new benefit,
and switching does not promise more accurate forecasts from the same stated model.

## 1. Identify your current installation

| Existing source | Route |
|---|---|
| This maintained fork, already in Marketplace/HACS | Download only the approved update after reading its notes; do not add a second repository. |
| LNKtwo/ha-meteoswiss through Marketplace/HACS | Use the software-source switch below. |
| Manual files, local patches or uncertain provenance | Establish source and changes before overwriting. |

The maintained fork is now in the [HACS default catalogue](HACS_ACCEPTANCE.md#hacs-catalogue-admission).
Users who already downloaded it, including through a custom repository, keep
that software entry. HA 2026.11 migrates it from HACS to **Settings → Marketplace**
automatically. Neither this migration nor catalogue admission requires a new HA
configuration entry or reinstalling HACS.

On HA **2026.11+**, open the installed entry in **Settings → Marketplace**
and record its repository and installed version. On older HA use
**HACS → three-dot menu → Repository**.
Matching version strings do not prove identical manually patched code.
If provenance is unclear, stop and ask in the
[fork issue tracker](https://github.com/martins-netizen/ha-meteoswiss/issues).

## 2. Back up and inspect current consumers

Create a full backup under **Settings → System → Backups**, download it and
retain its recovery key. Include integration/configuration, dashboards and
automations; retain the previous software for recovery. An external database
needs its own matching backup. An untested backup is not a demonstrated restore.

Record important entity IDs and existing statistic charts.

### Precipitation changes

**Precipitation (10 minutes)** is the latest published measured ten-minute
amount. Its measurement time is the interval end, not an accumulation since the
current hour began. A 12:20 observation covers the ten minutes ending at 12:20.
MeteoSwiss updates these files every ten minutes. Check the measurement
timestamp to see which interval has arrived.

For Open-Meteo, **Precipitation (modelled interval)** retains the provider interval
in `measurement_interval_seconds`.

The extra locally calculated **current-hour precipitation** entity is retired.
It was not an official hourly total: before the first published interval it was
unknown, and missing intervals could yield an incomplete subtotal.
Before updating, inspect its cards, templates and automations. Remove those
references or use official completed-hour statistics where appropriate.
Setup/reload removes only this integration's exact retired entity;
it does not purge history or statistics.

**The official precipitation archive remains.** Keep the existing statistic ID
in your charts. To check it, find your measurement station's
[hourly series](SENSORS.md#completed-hourly-precipitation-statistics) and compare
the full ID with the one in your card. The provider timestamp marks the
**end** of an hour, whereas HA stores the corresponding **start**, in UTC.
For example, a provider reference of 12:00 UTC covers 11:00–12:00 UTC and is
stored with a start of 11:00 UTC. Do not confuse a provider reference with an
HA chart's interval-start timestamp. User-created utility-meter helpers are not
deleted by the fork; inspect consumers before removing them yourself.

Retained entity/statistic IDs should remain unchanged. Two other scope limits:

- The old forecast-only **seasonal heating-degree-days** entity is deliberately
  retired. It was not a reliable accumulated measurement counter. Update its
  consumers; daily forecast HGT 12/20 remains, without a new measured seasonal total.
- Soil-temperature sensors and separate radar/SLF/BAFU modules are inactive.
  This concerns separate measurements/bulletins, not avalanche/flood warnings
  supplied by the shared MeteoSwiss warning feed. Do not plan unsupported modules
  from historical upstream announcements.

## 3. Review warning consumers

Updating software does **not** automatically update your dashboards/automations.

| Intended warning | Verified code |
|---|---:|
| Wind / storm | **0** |
| Thunderstorm | **1** |
| Rain / heavy rain | **2** |
| Snow / snowfall | **3** |
| Slippery roads | **4** |
| Frost, preserving the concrete event text | **5** |
| Thaw, if supplied | **6** |
| Drought | **12** |

The [full catalogue](WARNING_CODES.md#numeric-warning-families) has thirteen
families. Code 4 must no longer mean Wind. Wind/thunderstorm/rain filters use
**`[0, 1, 2]`**, replacing the old **`[1, 2, 4]`** where that specific
meaning was intended. Do not replace every 4 indiscriminately.

For awnings, blinds or other device consumers:

1. Record which affected automations are enabled, then pause them for migration.
2. Check active **and upcoming** alerts, lead-time checks and labels. A fixed
   “ground frost” label does not describe every event in the Frost family.
3. Apply affected consumer changes with the software update, verify them and
   re-enable only automations that were previously enabled.

If numeric filters are unclear, have them reviewed first. Outage handling depends
on your installation; **unavailable is not permission to open an awning**.
Do not actuate devices merely to test migration.

<a id="4-switch-hacs-software-ownership"></a>

## 4. Switch software ownership

When moving from `LNKtwo/ha-meteoswiss`:

1. On **HA 2026.11+**, use the old repository's removal action in
   **Settings → Marketplace**. On older HA use the **HACS three-dot menu**.
   This removes managed files, not the configured integration under
   **Devices & services**. Keep that HA entry.
2. Search the same catalogue for **MeteoSwiss** and verify
   **martins-netizen/ha-meteoswiss**. If absent, use the
   [custom-repository fallback](GETTING_STARTED.md#if-the-repository-is-not-listed).
3. Install the announced published stable release of the maintained fork.
   In older HACS use **Download/Redownload → Need a different version? → Release**.
   If the target is missing or the manager rejects replacing the source, stop;
   do not delete HA configuration or edit hidden storage files.
4. Check the paired warning changes, then restart HA **once** after replacement.
   On HA 2026.11+, follow the restart repair after the new files are installed.
   No extra restart is intended between removing and replacing software.

The [HACS acceptance precheck](HACS_ACCEPTANCE.md) distinguishes version
selection from actual replacement. Confirm backup, recovery and target before
removing the old software entry.

Both repositories manage the same `meteoswiss` directory. Keep exactly one
active software owner. Switching software source intentionally retains measurement
history but replaces component files; resolve local code/translation patches first.

## 5. Check the result

- The **existing** entry loads with its previous station and postcode.
- Retained IDs, charts and official hourly rain statistics continue.
- Observations, forecasts and active/upcoming warnings are plausible; a
  successfully empty feed is distinguishable from source failure.
- Measured-pollen station, intentionally disabled helpers and personal display
  precision remain. Weather and pollen stations are independent.
- Consumer mapping is correct; re-enable only previously enabled automations.

Missing individual values are not automatically installation failures.
See [initial values](GETTING_STARTED.md#5-check-pollen-station-and-initial-values).
A visual check is not ordinary-operation observation, and acceptance of older
runtime code does not automatically accept a later changed runtime.

## If something fails

Keep affected device automations paused. Use the verified backup/recovery route
to restore **software and paired warning changes together**. Restart and verify
that previous version. Do not mix code and warning filters from different generations.

Do not delete entries, entities or statistics as a troubleshooting shortcut.
Provide version, previous source, time and relevant redacted logs; do not post
full backups or credentials.

Bundled UI languages update with the software. Do not overwrite them with old
translation files. Personal dashboard labels remain separately maintained.

## Location and forecast changes in 8.3

Upgrades retain the existing observation/pollen/warning choices and original
forecast base until a deliberate change. The entry's **Configure (gear)** now
edits weather station/base coordinates, measured-pollen station, forecast choice
and warning postcode together. The HA home location remains a general HA setting.
On **8.3.2 and newer**, **three-dot menu → Reconfigure** opens that same
complete settings transaction. The forecast-only shortcut describes 8.3.1 and
older, rather than the current dialog.
See [selection](FORECAST_LOCATION_SETUP.md) and [unified settings](CALENDAR_AND_LOCATION_SETTINGS.md).

The observation interval field is no longer shown. New entries use 600 seconds;
existing stored individual intervals remain. Cancelling any unfinished location
change saves none of it. A successful confirmed change reloads once.

### Separate forecast device and card targets

The [display guide](FORECAST_DISPLAY.md) explains the named forecast device and
weather entity. Existing scalar/HGT IDs, personal names, options and station
entities remain. With an explicit catalogue point, switch forecast cards and
`weather.get_forecasts` targets to the **new forecast weather entity**; the
original station entity then supplies current conditions only. Entries without
a catalogue selection retain their legacy combined interface. No card or
automation is automatically rewritten and no separate history per chosen point
is created. Retained history continues after a deliberate station/point change;
personal names and technical IDs may still mention the previous place.

The station's qualitative weather state is modelled at its own coordinates;
numeric observations remain measurements. It does not borrow the selected
POI's condition. [Source and failure limits](STATION_WEATHER_CONDITION.md).

### Historical accepted 8.3.0 and 8.3.1 beta upgrades

The following describes those completed October transitions. For current
8.3.5 selection and retained b7 acceptance, use the
[stable guide](ACCEPTANCE_8.3.5.md); these are not instructions to repeat an old
installation or observation window.

B4 was the accepted runtime for stable 8.3.0; only its two component version files
changed. Keep the existing entry and intended locations. After the stable release
is published, refresh Marketplace/HACS information, actually install it, restart once and
confirm the version, availability and current card targets. Do not repeat a
completed first-install/restore rehearsal or invent a new 24-hour window for
the identical runtime. Redownloading older software does not undo user settings
changed during testing; restore those deliberately or use the matching backup.

Published 8.3.1b1 was subsequently accepted in the focused version/visual check.
Stable 8.3.1 retains that runtime and changes only two version files. After its
publication is announced, follow the [short stable update](ACCEPTANCE_8.3.1.md);
keep the existing entry and intended places. The accepted beta UI check needs
no repeat. Latest stable remains 8.3.0 until actual 8.3.1 publication.
