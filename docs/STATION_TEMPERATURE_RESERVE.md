# When your station temperature stops updating

[Install 8.6.1b3 or restore the previous version](RELEASE_8.6.1b3.md).
Updating from [8.6.1b2](RELEASE_8.6.1b2.md) keeps your choice, including
app temperature if you enabled it. When updating from the two switches
in [8.6.1b1](RELEASE_8.6.1b1.md), app temperature stays off.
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
| Use the OGD backup | The station file first, then the official all-station file if the reading is late or the temperature is missing. This is what you get if both switches were on in 8.6.1b1. |
| Use the OGD backup and app temperature if needed | The same OGD checks, then a newer temperature from the app if both official files lack the expected temperature. |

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

<a id="station-rechecks-in-development"></a>

## Station rechecks

Starting with 8.6.1b3, the extra checks apply to both **Use the OGD backup**
options on the ten-minute schedule. **Off** and **Compare** keep their
existing behaviour. You do not need to change your settings.

| Time | What happens if the 16:20 station observation is late |
| --- | --- |
| 16:29:10 | Check the station, then the enabled backup sources as needed. |
| 16:32:10 | Check only the individual station file, even if the backup has caught up. |
| 16:35:10 | Repeat that check only if the station is still behind. |
| 16:39:10 | Start the next regular poll for 16:30. |

The two deadlines follow the scheduled poll, even when its response is
slow. Late callbacks are skipped. Setup and manual refreshes do not start
these timers. A missed check is never replayed. Disabling polling or
unloading the entry stops the checks.

A current wind reading can arrive before the station temperature. During
a normal source check, an official all-station row for the same time can
supply the missing temperature. The integration uses that entire row.
If the temperature is still missing, the app can supply it in the last
mode only. A station file with no temperature readings is treated as a
station without temperature for this check.

Both OGD files use the same checks on every poll and recheck, including
when backups are off. Each invalid measurement leaves a gap in that field.
For example, a temperature outside −70 to 65 °C cannot block an enabled
backup, and valid wind observations are still usable. A row with no usable
measurements of its own fails, even if an older row contains snow or
foehn readings. With backups off or in comparison mode, only empty snow
and foehn fields can use earlier readings. Invalid values stay missing.
A failed recheck leaves the previous backup and its original expiry in place.

### Which observation is current?

The individual file is read in order of measurement time, newest first,
regardless of line order. A timestamp must identify both the day and
the time. A date alone cannot imply midnight, and a week number cannot
imply Monday. Explicit midnight is valid. A line without a usable time
cannot establish what the station measures or supply a value. Equivalent
UTC times with different offsets count as one observation.

For example, suppose a station reports a 62 km/h gust at 12:00 UTC. At
12:10 the file contains 0 mm of rain and the only gust field is blank,
negative or NaN. The 12:00 observation remains visible as a partial update
with one newer time pending. A real 0 km/h gust makes 12:10 current.
A station reporting only rainfall can publish 0 mm on its own. A valid
three-second gust can establish that instantaneous data arrived, but it
does not supply a one-second gust.

With backups off or in comparison mode, an empty snow or foehn field
can use the nearest valid reading from the four distinct observation times
strictly before the selected time. A pending observation never supplies
these values. With live backups enabled the selected row stands on its own.

The [station parameter catalogue](https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn/ogd-smn_meta_parameters.csv)
defines the units and numeric types. The integration applies the following
limits to finite values with matching parameter IDs, where supplied.

| Measurement | Accepted value |
| --- | --- |
| Air temperature, measured dew point | −70 to 65 °C, −90 to 65 °C respectively |
| Relative humidity | 0 to 100%. Calculating dew point requires positive humidity and valid temperature. |
| Wind speed and one-second gust | Non-negative km/h |
| Wind direction | Whole degrees from 0 to 360. At 0 km/h the bearing is unknown. A measured gust remains valid. |
| Ten-minute precipitation, sea-level pressure | Non-negative mm and hPa respectively |
| Ten-minute sunshine | Whole minutes from 0 to 10 |
| Global radiation, snow depth | Non-negative whole W/m² and cm respectively |
| Foehn index | 0, 1 or 2 |

The app supplies only a numeric temperature in °C, with the same limits.
A measured dew point remains independent of any humidity gap. Only the
individual station file can supply a calculated dew point when that field
is missing. The live backup publishes a measured dew point or leaves a gap.

Range and whole-number checks run on the original decimal value. For
example, humidity just above 100% cannot round down to a valid 100%.
An empty cell is a missing value. A number such as `6_2` is invalid.
A nonzero decimal that would become zero or infinity is also discarded.
Whole measurements must fit the exact integer range of dashboard clients
(up to 2⁵³ − 1). These checks leave other valid fields intact.

Each OGD header and measurement must fit on one physical line. A quoted
field spanning two lines could assign the next station's wind or temperature
to the preceding station. Both readers reject the file in this case, as
they do for other CSV quoting errors. Quotes within a single record remain
valid. A stray quote inside an unquoted number invalidates that field.

Duplicate column names, misaligned rows and conflicting measurements for
the same UTC time make the station file unusable if they affect the chosen
observation, a newer pending time or a time in the optional history window.
The aggregate reader excludes a station with conflicting entries. The
comparison uses the original decimal values, so 62 and 62.0 agree even
though genuinely different decimals can round to the same float. A blank
and an invalid reading conflict. Swapping their order must never restore
an older snow or foehn value. An enabled backup remains eligible on a
regular poll.

If the app already supplied 16:20, a 16:10 station reading can improve
older wind data while the 16:20 temperature keeps its own timestamp.
An official station temperature for 16:20 takes priority as soon as it
arrives. Apparent temperature can then return if the station also supplies
the necessary humidity and wind. An unchanged temperature with a later
measurement time is still a new observation.

The observation coordinator's diagnostics include `station_rechecks` in
live modes. Counters reset when the entry reloads. `requests` counts
station requests started by this entry and `shared` counts results reused
from another entry. `failed` counts unsuccessful reads, including shared
failures. `updated` counts station updates accepted by this entry.
`newer_temperature` counts advances in temperature measurement time,
including recovery from a missing value. `caught_up` counts updates that
met the station target. A source change at the same measurement time
can count as a recovery without advancing the temperature clock.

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
