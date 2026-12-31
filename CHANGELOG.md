# Changelog

## [8.6.1b3] — third beta

- With either live station backup enabled, Home Assistant checks a late
  station file again after three and six minutes. It skips the second
  check if the station has caught up. Off and Compare keep their usual schedule.
- A newer backup temperature keeps its own time and expiry. A current wind
  reading no longer hides a missing temperature from the backup checks.
  Only the individual station file gets extra requests.
- Both live backup modes now reject station rows with temperatures below
  −70 °C or above 65 °C on regular polls and rechecks.

[See the timing example and check your temperature source](docs/RELEASE_8.6.1b3.md)

## [8.6.1b2] — second beta

- If both official station files fall behind, you can use a newer
  temperature from the MeteoSwiss app for the same station. Check the
  source and measurement time on your existing temperature sensor.
- One menu replaces the two backup switches. Your existing choice carries
  over. App temperature stays off until you choose it.
- Wind, humidity and rain keep their own official sources and times.

[How to enable app temperature, check readings and turn it off](docs/RELEASE_8.6.1b2.md)

## [8.6.1b1] — first beta

- If your station file falls behind, you can use newer readings for the
  same station from a second official MeteoSwiss file. Existing sensors,
  history charts and automations can receive the readings.
- Check the source and actual measurement time in Home Assistant. The
  normal station file takes over again when it catches up.
- You can also compare the files in diagnostics without changing readings.
  Both options are off by default and require the ten-minute interval.

[How to try the reserve and turn it off](docs/RELEASE_8.6.1b1.md)

## [8.6.0] — 2026-12-28

- Enable **Apparent temperature in the shade** to see how it feels outside.
- Check for new station readings at the recommended times when using the
  default ten-minute interval. Late readings can still leave gaps.
- Chart hourly solar production estimates for today and the next four
  Swiss calendar days without a production meter. The existing 24-hour
  forecast and Energy settings stay in place.
- Optionally account for local shade and module temperature. Shaded panels
  can still receive diffuse light and reflections from the ground.
- Explore forecast dashboard examples in English and German.

[What's new, how to update and how to restore](docs/RELEASE_8.6.0.md)

## [8.6.0b3] — third beta

- Use `plant_hourly_forecast` on **Total PV yield (next hour)** to
  chart the combined hourly forecast for today and the next four Swiss
  calendar days. You can use it before you have a production meter.
- Keep the existing 24-hour forecast, daily totals and Energy settings.

[Beta installation, forecast checks and recovery](docs/RELEASE_8.6.0b3.md)

## [8.6.0b2] — second beta

- Align ten-minute weather station polls with the provider's recommended
  schedule. A cached response from the previous window can no longer
  suppress the next scheduled download during normal operation.
- Describe local shading with a horizon profile for each orientation or group
  of rows. The forecast accounts for direct and diffuse light separately.
- Optionally adjust PV yield for module temperature using hourly irradiance,
  air temperature and wind. Both corrections are off by default.
  The Energy dashboard uses the same corrected forecast.

[Beta setup, loss settings and recovery](docs/RELEASE_8.6.0b2.md)

## [8.6.0b1] — first beta

- Add **Apparent temperature in the shade** to the current weather device.
  See how wind and humidity affect how warm or cold it feels outside.
  The estimate uses existing data and leaves the air temperature unchanged.
- Include English and German forecast dashboard examples, YAML and previews.
  Both full dashboards require the Button Card frontend extension.

[Beta installation, sensor setup and recovery](docs/RELEASE_8.6.0b1.md)

## [8.5.0] — 2026-12-17

- Require **Home Assistant Core 2026.12.2 or newer**. Keep your existing
  entry and make a verified backup before updating through Marketplace.
- Show expected sunshine in hours for today and tomorrow, with a daily
  forecast for up to five days.
- Forecast irradiance for two optional PV module planes. Enter installed
  capacity per plane to estimate hourly and daily production in kWh.
  Compare the combined forecast with measured solar production in Energy.
- Follow the revised setup help in English, German, French or Italian.
  The guides show what changes when you select a forecast location and
  how to interpret the next hour of solar production.
- Keep the forecast calculations and settings from **8.5.0b1**.

[Release notes and update guide](docs/RELEASE_8.5.0.md)

## [8.5.0b1] — 2026-12-17

- Require **Home Assistant Core 2026.12.2** or newer. Update Core first
  for the [JSON security fix](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/).
  Keep your existing entry. Earlier releases retain their Core requirements.
- Show expected sunshine in hours for today and tomorrow, with a daily
  forecast for up to five Swiss calendar days.
- Add optional irradiance forecasts for two independently oriented PV
  module planes. Enter capacity in kWp per plane to estimate hourly and
  daily production in kWh, with system losses and a shared inverter limit.
- Make the combined production forecast available alongside measured solar
  energy in the Home Assistant Energy dashboard.
  [PR #174](https://github.com/martins-netizen/ha-meteoswiss/pull/174)

[Published beta notes and recovery steps](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.5.0b1)

## [8.4.2] — 2026-12-07

- Continue an existing circular wind direction series when a deleted registry
  entry claims only the arithmetic archive ID and the current sensor's
  ownership is clear. Recorder keeps both histories.
  [Issue #162](https://github.com/martins-netizen/ha-meteoswiss/issues/162) · [PR #165](https://github.com/martins-netizen/ha-meteoswiss/pull/165)

[Release notes and update guide](docs/RELEASE_8.4.2.md)

## [8.4.2b1] — 2026-11-28

- Continue an existing circular wind direction series when a deleted registry
  entry claims only the arithmetic archive ID and the current sensor's
  ownership is clear. Recorder preserves both histories. The archive
  attribute can be empty while its ownership is unclear. A conflict at the
  current sensor ID still blocks preparation.
  [Issue #162](https://github.com/martins-netizen/ha-meteoswiss/issues/162) · [PR #165](https://github.com/martins-netizen/ha-meteoswiss/pull/165)

[Beta notes and test steps](docs/RELEASE_8.4.2b1.md)

## [8.4.1] — 2026-11-28

- Start forecasts, natural-hazard warnings, pollen and air quality when the
  first current-weather refresh fails. Observation entities recover through
  normal polling once current values return.
- Record the age of stale station measurements in the setup log.
  [PR #163](https://github.com/martins-netizen/ha-meteoswiss/pull/163)

[Release notes and update guide](docs/RELEASE_8.4.1.md)

## [8.4.0] — 2026-11-26

- Promote the integration packaged in 8.4.0b3. Since stable 8.3.6, forecast
  location search adds Swiss-language aliases and a shorter setup flow.
- Forecast devices add hourly global and diffuse solar radiation, the
  strongest gust over 24 hours and the corresponding hourly gust series.
- The minimum Home Assistant Core version is 2026.11.0. The compatibility
  tests cover 2026.11.0 and 2026.11.3.

[Release notes](docs/RELEASE_8.4.0.md) · [Update guide](docs/ACCEPTANCE_8.4.0.md)

## [8.4.0b3] — 2026-11-26

Published as a [prerelease](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.4.0b3)
from [PR #158](https://github.com/martins-netizen/ha-meteoswiss/pull/158).

- Read 24 timestamped hourly gust forecasts on the 24-hour peak gust sensor.
  Dashboards and automations can use the series with their own thresholds.
  Entries use km/h, and missing hourly values appear as `null`.
  [PR #157](https://github.com/martins-netizen/ha-meteoswiss/pull/157)
- Includes the simpler forecast-location search prepared in 8.4.0b2.
  [PR #155](https://github.com/martins-netizen/ha-meteoswiss/pull/155)

[Beta notes](docs/RELEASE_8.4.0b3.md) · [Trying the beta](docs/ACCEPTANCE_8.4.0b3.md)

## [8.4.0b2] — unpublished candidate

- Enter the forecast postcode or place name directly after choosing Search
  during setup, Configure or Reconfigure. The result list and confirmation
  follow as before. The form keeps the query when a search returns no matches.
- The current compatibility job tests Home Assistant Core 2026.11.3. The
  minimum supported version is 2026.11.0.

[Beta notes](docs/RELEASE_8.4.0b2.md) · [Trying the beta](docs/ACCEPTANCE_8.4.0b2.md)

## [8.4.0b1] — 2026-11-23

- Search for selected postal forecast locations by their names in other Swiss
  languages. Results keep the MeteoSwiss catalogue name and postcode.
- See hourly global and diffuse solar radiation and the highest forecast wind
  gust over 24 hours on the forecast device. Hourly weather forecasts include
  gust speed. All values use the existing ICON Seamless request.

[Beta notes](docs/RELEASE_8.4.0b1.md) · [Trying the beta](docs/ACCEPTANCE_8.4.0b1.md)

## [8.3.6] — 2026-11-20

- Promoted the accepted 8.3.6b1 runtime. Since stable 8.3.5, the integration
  verifies ownership before changing older wind and heating-degree-day
  statistics, reports whole rain probabilities, parses station and pollen
  CSVs in worker threads, and runs strict type checks across the integration.
- Tests now wait for the initial background refresh before reading optional
  data after setup or reload. The integration code matches the beta apart
  from its two version fields. [PR #149](https://github.com/martins-netizen/ha-meteoswiss/pull/149)

[GitHub release](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.3.6) · [Release notes](docs/RELEASE_8.3.6.md) · [Update guide](docs/ACCEPTANCE_8.3.6.md)

## [8.3.6b1] — 2026-11-20

Published as a [prerelease](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.3.6b1)
from [PR #148](https://github.com/martins-netizen/ha-meteoswiss/pull/148).

- Recheck Recorder metadata and registry ownership when archiving old wind or
  heating-degree-day (HGT) forecast statistics. A conflicting owner or archive
  name blocks completion. Confirmed cleanup also checks for reused entity IDs
  before removing obsolete forecast statistics.
- Enforce the 500-station ownership limit when measured-HGT stations register
  concurrently. Handle older repair notices that lack the fixability flag.
- Return whole precipitation probabilities in hourly and daily HA forecasts.
  Halfway values round to the nearest even integer. The source keeps its precision.
- Decode and parse station and measured-pollen CSV downloads in worker threads.
  The measured-pollen history keeps the most recent 24 parsed rows.
- Run strict mypy on the full integration and the shared HTTP retry contract.
  CI checks provider clients, configuration flows, coordinators, entities,
  imports and repairs. Regression tests also cover whole-number weather codes
  supplied as numeric strings. The type checker and its dependencies are hash-locked.

[Release notes](docs/RELEASE_8.3.6b1.md) · [Existing-entry check](docs/ACCEPTANCE_8.3.6b1.md)

## [8.3.5] — 2026-11-19

Published as stable [8.3.5](https://github.com/martins-netizen/ha-meteoswiss/releases/tag/8.3.5),
release **450993306**, on **19 November 2026 at 07:12:57 UTC**.
Approved package [PR #132](https://github.com/martins-netizen/ha-meteoswiss/pull/132)
was signed and merged as `cc158cbdce07f015952275fba72e3c0160c63c80` after the
corrective source [PR #131](https://github.com/martins-netizen/ha-meteoswiss/pull/131).
Only the two component version fields changed from that source; the other 50
component files and all existing gates remain. Exact release/tag/body/latest
readback and preservation of the 23 older complete release records/tag refs
were independently confirmed. [Cumulative notes](docs/RELEASE_8.3.5.md) and
[dated evidence](docs/RELEASE_EVIDENCE_8.3.5.md) record scope and validation.

- Correct the actual ninth coordinator placement before stable 8.3.5. The
  measured-HGT class becomes canonical in `coordinator.py`; its old module
  re-exports that same class for compatibility. Keep constructor, retry,
  failure/ownership, identifiers and source/Recorder contracts.
- Publish calculated forecast HGT from the retained daily snapshot at each
  Swiss midnight. Its registered value and daily-mean attribute advance without
  waiting for the next source poll; local callbacks are cancelled on removal.
  Retain its existing availability, formula, identities and statistics policy.
- Reconcile current documentation overall: honest nine-class inventory and
  common-modules finding, measured-HGT vs forecast/wind history, current UI,
  source schedules, lifecycle/removal, actual scheduled-audit evidence and
  publication/acceptance stages. Preserve all dated release evidence.
- Retain the agreed serious, clear stable 8.3.5 introduction. The corrective
  source is regularly merged as #131; the stable package and its publisher bind
  to that actual source. B7 sight acceptance and earlier cleanup reports stay
  closed; the new HGT clock has its own native regression evidence.

## [8.3.5b7] — 2026-11-18 · Gold privacy, state boundaries and quality evidence

- Prepare approved signed source PR #129 at
  `8887597ebf8567b5969ee70b8f9dd6f261603aec` as the b7 test package.
  Change only two component version fields; retain all 50 non-version component
  files, dependency locks, workflow/check policy and the exact 51-rule index.
- Add fixed Publisher V1.14, current release/upgrade guidance and a short normal
  existing-entry check. Preserve all 22 earlier releases/tags and latest stable
  8.3.4. Package validation, publication and installed acceptance are separate;
  availability follows the release catalogue.
- Complete the engineering evidence through Gold with a reviewable 51-rule
  index, native fixed-service and complete entity-metadata inventories, and
  fresh current-run JUnit/coverage verification in both existing HA jobs.
  Retain every strict coverage, dependency, security and workflow gate.
- Minimize diagnostics at the complete native HTTP boundary: typed saved-config
  allowlist, no redundant station IDs in persistent notices, and metadata-only
  startup sanitization of the exact old notice before diagnostics registration.
  Preserve dismissal, creation metadata and exact cleanup consent in its form.
- Publish warning validity changes and forecast UTC-hour/snapshot expiry changes
  through entity-owned local clocks. Preserve source polling, identifiers,
  forecast subscribers, cancellation and queued-callback invalidation.
- Use INFO for handwritten optional UV/catalogue outage and recovery messages,
  retaining once-per-transition logging and native Core coordinator handling.
- Reconcile README, architecture, source schedules, metadata/name guidance,
  applicability and privacy/security boundaries. Preserve the dated b6 matrix
  as historical evidence; the completed source assessment is not an official
  tier or independent certification. B7 preparation does not install HA.

## [8.3.5b6] — 2026-11-17 · HGT ownership and precipitation import bounds

- Package the pending-import HGT ownership correction from PR #121 and bounded
  precipitation source/import correction from PR #123. Retain existing entries,
  statistics IDs and accepted obsolete-forecast cleanup; no new archive or purge.
- Keep the HA 2026.11.0 minimum and use 2026.11.0/2026.11.2 CI fixtures. Change
  only two component version fields when packaging the approved source; keep all
  50 non-version component files, dependency locks and existing quality gates.
- Add fixed Publisher V1.13, current release/upgrade guidance and a short
  existing-entry read-only acceptance protocol. Publication follows the release
  catalogue; package and installed acceptance have separate evidence.

- Bound official hourly precipitation import plans to four unique canonical
  station CSVs and one 300-second source/parser-wait deadline. Validate station/
  periods before I/O, reject present malformed relevant assets and non-CSV
  headers, and enforce destination binding on direct CSV calls. Isolate rejected
  optional precipitation setup from required observations. Retain valid
  partial files and real zero, propagate cancellation and ignore late executor
  results. Preserve statistics IDs, correction order, native queue semantics,
  polling and existing per-response/retry limits. Add resource/failure/native
  regressions and document period-level completeness and executor limits.

- Advance the current CI fixture and its matching official test package to
  Home Assistant 2026.11.2. Preserve the 2026.11.0 minimum, all 138 universal
  selections/extras/platform markers per lock, the other 136 current package
  records/hashes and every existing security/coverage gate. Update active
  contributor guidance and record PR #121's completed source checks; retain
  historical release evidence and frozen publishers. This is test maintenance
  without an integration runtime, version or published-package change.

- Preserve measured-HGT station ownership when a station change/removal cancels
  an initial import with native Recorder writes still queued. Serialize retired
  checks with refreshes and wait for native completion before treating empty
  metadata as absence. Retain provenance and the existing blocked notice on
  uncertainty; preserve exact-target consent, IDs and unrelated history.
  Add native pending-write/lifecycle regressions and reconcile current
  architecture, quality and b5 publication/availability documentation.

- Regenerate both universal test locks for [PR #118](https://github.com/martins-netizen/ha-meteoswiss/pull/118):
  botocore 1.43.126 → 1.43.127, coverage 7.17.2 → 7.17.3 and josepy
  2.2.0 → 2.3.0. Retain all 138 selections per fixture, existing extras,
  platform markers, HA/fixture pins and security/coverage gates. These are
  development/test dependencies; the published 8.3.5b5 package is unchanged.

## [8.3.5b5] — 2026-11-16 · measured HGT recovery test package

- Package approved PR #119 at `6873c0390cb276dc6afa2c347d055e995d7bf956`:
  bounded native retries after transient source/Recorder failures; keep the
  normal six-hour cadence after verified success and all ownership safeguards.
- Preserve all 50 non-version component files, existing statistics, accepted
  b3 cleanup, the Core 2026.11.0 minimum and every dependency/CI gate.
- Add Publisher V1.12 and the [focused existing-entry check](docs/ACCEPTANCE_8.3.5b5.md).
  Publication/availability follows the release catalogue; package checks and
  live HA acceptance remain separate. No b5 publication or installation is
  inferred from source checks. See [package notes](docs/RELEASE_8.3.5b5.md).

- Retry transient measured-HGT failures through Core after 60 seconds with
  bounded backoff up to 15 minutes, instead of waiting six hours after a
  failed initial refresh. Restore the normal interval on success; preserve
  conflict repairs, disabled polling, unload cancellation and all native
  statistics/ownership safeguards. [Recovery scope](docs/HGT_RETRY_RECOVERY.md).

## [8.3.5b4] — 2026-11-15 · published measured HGT test prerelease

- Package approved PR #115 at `29d9bc73b2ad0dedc91c73cf167f46223330d22a`:
  official station HGT 12/20 daily/monthly/annual history, historical backfill,
  continuing corrections, explicit gaps/zeroes and verified native Recorder
  commits. Keep measured and forecast identities separate.
- Add the translated latest-observed-day entity and exact-target retired-station
  cleanup. Final integration-entry removal also removes owned OGD HGT products,
  while preserving ordinary sensor history and unrelated statistics. Share
  station ownership across entries and leave no replacement archive.
- Include PR #114's native test Recorder lifecycle correction and document its
  completed actual-merge verification; it needs no separate production update.
- Preserve all 50 non-version component files out of 52; change only the two
  version fields to 8.3.5b4. Add fixed Publisher V1.11 and its independent guard
  profile; preserve all old publishers, nineteen prior releases/tags, latest
  stable 8.3.4, dependency locks, workflow files and existing quality gates.
- Reconcile README, active source/upgrade/repair/privacy/quality guidance and
  the [package notes](docs/RELEASE_8.3.5b4.md). The actual minimum remains HA
  2026.11.0; the separate Core Marketplace display mismatch is documented.

Published as release **446375287** at **21:20:21 UTC** from approved regular
PR #116 merge `a6a233513ac8e7c5937f9c41eee085e76108e801`. Ten head and nine
actual merge checks passed; release/tag/body and all nineteen previous releases
are independently verified. Installation and the
[focused measured-HGT acceptance](docs/ACCEPTANCE_8.3.5b4.md) remain separate.
Existing b3 cleanup acceptance stays closed; full Gold and independent review
remain open.

## [8.3.5b3] — 2026-11-15 · native HGT cleanup test prerelease

- Add a native recommended cleanup repair for obsolete HGT forecast statistics
  across direct upgrades and b2 archives. Include disabled sensors and attributable
  retired season identities. Explicit confirmation deletes complete selected
  Recorder series and metadata, verifies absence and clears cached references;
  opening a repair never counts as consent. Keep unrelated statistics and IDs.
- Update upgrade, repair, architecture and privacy/security guidance. Record
  official OGD HGT parameters and the separate measured-series implementation
  boundary. This cleanup is included in b3, not immutable b2, and does not yet
  implement the measured HGT importer.

Package accepted PR #112 (`9d7be4f935e751314bb950c70869bf09b143a6b1`): all
46 non-version component files remain identical; only manifest.json/version.py
become 8.3.5b3. Add fixed Publisher V1.10 and its independently tested profile,
retaining all previous publishers, eighteen older releases/tags and stable 8.3.4.
See [release notes](docs/RELEASE_8.3.5b3.md) and [focused acceptance](docs/ACCEPTANCE_8.3.5b3.md).
The source translation schema fix is included; confirmation/error texts remain.
Publication, installation and actual confirmed cleanup retain separate evidence.

## [8.3.5b2] — 2026-11-14 · HGT archive default test prerelease

Package accepted PR #110 (`71c4c6269ea0c06cc5d2c43db9b0a24d8e6e9c08`): all 44 non-version
component files remain identical; only two version fields change. See the
[release notes](docs/RELEASE_8.3.5b2.md), [upgrade default](docs/UPGRADING_8.3.5.md)
and [focused acceptance](docs/ACCEPTANCE_8.3.5b2.md).

- Archive compatible historical HGT forecast statistics by default using HA’s
  native metadata API. Verify the same metadata primary key and every metadata
  field before completing; retain all linked long-/short-term data and the live
  forecast identity. Keep the forecast without a measurement state class.
- Recompute Core statistics Repairs after verified archival and successful wind
  preparation so the resolved HGT state-class notice clears without deletion
  or manual dismissal. Preserve unrelated valid repairs and all existing wind
  archive IDs. Surface genuine archive/refresh conflicts in DE/EN/FR/IT.
- Add explicit archive-and-keep upgrade guidance, diagnostic attributes, bounded
  startup/cancellation handling and native all-field history-preservation tests.
  This fix is included in 8.3.5b2; published 8.3.5b1 is unchanged.

## [8.3.5b1] — 2026-11-13 · published test prerelease

Package regularly merged source `b144a0b73d81358f27fd6ecd89a47120c8a0a1b9`.
All 42 non-version component files are identical; only manifest.json/version.py
become 8.3.5b1. Published from regular packaging merge
`af1220249e672bd8a6742c73022a7c42aca2f20a` at 22:21:10 UTC,
release **444798178**; [publication evidence](docs/RELEASE_EVIDENCE_8.3.5b1.md)
confirms the immutable tag and exact approved body. Stable 8.3.4 remains latest.
B1 installation/visual operation and a bounded wind readback are recorded;
the separate HGT archival acceptance belongs to b2. The
[focused acceptance plan](docs/ACCEPTANCE_8.3.5b1.md) separates retained wind
history, HGT statistics, translated defaults and ordinary operation. Software
rollback alone does not undo the wind Recorder metadata transition.

- Check every selected package/version in both universal test locks against
  known PyPI advisories. Active advisories and unknown results fail the required
  `tests` gate; add the same read-only check on a daily schedule without ignore
  lists, dependency overrides or changes to the HA offline test policy.
- Make the advisory checker's TLS certificate/hostname validation explicit and
  emit JSON on stdout instead of accepting arbitrary file-output paths. Test
  real certificate rejection and preservation of files/symlink targets.

- Verify native DE/EN/FR/IT names for every exposed entity family, including
  retained choices and a full language round trip. Document the complete name
  inventory and separate technical compatibility strings from the Gold naming
  rule; component behaviour and published releases are unchanged.

- Use native DE/EN/FR/IT names for current-weather, modelled air-quality/pollen,
  warning and measured-pollen service groups. Retain English defaults, provider
  labels, raw station/postcode text, IDs, personal choices and Recorder history;
  see [service-group translations](docs/SERVICE_GROUP_TRANSLATIONS.md).

- Allow HA's user-confirmed removal of an empty service shell whose known
  entry-group identifier refers to an entry that no longer exists. Protect
  current/disabled/shared/bound/linked/ambiguous records; never automatically
  delete groups or Recorder data. See [the approval boundary](docs/DEVICE_REMOVAL.md).

- Preserve the two shared diagnostic helpers across owner unload, disablement,
  removal and changed startup order. Keep entity/device registry identities and
  personal choices, including labels and disabled service groups; hand off via
  an existing peer platform without reloading its weather sources. Bound pending
  setup, cancellation, shutdown and write failures; ambiguous records raise a
  four-language repair. Add native lifecycle and retained Recorder-history tests.
  [Ownership, limits and recovery](docs/SHARED_DIAGNOSTIC_LIFECYCLE.md).

- Schedule weekly GitHub Actions and pip dependency proposals with universal
  test-lock verification ([#99](https://github.com/martins-netizen/ha-meteoswiss/pull/99)).
  Record the completed managed PR-creation and merge checks in the
  [development guide](DEVELOPMENT.md#scheduled-dependency-proposals).
- Update SHA-pinned setup-python to 7.1.0 and CodeQL Action to 4.39.3
  ([#100](https://github.com/martins-netizen/ha-meteoswiss/pull/100)).
- Update the CI test locks to bleak 3.1.0 and regex 2026.11.9 while retaining
  all 138 universal selections per lock and their platform conditions
  ([#101](https://github.com/martins-netizen/ha-meteoswiss/pull/101)). Keep
  native uv regeneration and the existing security/coverage gates mandatory.

- Translate the station-catalogue and cache-statistics helper names and their
  two shared service-device names in DE/EN/FR/IT. Keep personal names, IDs,
  bindings, aliases, areas and enabled/disabled choices through reload and
  language changes. Preserve diagnostic states/attributes and English defaults.
  [Diagnostic naming and compatibility](docs/DIAGNOSTIC_TRANSLATIONS.md).
- Refresh the bounded security review with the owner's 11 November snapshot:
  no open Dependabot/code-scanning/secret-scanning alerts; all 67 closed
  Dependabot alerts marked fixed. This is a dated inventory, not a security guarantee.

- Prepare circular wind-direction statistics with HA's native wind device/state
  classes. Archive compatible arithmetic statistics through the supported
  Recorder metadata API, verify retention before continuing and keep the entity,
  unique/device IDs and personal registry choices. Block ambiguous transitions
  with a translated repair notice. Calm/invalid directions stay unknown.
  [Migration, chart impact and rollback](docs/WIND_STATISTICS_MIGRATION.md).
- Record the [privacy, architecture and security review](docs/PRIVACY_SECURITY_REVIEW.md),
  provider IP/location processing and remaining verification boundaries. Exclude
  common local credential/key files from Git; exclusions do not replace scanning.

- Correct forecast-based HGT metadata: omit the measurement state class so new
  predictions do not enter measured long-term statistics. Retain numeric values,
  units, IDs, personal choices, raw history and existing statistic rows. Native
  Recorder tests cover fresh compilation and retained history across reload.
  [Foehn/HGT review and chart impact](docs/SENSOR_METADATA.md) document why both
  keep no device class. The wind migration above is a separate bounded change.
- Document [Gold discovery applicability and service-group lifecycle](docs/GOLD_APPLICABILITY.md):
  record the two discovery exemptions with their reasons and retain partial
  dynamic/stale-device assessments for seven virtual groups. Component behaviour
  and published releases are unchanged by this documentation review.

### Home Assistant compatibility

New releases require Home Assistant 2026.11.0 or newer. The new baseline
uses updated Core dependencies that address published vulnerabilities
in older Core releases. [Core security rationale](DEVELOPMENT.md#supported-home-assistant-versions)

## [8.3.4] — 2026-11-07 · published stable release

**Why upgrade from 8.3.3:** verified HA 2026.11 compatibility with the matching
official HA test package and reproducible dependency locks; a cleaner first
setup with optional technical helpers initially disabled; clearer current-source
labels/attribution and virtual data-service grouping. Existing diagnostic
choices, names, icons and IDs are retained. See the
[practical release benefits](docs/RELEASE_8.3.4.md).

Published **7 November 2026 at 21:24:27 UTC**, release **437853341**, tag/source
**f4479897023fa35d7c2fcb4c4859c4de8861fdda**, after regular packaging PR #93.
The actual release/tag/body and latest-stable selection were independently
verified; all fifteen older tags, the accepted beta body and previous stable
release are retained. See [publication evidence](docs/RELEASE_EVIDENCE_8.3.4.md).

Promote published and operator-accepted **8.3.4b1 / ID 437718127**, source
`1e5c5d1a7fc1c18d520e99189ae4dd5894621706`. All 39 non-version component
files match; only manifest.json/version.py become 8.3.4. Fixed Stable Publisher
V1.7 and the thirteenth publication profile protect the accepted beta, version,
check, tag and latest boundaries. The HGT behaviour change in PR #92 is excluded.
Both actual merge jobs pass **2,225 tests plus 83 subtests** on HA 2026.11.0 and
2026.8.3 with unchanged strict gates. The [short actual stable update](docs/ACCEPTANCE_8.3.4.md)
remains distinct from publication and earlier completed acceptance.

## [8.3.4b1] — 2026-11-07 · published test prerelease; short operation check complete

Prepared from regularly merged #88/#89 source `5a7eae00963d47294281da8812cb1ede35713b7f`.
Retain all 39 non-version component files; only manifest.json/version.py become
8.3.4b1. Add fixed Beta Publisher V1.7, a twelfth publication regression profile
and [focused acceptance](docs/ACCEPTANCE_8.3.4b1.md). The beta package preserved all fourteen
existing tags, then-latest stable 8.3.3, CI/dependency locks and earlier publishers.
Published **7 November 2026 at 17:12:54 UTC**, release **437718127**, from
**1e5c5d1a7fc1c18d520e99189ae4dd5894621706** after regular packaging PR #90
and seven successful actual merge checks. The operator subsequently confirmed
**normal operation OK on HA Core 2026.11.0 / HA OS 18.4**, completing the
agreed short check. The reply follows the beta check request without separately
restating the integration version; it is not an independent registry or
alternative-provider audit. See [release evidence](docs/RELEASE_EVIDENCE_8.3.4b1.md).

- Label the alternative current-weather group as Open-Meteo / Weather Forecast
  API and attribute its current weather/sensor values to modelled Open-Meteo
  data. Keep the existing group identity and personal registry choices.
- Add native Configure/Reconfigure station round trips for both current-weather
  providers: pollen groups and entity bindings are reused, without deleting
  devices or entities. See [provider metadata](docs/PROVIDER_METADATA.md).

- Register the station-catalogue and cache-statistics helpers disabled by default
  only when first created. Preserve existing enabled/disabled choices, IDs,
  personal names and icons. Users can still enable either helper.
- Mark the seven virtual data-service device groups as services, retaining their
  identifiers, manufacturer/model labels and personal device names. See
  [diagnostic defaults and service metadata](docs/DIAGNOSTIC_DEFAULTS.md).

## [8.3.3] — 2026-10-30 · published and accepted stable release

Published **30 October 2026 at 18:21:55 UTC**, release **429354633**, from
**3d4fad2330c89f134eba208e8b2db55705177e7d**, then latest stable and immutable.
It was superseded as latest by 8.3.4 on 7 November 2026.
The operator subsequently confirmed **8.3.3 installed and normal operation OK**;
see [release evidence](docs/RELEASE_EVIDENCE_8.3.3.md). Retain published and operator-accepted
beta **d9fbc3fd49220b0ecc019d2babe0c173c46986f5 / ID 429321251**. Only two
component version files become 8.3.3; 39 others, HACS/CH, workflows, security
guards and four 219-key catalogues match. See [release scope](docs/RELEASE_8.3.3.md)
and the [short actual stable update](docs/ACCEPTANCE_8.3.3.md).

- Deliver native icons and translated source-update errors from reviewed #80/#81.
- Record the positive beta icon/personal-choice and operation report on
  HA Core 2026.10.4 / HA OS 18.4 without repeating earlier acceptance.
- Add fixed Stable Publisher V1.6 and an eleventh regression profile;
  preserve all thirteen older tags and every earlier publisher.
- Keep full Gold and other future engineering scopes separate.

## [8.3.3b1] — 2026-10-30 · published and accepted test prerelease

Published **30 October 2026 at 17:42:37 UTC**, release **429321251**, from
**d9fbc3fd49220b0ecc019d2babe0c173c46986f5**. The operator subsequently
reported icons/personal choices and normal operation OK on **HA Core 2026.10.4 /
HA OS 18.4**; see [acceptance](docs/ACCEPTANCE_8.3.3b1.md). Bundle reviewed
PRs [#80](https://github.com/martins-netizen/ha-meteoswiss/pull/80) and
[#81](https://github.com/martins-netizen/ha-meteoswiss/pull/81), whose combined
source is **c7c64d64e0efa582873d2e8e492531deb2aa6112**. Packaging changes only
two component version files; 39 other component files match that source.

- Resolve all 24 previous custom icons through native icons.json while retaining
  the same symbols and personal registry overrides. Backend states need not
  repeat a frontend-resolved default icon attribute.
- Translate 21 source-update failure sites through 19 stable DE/EN/FR/IT keys,
  preserving independent source failure, safe error chains and recovery.
- Add fixed Beta Publisher V1.6 and a tenth regression profile. Preserve all
  twelve earlier tags and latest stable 8.3.2, independently verified after publication.
- Keep the [release scope](docs/RELEASE_8.3.3b1.md) and
  [three-step visual check](docs/ACCEPTANCE_8.3.3b1.md) distinct from completed
  settings, first-install and restore acceptance. Remaining Gold work stays open.

## [8.3.2] — 2026-10-28 · published stable promotion of accepted 8.3.2b1

Published 28 October 2026 at 12:21:19 UTC, release **426633496**, from
**aea4c5eab0534a6e675a4f564bde7521df193c58**. It retains published and operator-accepted beta
**5a39c3cdbf31f0807f52bcb4acb26190cc1e8423**. Only the two component
version files change; 38 other files, HACS/CH, workflows and security guards
match. [Release notes](docs/RELEASE_8.3.2.md) and the
[short stable update](docs/ACCEPTANCE_8.3.2.md) define the scope. **8.3.2**
was latest until 8.3.3 on 30 October. The operator confirmed the actual download,
HA restart and working operation; see [evidence](docs/RELEASE_EVIDENCE_8.3.2.md).

- Retain the accepted complete Configure/Reconfigure transaction, retry-choice
  preservation, independent location roles and four-language confirmation.
- Record the positive five-step beta report on HA Core 2026.10.4; do not repeat
  those steps, clean installation or restore for a version-only promotion.
- Add fixed Stable Publisher V1.5 and the ninth publication test profile;
  preserve all eleven previous tags and every earlier publisher.
- Reconcile release, user-guide and quality evidence without claiming full Gold.

## [8.3.2b1] — shared location settings test prerelease

Published **27 October 2026 at 20:40:42 UTC**, release ID **425962004**,
from **5a39c3cdbf31f0807f52bcb4acb26190cc1e8423**. The operator reported all
five focused steps positive on **HA Core 2026.10.4**. Original packaging retained
reviewed PR #76 source **d6ae2a0b1ae9c195c9647f6b416d347891f91a74**: 38 component
files match; only manifest.json/version.py become 8.3.2b1. Add the fixed
V1.5 publisher, an eighth publication test profile and the
[focused acceptance](docs/ACCEPTANCE_8.3.2b1.md). Stable 8.3.1 remained latest
at beta publication; stable 8.3.2 followed on 28 October.
See [candidate notes](docs/RELEASE_8.3.2b1.md).

- Make the entry menu's Reconfigure route offer the same weather station/base
  coordinates, measured-pollen station, forecast point and warning postcode as
  Configure. Both routes share validation, staged confirmation, duplicate checks
  and protection against concurrent edits.
- Retain a selected forecast search/reset after a failed observation-source
  check, so retrying does not silently switch the action back to Keep.
- Translate the complete reconfiguration and combined confirmation in
  DE/EN/FR/IT. Preserve existing entries, entity identities, custom names,
  unrelated settings and legacy intervals; confirmed loaded-entry changes
  reload once through the existing listener.

## [8.3.1] — published stable promotion of accepted 8.3.1b1

Prepared 26 October 2026 from published and operator-accepted b1 at
**c7b20c78d4273a33ba8c6f06c1834fc2f22c8665**. Only two component version
files change; 38 others, HACS metadata and workflows match. [Release notes](docs/RELEASE_8.3.1.md)
and the [short stable update check](docs/ACCEPTANCE_8.3.1.md) define the scope.
Published **26 October 2026 at 12:54:24 UTC**, release ID **424249153**,
from **fa298ca72bf62da727797f9bfcacf95c83ffeaf1**; it was latest until 8.3.2.
The operator's actual stable HACS download is a separate evidence item.

- Promote the accepted repair notices and language-matched station-map help
  without adding runtime changes, settings migrations or polling.
- Record b1 publication and the operator's version/visual acceptance; retain
  completed first-install/restore and previous update evidence.
- Add Stable Publisher V1.4 with exact-source/check provenance, previous-stable
  and accepted-beta publication guards, latest selection and read-only retries.
  Preserve all nine existing tags and every earlier publication helper.
- Reconcile current guides and the quality evidence with the accepted b1 scope;
  full Gold remains separate.

## [8.3.1b1] — repair and station-map test prerelease

Published 26 October 2026 at 05:54:44 UTC, release ID 423899845; the operator
subsequently confirmed the requested version/visual check. [Candidate notes](docs/RELEASE_8.3.1b1.md)
and the [completed focused protocol](docs/ACCEPTANCE_8.3.1b1.md) retain the scope.
Stable 8.3.0 remains the normal installation route until 8.3.1 is published.

- Retain reviewed PR #70 runtime at 22004177b96adb4452fdbd116174915de4dc18cf;
  change only the two component version files for this package. Add fixed-profile
  Publisher V1.4, preserving all eight earlier tags and latest stable 8.3.0,
  with source/check/refusal/retry tests. Earlier publishers remain unchanged.

- Link to the official MeteoSwiss measurement-network map from weather-station
  help in setup and Configure, using the matching DE/EN/FR/IT page. Explain the
  map in the guides; station selection remains an explicit HA setting.
- Add a translated, entry-specific HA Repairs notice when a saved forecast
  selection is invalid. Link to the existing settings; clear only after a
  confirmed correction/reset, entry disablement or removal. Preserve unresolved
  and ignored notices through ordinary reloads. Provider outages remain source
  availability states, without configuration-repair notices.
- Exercise native settings/entry lifecycle, multi-entry isolation, cancellation,
  failed validation, source outages, cleanup and all four UI languages. Add a
  full line/branch gate for the repair helper without changing existing gates.
- Record the operator-confirmed successful production update from 8.2 to stable
  8.3 on 25 October 2026; completed first-install/restore checks remain closed.

- Record the completed HACS default-catalogue admission through
  [hacs/default #12593](https://github.com/hacs/default/pull/12593) on 24 October
  2026. Put normal HACS search first in installation and source-switch guides;
  retain custom registration as a fallback and preserve the configured HA entry.
- Reconcile publication/readiness/roadmap records with stable 8.3.0 and the
  completed catalogue review. Clarify how the Home Assistant Quality Scale guides
  documented engineering evidence for this custom integration. Earlier dated
  reviews and published tags retain their historical scope.
- Point the coverage checker's explanatory output to the rule matrix; retain
  every coverage threshold and refusal condition.

## [8.3.0] — promotion of accepted b4

Prepared24 October 2026 from published/accepted b4 at
**a8728e35837cc93ccc0ef0780e8f3dc2c0b65ce5**. Only two component version files
change;37 other component files, HACS and workflows match. [Release notes](docs/RELEASE_8.3.0.md)
cover the complete changes since 8.2.0 and the [stable update](docs/ACCEPTANCE_8.3.0.md).
Publication is established by the actual GitHub release, not this heading.

- Ship postcode/town/POI selection, named forecast devices, eight forecast
  sensors, complete Swiss calendar-day handling and a shared location dialog.
- Retain the station-local model condition, measured numeric values, source
  boundaries, lifecycle/privacy/HTTP corrections and four languages accepted in b4.
- Update current setup/migration/roles/quality documentation; preserve historical
  beta notes and all prior publication scripts.
- Add stable Publisher V1.3 with accepted-source, prior-publication, immutable-tag,
  exact-check, latest-stable and read-only retry guards.

## [8.3.0b2] — forecast display test candidate

Prepared 24 October 2026 from regularly merged PR #61,
**781ba3a41fafc2e8dd5bc5f867f55c646c4a2412**. Only the two component version
fields differ from that reviewed source; 36 other component files, HACS metadata
and workflows match. Publication and practical acceptance remain separate.
See [release notes](docs/RELEASE_8.3.0b2.md) and [focused acceptance](docs/ACCEPTANCE_8.3.0b2.md).

- Prepare Publisher V1.1 from the successfully used V1.0. It creates only b2 as
  a prerelease, preserves the published b1 tag and latest stable 8.2.0, and keeps
  the exact-source/check/receipt/no-rewrite guards. Reuse failure cases for both
  publisher profiles independently of the current root version.

- Separate selected-place forecasts from the existing current-condition device.
  Reuse the HGT device identity for a translated, location-labelled forecast
  group containing the eight existing scalars, HGT and a new forecast-only
  weather entity. Retain existing unique/entity IDs, custom names and options.
- Use only ICON model values for the forecast weather entity's current hour;
  missing/failed forecasts never fall back to station measurements. Reuse the
  existing coordinator without an extra request/cache/poller.
- After an explicit catalogue selection, the original weather entity exposes
  current conditions without hourly/daily forecast features. Select the new
  forecast entity for those cards/actions. Legacy base entries keep their
  combined interface for compatibility. See [display and migration](docs/FORECAST_DISPLAY.md).
- Record successful 8.3.0b1 publication and the operator-reported display issue;
  keep the published tag, original notes and baseline test protocol unchanged.

## [8.3.0b1] — location and forecast test candidate

**Packaging prepared on 24 October 2026; publication and focused HA acceptance
are separate steps.** [Candidate notes](docs/RELEASE_8.3.0b1.md) define scope and
limits. Runtime/source is reviewed PR #59 at
4c8169206fdcb8688a438c16a93f867a633a344f: only manifest/module versions differ;
36 other component files, CH/HACS metadata and workflows remain identical.

- Prepare the candidate-specific check/publish helper and its mocked refusal,
  provenance, immutable-tag, stable-preservation and uncertain-write tests.
  Publication is prerelease-only and does not contact Home Assistant.
- Prepare the targeted existing-temporary-HA acceptance checklist; retain
  completed clean-install, restore and stable-update evidence.

- Correct daily forecast fallback: require every expected Swiss calendar hour,
  with rain/probability assigned to the preceding hour and next-midnight bucket.
  Do not publish partial hours as whole-day extrema, totals or probability.
- Withhold native daily aggregates whose fixed-offset provider bucket does not
  match both Swiss midnights around DST. Preserve usable hourly forecasts;
  missing scalar daily values and HGT remain unknown rather than shifted.
- Request optional UV timestamps as Unix seconds; reject missing, future or
  stale timestamps without taking valid AQ/pollen down. Keep real zero and a
  valid response with a missing individual UV value distinct from outage.
- Move bounded observation CSV decoding/selection into HA's executor, preserving
  measurement selection, freshness, private failures and entity/statistic IDs.
- Reconcile release/setup/source/quality documentation with merged POI dialogs,
  completed HACS acceptance and the overall release review. Add a public
  private-reporting policy; keep 8.2.0 and historical release tags unchanged.

- Add explicit forecast-location setup and reconfiguration in DE/EN/FR/IT:
  search the official catalogue locally by postcode or town/POI, choose a
  labelled point without preselection, then confirm after an ICON check.
  Preserve other source locations/options/IDs; cancel/keep never writes a
  location, and an explicit reset restores the original base coordinates.
  Save selected coordinates/provenance offline, request known catalogue
  altitude and separate height-aware cache entries. Document the original
  limitation on alternative place names. Candidate acceptance remains.

- Add the bounded official forecast-point catalogue foundation with immutable
  type/ID identity and provenance, strict Latin1 CSV acceptance, local
  postcode/name/POI candidate search and a lazy borrowed-session client.
  Preserve ambiguity, enforce size/time/retry limits, coalesce fetches and
  retain old metadata explicitly on failure without labelling it fresh.
  The saved-location and translated-dialog packages now consume this foundation;
  existing entries retain their location until a deliberate confirmed change.

- Split hourly/archive precipitation into a pure source client/parser, explicit
  Recorder projection/import adapter and the actual HA coordinator in
  coordinator.py. Preserve hourly/weekly schedules, lookback, ordered corrections,
  statistics metadata/IDs, partial imports and all four availability errors.
  Keep source and executor cancellation private and non-queuing. All seven
  genuine coordinators are canonical; the agreed POI feature remains before
  release packaging.

- Separate modelled pollen/AQ and optional UV requests into pollen_openmeteo.py,
  composed by the real HA coordinator in coordinator.py. Preserve current-hour
  selection, four-attempt AQ retry, shared 30-minute cache/TTL, zero/partial
  values and independent UV availability. Suppress raw source exception chains,
  propagate cancellation/setup errors and retain all entity/lifecycle contracts.
  Keep the agreed POI feature in the next-release scope before packaging.

- Add eight numeric forecast sensors for today/tomorrow: native whole-day
  maximum/minimum temperature and precipitation, plus the highest hourly
  precipitation probability with every tied time window. Reuse the existing
  ICON forecast request. Handle missing/incomplete data, source expiry, Swiss
  midnight/DST and listener cleanup; bundle names in DE/EN/FR/IT. Keep forecast
  values separate from measured statistics. See docs/FORECAST_SENSORS.md.

- Separate the ICON client into forecast.py and define its actual HA coordinator
  in coordinator.py. Retain model, retry, cache, schedule and weather contracts.

- Separate the alternative Open-Meteo current-weather client from HA coordination.
  Keep cache TTL/freshness, failure pause, retries, partial/zero values, session
  ownership and entity identities. Define the real coordinator in coordinator.py
  and retain source parsing in openmeteo.py.

- Remove arbitrary path arguments from the local coverage checker. Read only
  repository-root coverage.json, reject symbolic links, and preserve every
  coverage threshold. Use Bash conditional expressions consistently in all
  three historical release helpers; their embedded publication logic is unchanged.

- Separate the measured-pollen CSV client from its HA coordinator. Keep the
  canonical coordinator in coordinator.py, with the same schedule, source-error
  messages, station choice, payload/history and entity identities. Reuse the
  unchanged UTC reference-time parser from weather_data.py for observations,
  measured pollen and hourly precipitation, avoiding a circular dependency.
  The client owns no session and exposes payload-free source errors; HA maps
  them to its existing unavailable/recovery behaviour. Four placement gaps remained at that step.

- Mark the optional station-catalogue diagnostic unavailable after expiry or a
  failed refresh instead of presenting retained metadata as current. Preserve
  last-good metadata, expose its count/status in redacted diagnostics without
  network access, and recover on a successful refresh. Keep identity and
  registry preferences unchanged. Move the warning coordinator out of the
  binary-sensor platform into coordinator.py with identical class behaviour.
  Record the remaining source-coordinator placement gaps explicitly.

- Schedule new observation entries automatically at 600 seconds and remove the
  polling field from setup/Configure in all four languages. Migrate existing
  intervals from entry data into options without changing the effective value;
  existing options take precedence. Preserve hidden legacy/other options when
  changing the measured-pollen station, together with entry/entity identities.
  Config schema 1.2 remains readable by stable 8.2.0; no release is implied.

- Share entity naming/attribution and repeated weather/AQ device metadata while
  retaining all nine family identity, grouping and lifecycle contracts. Report
  the declared integration version separately from the config-entry format in
  redacted diagnostics. Enforce above-95% coverage for every integration module
  while retaining the existing stricter source/flow and aggregate gates.

- Explain every setup/options field in DE/EN/FR/IT, localise the native weather
  source selector, and keep canonical English strings in sync. Clarify the
  independent observation, forecast, warning and measured-pollen locations;
  retain saved source keys, intervals and existing-entry behaviour.

- Remove unused camera/hydrology/SLF placeholders after checking imports and
  active platforms. Keep all active entities, the shared flood/avalanche warning
  feed and separately installed radar integrations unchanged.

- Analyze external-fork pull requests with the unprivileged CodeQL PR workflow;
  restrict upload permission to its analysis job and document actual-run checks
  for the first external contribution. Preserve pinned actions and branch rules.

- Bound every active HTTP source by its own HTTPS destination, refuse redirects,
  and enforce streaming wire/decompressed limits. Preserve official decade
  precipitation archives with a separate budget and retain source/identity/
  availability contracts. See [source hardening](docs/HTTP_SOURCE_HARDENING.md).

## [8.2.0] — first stable maintained-fork release

Published on **22 October 2026 at 06:52:40 UTC**, immutable tag at
`5a0bf684eb44fd54c4e91d7cbce9e90798b72fa5`. See
[release notes](docs/RELEASE_8.2.0.md) and [current readiness](docs/RELEASE_READINESS.md).

- Promote the operator-tested Beta2 component code without functional changes;
  only manifest/module versions become 8.2.0. Preserve HACS branch hiding,
  workflows and both immutable beta tags.
- Record the completed Beta2 new-setup/data check alongside the completed
  Beta1 runtime, HACS first installation and isolated restore evidence.
- Reconcile README/setup/migration, exact evidence and known security/quality
  limits. Keep POI, Silver/Gold and independent usability work separate.
- Derive guarded stable publisher V1.2 from Beta Publisher V1.1: read-only
  --check, exact approved protected merge, unchanged source/HACS/workflows,
  both beta tags and successful GitHub Actions checks; no HA access.

## [8.2.0b2] — pollen setup test candidate

Published on 22 October 2026 at 05:12:40 UTC. See
[beta notes and acceptance](docs/RELEASE_8.2.0b2.md).

### Changed

- Require an explicit measured-pollen station during initial setup for both
  weather sources. Save it in the same options used by Configure, retain it
  across weather-source retries, and explain the independent measurement and
  forecast locations in DE/EN/FR/IT. Existing entries retain their settings
  and the legacy fallback station. This change followed 8.2.0b1.
- Verify the measured-pollen choices against official station metadata and
  hourly STAC assets. Remove the unsupported station and retain all 15 verified
  choices during temporary gaps. Test both fresh and stale samples offline.
- Keep postcode guidance focused on the four-digit Swiss postal code in all
  four UI languages; remove the unnecessary internal App-code explanation.
- Hide default-branch downloads in the candidate HACS manifest, without
  changing the immutable first beta tag. Add guarded publisher V1.1 for the
  version-only package and the focused HA onboarding check.

### Documentation

- Maintain GitHub project documentation in English, including setup, migration,
  acceptance, quality reviews and development plans. Keep multilingual HA UI
  catalogues and quoted source evidence unchanged. Old guide paths redirect
  to their canonical English replacements.
- Reconcile completed beta publication and the operator-confirmed HACS source
  switch, clean first installation and recovery rehearsal. Track stable
  release gates separately from later POI/OGD and Silver/Gold development.
- Clarify that official rainfall source timestamps mark interval ends while
  HA statistic records use interval starts in UTC.

## [8.2.0b1] — first maintained-fork prerelease

This is a beta for explicit testing. Install only a published GitHub prerelease;
a branch or tag alone is not a completed release. See the
[release notes and known limits](docs/RELEASE_8.2.0b1.md).

### Acceptance — 20 October 2026

- The deployed `8.2.0b1` runtime at `0086b956d44b7144b242c5d5c1881d0b0650e524`
  completed its own 24-hour observation period on HA 2026.10.2. Code hashes,
  retained entity/statistic identities, personal settings and consumers matched
  the expected installation. Hourly rain statistics progressed without missing
  expected complete hours.
- The isolated optional UV request failure was correctly shown as unavailable
  and recovered on the next scheduled refresh. Other checked data stayed
  available. Forecast pollen is visually confirmed under Sensors; all twelve
  pollen categories were verified in the registry.

- At publication, clean first HACS installation and a source-switch rehearsal
  were not complete. The operator subsequently confirmed the HACS 2.0.5 switch,
  download, restart and initial visual success on 20 October. A clean first
  installation and isolated restore were subsequently confirmed on 21 October;
  see [current evidence and remaining setup finding](docs/HACS_ACCEPTANCE.md).
  No default-store listing or official HA tier is claimed.
- Add a guarded Mac publication helper. It checks the exact protected
  branch commit, unchanged accepted runtime/workflows, versions, CI and
  existing tags/releases before creating only the requested prerelease.
  Repeating it verifies an existing matching release without overwriting it.

### Changes

- Show modelled Open-Meteo and measured MeteoSwiss pollen under **Sensors** on
  device pages instead of **Diagnostic**. Existing entities update their category
  on setup/reload without changing their IDs, values or personal settings;
  technical cache and station-catalogue helpers remain diagnostic entities.

- **Breaking change before the first maintained beta:** retire the locally
  derived `precipitation_current_hour` sensor and its calculation. Only that
  entry's retired entity is removed on setup/reload; Recorder is not purged.
  Review dashboard/automation references before updating. Official hourly
  precipitation statistics and independently created helpers remain intact.
- Name measured station rain **Precipitation (10 minutes)** and alternative
  Open-Meteo rain **Precipitation (modelled interval)** in DE/EN/FR/IT. Keep
  existing precipitation unique/entity IDs and user display settings. Expose
  the measured 600-second interval and explain measurement-end timestamps,
  the station files' 20-minute publication cycle and official hourly totals.

- The original beta added beginner installation/migration guides in German;
  the current development documentation is English. Distinguish HACS
  software replacement from preserving the existing Home Assistant entry.
- Correct legacy sensor/source/roadmap documentation: verified warning codes,
  HGT 12/20, retired season/soil entities, actual source locations and honest
  coverage/release limits. No runtime files change in this documentation work.
- Prepare local 256/512 px brand icons, structured fork issue forms and an
  explicit HACS/release checklist without changing runtime code or deploying HA.
- Validate exact PR/push commits with the official digest-pinned HACS tool,
  read-only permissions and no ignored checks or automatic comments.
- Keep only current supported HACS manifest keys and distinguish the maintained
  fork's HACS display name. Branch-download hiding remains a release-promotion step.
- Move the warning client to App v3. The recorded drought warning was
  missing from the v1 feed. Avoid silently falling back to that feed.
- Verify all thirteen warning families against signed Android app 3.6.0: use
  0 for Wind, 4 for Slippery Roads, 5 for Frost and prepare 6 for Thaw. Ship
  DE/EN/FR/IT labels together and preserve event text, levels, bounds and IDs.
  Document the required dashboard/awning filter review before installation.
- Remove station identifiers, raw CSV fields and source URLs from observation
  logs, including debug-level HTTP exception chains. Let the coordinator report
  unavailable/recovery transitions once; keep expected decoding failures quiet.
- Validate station asset/row shapes and retain unexpected programming errors.
  Enforce full station-coordinator coverage and a 99.0% integration floor.

- Respect Retry-After HTTP dates as well as seconds during bounded retries;
  ignore malformed delay values and fail immediately on invalid URLs/TLS errors.
- Cover complete setup/reload/unload with and without Recorder, both current
  weather providers, zero/legacy coordinates and optional-refresh cancellation.
  Enforce full setup/retry coverage and raise the combined floor to 98.5%.
- Keep typed config-entry runtime state and entity-owned forecast listeners.
- Validate both setup providers, handle retryable form errors, and prevent
  duplicate legacy and current location entries.
- Skip trailing partial station publication rows while retaining measurement
  time, age limits, missing-field semantics, zero values and historical IDs.
- Add observation freshness/source attributes and failure/recovery regressions.
- Enforce full config-flow line/branch coverage; report all module coverage in
  both supported HA environments. Document remaining Silver and release gates.
- Clarify setup/settings text in all four bundled languages.
- Reject malformed warning postcodes in both setup paths, keep the form
  correctable and explain the required four-digit value in all four languages.
- Reject pollen/AQ feeds without valid current concentrations, preserve valid
  zeros/partial values, and keep optional UV failures local to that value.
- Bind forecast pollen sensors to coordinator availability/listener lifecycle;
  read AQ and measured pollen values directly on initial add and later updates.
- Use UTC seconds for pollen/AQ hours (including autumn DST) and invalidate a
  previous-hour cache entry even when its transport TTL has not expired.
- Test real HA entity failure/recovery, bounded transport retries, cancellation
  and safe logging; enforce full line/branch coverage for both pollen clients.

### Earlier candidate corrections

- Preserve unavailable warning feeds as failures; never turn HTTP errors,
  timeouts or malformed warning lists into an all-clear.
- Use HA-owned HTTP sessions, bounded request timeouts and transient retries.
- Align forecast conditions, daylight and UTC timestamps; preserve repeated
  DST hours, native daily totals and the forecast-only meaning of HGT.
- Reject stale observation times and retain unknown measurements as unknown.
- Select current-hour pollen/AQ values instead of midnight/future substitutes.
- Ship complete en/de/fr/it catalogues with reusable warning labels and an
  optional shared button-card template. Existing codes, IDs and history remain.
- Document architecture, source contracts, minimum/current HA tests, release
  procedure and live acceptance. Remove the unverified Platinum claim.

---

## [8.0.0] — 2026-07-31

### Tier 3 — Full Documentation, Code Polish, Production Ready

This is the final major release. The integration is feature-complete, fully documented, and ready for promotion.

### Added
- **Professional README** — complete rewrite with badges, feature table, sensor reference, FAQ, comparison, installation guide
- **docs/SENSORS.md** — full sensor documentation (all entities, units, sources, update intervals)
- **docs/API_SOURCES.md** — data source documentation (APIs, URLs, rate limits, attribution)
- **ROADMAP.md** — updated with all completed features (v6.0.0–v8.0.0) and future ideas
- **Binary sensor translations** — `any_alert`, `critical_alert` keys added to all 4 languages (de/en/fr/it)
- **Forecast pollen translations** — `pollen_birch`, `pollen_alder`, `pollen_grass`, `pollen_mugwort`, `pollen_ambrosia` keys added to all 4 languages
- `quality_scale: platinum` in manifest.json
- `iot_class: cloud_polling` in hacs.json

### Changed
- Version bumped to 8.0.0
- Removed `Platform.CAMERA` from active platforms (camera is placeholder, not functional)
- Inline `import traceback` replaced with `_LOGGER.exception()` in pollen coordinator
- Consolidated duplicate `dataclass` import in sensor.py

### Fixed
- **Undefined type hint** — `PollenMeasurement` replaced with `Any` in pollen_sensor.py
- **Unused import** — `json` removed from sensor.py
- **Unused imports** — `CONF_POSTAL_CODE` removed from openmeteo_coordinator.py and pollen_coordinator_openmeteo.py
- All translation gaps closed — every entity has translations in all 4 Swiss national languages

### Code Quality
- Zero undefined names
- Zero unused imports
- All entities have translation keys
- Consistent logging (debug for routine, warning for recoverable, error for failures)
- Proper `CoordinatorEntity` pattern throughout

---

## [7.0.1] — 2026-07-31

### Removed
- `diagnostics.py` — used `platform.diagnostics` which doesn't exist in HA. Removed to prevent import errors.

---

## [7.0.0] — 2026-07-31

### Tier 2 — Major Features

### Added
- **SLF Avalanche Bulletin placeholder** (`slf.py`) — documented all tested APIs, ready for future implementation
- **BAFU Hydrological Data placeholder** (`hydro.py`) — documented all tested APIs, ready for future implementation
- **Precipitation Radar camera placeholder** (`camera.py`) — documented all tested WMS/TMS endpoints
- **MeteoSwiss measured pollen** (`pollen_meteoswiss.py`) — hourly measured pollen from 16 Swiss stations via ogd-pollen STAC API
- **MeteoSwiss pollen sensors** — 6 measured pollen types (birch, alder, hazel, beech, ash, grass) with 24h history
- **Air quality sensors** — PM2.5, PM10, NO₂, O₃ from Open-Meteo Air Quality API
- **Heating degree days** (Heizgradtage) — SIA 381/3 calculation with daily and seasonal sensors
- **Snow depth sensor** — `htoauts0` from SwissMetNet
- **Foehn index sensor** — `wcc006s0`, uniquely Swiss
- **Soil temperature sensors** — 5 cm, 10 cm, 20 cm depth
- **Measured dew point** — `tde200s0` with Magnus formula fallback
- **Forecast extensions** — snowfall, freezing level height added to forecast coordinator
- **Pollen station selection** — 16 stations configurable in options flow

### Changed
- Pollen coordinator extended to fetch air quality parameters alongside pollen
- Config flow options expanded with pollen station picker
- Forecast coordinator now fetches snowfall and freezing level height

---

## [6.1.0] — 2026-07-31

### Added
- API timeout: 30s default on all requests (was 5min unset default)
- Circuit breaker: after 5 consecutive failures, pauses updates for 5 minutes

### Changed
- WMO weather code mapping centralized in `const.py` (removed 3 duplicate copies)
- Binary sensor migrated to `CoordinatorEntity` pattern (HA best practice)

---

## [6.0.1] — 2026-07-31

### Fixed
- Pollen coordinator now uses shared aiohttp session (session leak)
- Stations CSV loader uses shared session instead of creating orphan connections
- Forecast listener properly unregistered via `async_on_unload`

### Removed
- Dead code: `pollen.py` and `pollen_coordinator.py` (276 lines of unused HTML scraping)
- `aiohttp` from `requirements` (ships with Home Assistant Core)

### Changed
- Pollen coordinator logging from `info` to `debug` (reduces log spam)
- Minimum Home Assistant version: `2024.7.0` (WeatherEntityFeature requirement)

---

## [6.0.0] — 2026-07-31

### Stable Release — Clean Start

All previous versions (v5.0.5 – v5.2.2) have been removed. v6.0.0 is a fresh beginning.

### Fixed (Critical)
- **Shared session leak** — `alerts.py` and pollen coordinators closed the shared aiohttp session, killing all other coordinators with `RuntimeError: Session is closed`
- **Orphan session creation** — Coordinator fallbacks created sessions that were never closed (socket/FD leak)
- **Forecast listener leak** — Weather entity subscribed to forecast coordinator but never unsubscribed on unload

### Fixed (High)
- **Naive datetime** — `datetime.now()` replaced with timezone-aware `datetime.now(timezone.utc)` in alert logic
- **Traceback spam** — `import traceback; _LOGGER.error(traceback.format_exc())` replaced with `_LOGGER.exception()` across 5 files

### Removed
- Dead `VERSION` constant from `const.py`
- All legacy Git tags and GitHub releases (v5.0.5 – v5.2.2)
- Legacy documentation

### Added
- Fresh README with full feature documentation
- Proper device info, entity categories, and attribution

