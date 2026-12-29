# When your station temperature stops updating

[Install 8.6.1b2 or restore the previous version](RELEASE_8.6.1b2.md).
The [8.6.1b1 guide](RELEASE_8.6.1b1.md) describes the previous switches.
Updating keeps your existing choice and leaves app temperature off.
Earlier gaps in history stay visible.

## Choose a source

For a MeteoSwiss station on the ten-minute schedule, open **Configure**
and look for **Backup for station observations (experimental)**.
The two options that use backup readings also feed your existing charts
and automations.

| Mode | What Home Assistant uses |
| --- | --- |
| Off (default) | The individual station file. |
| Compare the OGD backup only | The station file. Diagnostics compare the official all-station file when the station is late. |
| Use the OGD backup | The station file first, then a newer usable observation from the official all-station file. This is what you get if both switches were on in 8.6.1b1. |
| Use the OGD backup and app temperature if needed | The same OGD checks, then a newer temperature from the app if both publications are behind or missing. |

Choose **Use the OGD backup** to stop app temperature requests or **Off**
to stop both backups. These settings have no effect on forecast, PV or
warning requests.

## What you will see

For example, if the expected measurement is 16:20 and the latest official
station row is from 16:10, a validated App temperature from 16:20 can reach
the usual temperature chart. Wind, humidity and rain keep their OGD values,
timestamps and expiry. If only the App is available, only temperature is
supplied. The apparent temperature is unavailable while measurements from
different times would be needed. Hourly precipitation statistics come from
a separate official file.

Inspect the **temperature sensor** in Developer Tools. Its attributes
`observation_source` and `measurement_time` identify the actual source
(`ogd_station`, `ogd_aggregate` or `app_station`) and UTC observation time.
On the **weather entity**, use `temperature_observation_source` and
`temperature_measurement_time` if present. Otherwise use its ordinary
source and time. In mixed observations those ordinary attributes still
describe the OGD readings. Do not use the time of a Home Assistant update
as the time of a measurement.

## Limits and recovery

The public [App station file](https://s3-eu-central-1.amazonaws.com/app-prod-static-fra.meteoswiss-app.ch/v1/currentWeather.json)
is an observed interface. Its format or availability may change. Only a
numeric temperature and an exact station match with a ten-minute UTC
`smnTime` are accepted. The reading must be newer than the available OGD
temperature, due for this poll and less than 30 minutes old. An equal-time
OGD temperature takes priority again. Receiving the same reading twice
never extends its lifetime or rewinds the temperature during the session.

At setup and on regular polls, enabled entries share at most one additional
App request per ten-minute window, after the OGD checks. A manual refresh
does not initiate one. A five-second timeout, fixed HTTPS URL, no redirects,
a 2 MiB limit and no retry bound the extra work. The public file is the
same for all stations. No station ID, address or coordinates are sent to
the App endpoint. A failed App request leaves usable OGD data in place.
