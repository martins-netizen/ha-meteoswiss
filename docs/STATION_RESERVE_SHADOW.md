# Experimental station reserve — draft for 8.6.1

## Why

On 29 December 2026, a per-station OGD file returned HTTP 200 with a
measurement several hours old. The documented all-station OGD publication
contained a much newer observation for the same station, including temperature,
humidity, precipitation, wind and gusts. A successful HTTP response is not
proof of a fresh observation. The individual station file remains the primary
source; the separate official publication is the preferred reserve.

Source: MeteoSwiss, [automatic weather stations and all-station download](
https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations).
Both products have ten-minute measurement timestamps in UTC. No re-dating
with the HTTP time. The all-station file contains the latest main parameters,
not a time series.

## Draft scope

- In Configure or Reconfigure for a MeteoSwiss station, optionally enable
  **Compare official OGD reserve (experimental)**. Defaults off. This option
  has an effect only with the normal 600-second station polling interval.
- At the existing scheduled x9:10 refresh, after the primary coordinator
  has published its result, compare only if the expected timestamp is missing.
  Setup, manual refresh and other polling intervals do not initiate a probe.
  The existing HA scheduling and primary circuit breaker remain unchanged.
- At most one shared official-aggregate request per ten-minute window across
  opted-in station entries, with a five-second budget, no extra retry, fixed
  HTTPS host, no redirects and bounded decoded size. Identical station rows
  deduplicate; conflicting rows are rejected. A stale or future sample never
  becomes a fresh one.
- Require the exact station ID, real UTC ten-minute measurement time,
  timestamp no newer than the expected slot, age no greater than 30 minutes,
  and strictly newer time than the primary observation. Do not regress the
  shadow timestamp. Missing and malformed values stay missing. The same
  station normalization is used for compatible parameter IDs. Do not
  synthesise a historical hourly rainfall total, or combine current and
  older rows into a fictitious observation.
- Diagnostics record only a bounded status, expected measurement slot
  (`target_time`), time that the comparison result was determined
  (`comparison_time`), primary measurement timestamp if known, candidate
  timestamp and count of measured fields. All timestamps are UTC.
  `comparison_current` is computed when diagnostics are exported, not when
  data arrive: it is false before the first comparison, after a missed
  or expired slot, or if the recorded comparison is in the future. A
  true flag means the last completed evaluation belongs to the latest due
  ten-minute slot, not that the candidate is new or that sensors are available.
  Repeated candidate timestamps are not new observations. No raw station file, other stations, or private
  location information is exported. A candidate **does not** replace HA
  data, change availability, or affect automations. Disable the option to
  stop shadow requests after the normal integration reload.
- The App station format is an offline-only temperature parser in this
  draft. There is no runtime App request, no App option and no production
  fallback. Only after confirming a suitable source contract and testing
  source attribution, future-time rejection, temperature-only isolation and
  eventual OGD confirmation should a separate activation be considered.

At most 144 aggregate requests per day per running HA instance if the
primary is delayed in every regular window. No additional requests for
complete primary windows; multiple stations share the same request.
The future App request count is not established by this implementation.

## Forecasts during an observation outage

The independent forecast Weather entity is intended for forecast cards.
In HA select the Weather entity on the forecast device, not the
station-current Weather entity, when building the five-day forecast card.
Forecasts remain available only while the forecast source itself has a valid
snapshot. Current temperature, humidity, etc. still show unavailable if the
station source fails; never pass modelled temperature as measured temperature.
PV forecast data has its own source and remains separate. No dashboard
configuration is changed by this draft.

## Before productive fallback

The candidate should first be observed in shadow mode on the supported HA
versions. Record actual source timestamp and candidate applicability, compare
against later primary data where possible, and examine prolonged failure,
partial rows, recovery, cancellation and unloading. A productive whole-row
official OGD fallback requires a subsequent reviewed change: provenance per
measurement, no regressing published timestamps, exact source identity,
source-age expiry and clean return to the primary when it catches up. It must
not weaken downstream freshness or safety thresholds. App use, a merge,
release and installation are separate from this draft.

This is not a change to published 8.6.0 or a release announcement.
