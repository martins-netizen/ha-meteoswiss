# Official OGD station reserve in 8.6.1b1

[Try the beta or turn the reserve off](RELEASE_8.6.1b1.md)

On 29 December 2026 a station file returned HTTP 200 while its latest
measurement was several hours old. The official all-station file had a
newer observation for that same station. The integration uses the UTC
measurement time in each publication to decide which reading is newer.

See the MeteoSwiss [automatic weather stations documentation](https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations)
and [all-station CSV](https://data.geo.admin.ch/ch.meteoschweiz.messwerte-aktuell/VQHA80.csv).
This second file provides the latest main parameters. It has no history.
The reserve makes no requests to the App station service.

## Two optional modes

Both options default to off. They apply to MeteoSwiss stations on the
600-second schedule. Configure or reconfigure the existing entry.

- **Compare official OGD reserve (experimental)** alone checks for a newer
  candidate after scheduled primary updates. It leaves the published
  measurements, availability and automations alone. Setup and manual refresh
  do not initiate comparisons.
- **Use the official OGD reserve for live readings (experimental)** takes
  priority. At setup and on scheduled updates it checks the primary first.
  If the expected observation is missing or the primary fails, the
  coordinator can select a newer row before notifying Home Assistant.
  Manual refresh does not initiate an extra reserve request.

## Which observation reaches the sensors?

The normal checks run nine minutes and ten seconds after each ten-minute
boundary. The reserve must match the station ID and have a valid UTC
ten-minute timestamp no later than the expected slot. Conflicting duplicates
are rejected. Live use requires a valid temperature, a reading less than
30 minutes old and a newer measurement than the available primary reading.
An earlier timestamp cannot replace the last published one in this session.
A repeated reserve timestamp cannot overwrite the last reading or extend
its lifetime. At the same timestamp the primary file takes precedence again.

In live mode the integration uses one station row at a time. Missing fields
can stay unavailable even if an earlier observation supplied them. The
reserve does not reconstruct hourly precipitation, forecast conditions,
alerts or PV estimates. Individual station observations retain their
one-hour age limit. A reserve observation expires at 30 minutes from
measurement, even between polls. Check any stricter age limits in your
automations against the actual measurement time.

Existing station sensors and the current weather entity expose
`measurement_time` and `observation_source` in live mode. The source is
`ogd_station` or `ogd_aggregate`. Recorder keeps its normal timeline.
Neither mode rewrites history or changes dashboard configuration.

## Requests and diagnostics

Opted-in entries share at most one reserve request per ten-minute window
with a five-second budget. The download uses a fixed HTTPS host, rejects
redirects and limits the decoded file size. There is no additional retry.

In comparison mode diagnostics include the status, expected observation
slot (`target_time`), evaluation time (`comparison_time`), primary and
candidate times when known and the number of measured fields. All times
are UTC. At export, `comparison_current` reports whether the evaluation
belongs to the latest due slot. A current evaluation can still have no
usable candidate. The export omits the raw file and other stations.
