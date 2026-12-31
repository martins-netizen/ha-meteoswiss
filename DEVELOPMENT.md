# Development branch

This repository is a fork of
[`LNKtwo/ha-meteoswiss`](https://github.com/LNKtwo/ha-meteoswiss).

## Documentation and communication language

Use **English** for GitHub project documentation, pull request titles and
descriptions, and maintainer-written project discussions. Canonical guide
filenames and current links use English names. Historical link redirects may
retain their old filenames, but their explanatory text is English.

Operator-specific documentation and conversation in ChatGPT remain **German**.
Do not copy private operating notes, hosts, account details or backups into this
public repository. UI translation catalogues remain DE/EN/FR/IT. Quoted provider
messages, exact UI evidence, place names and established identifiers retain
their original spelling.

Before merging a documentation PR, check language consistency, relative links
and anchors, factual status against its evidence, and required GitHub checks.
For changes to supported versions or setup steps, update the README, user
guides and changelog together. Keep historical release evidence scoped to its
published version.

## Supported Home Assistant versions

MeteoSwiss 8.6.1b3, 8.6.1b2, 8.6.1b1, 8.6.0, 8.6.0b3, 8.6.0b2, 8.6.0b1, 8.5.0 and 8.5.0b1 require **HA Core 2026.12.2 or newer** for the
[December security update](https://www.home-assistant.io/blog/2026/12/11/critical-security-update-in-home-assistant-2026-12-2/).
[Core 2026.12.2](https://github.com/home-assistant/core/pull/197772) redirects
ordinary `orjson` imports to `meteorjson` while retaining the original distribution.
Both test locks therefore still include `orjson`. The
[advisory scanner](docs/DEPENDENCY_ADVISORIES.md) fails on any active or
unknown result. The regular CI job can classify five known HA fixture findings
as an [isolated test warning](docs/DEPENDENCY_ADVISORIES.md#temporary-review-of-the-isolated-ha-fixture).

Published 8.3.5 through 8.4.2 declared HA 2026.11.0 as their minimum. Published
[8.3.4](https://github.com/martins-netizen/ha-meteoswiss/blob/8.3.4/docs/GETTING_STARTED.md)
declared HA 2026.8.3. The following comparison explains the earlier move to 2026.11.

Older Home Assistant Core releases pinned dependencies affected by published
security advisories. Core 2026.10.4 still used Pillow 12.3.0, which is affected
by several image-decoding vulnerabilities. Core 2026.11.0 provides a newer
dependency set with fixes for these known issues.
[Core 2026.8.3 pins](https://github.com/home-assistant/core/blob/2026.8.3/homeassistant/package_constraints.txt)
· [Core 2026.10.4 pins](https://github.com/home-assistant/core/blob/2026.10.4/homeassistant/package_constraints.txt)
· [Core 2026.11.0 pins](https://github.com/home-assistant/core/blob/2026.11.0/homeassistant/package_constraints.txt)
· [Core 2026.11.3 pins](https://github.com/home-assistant/core/blob/2026.11.3/homeassistant/package_constraints.txt)

| Dependency | Core 2026.8.3 | Core 2026.11.0 and 2026.11.3 | Example security advisory |
|---|---:|---:|---|
| Pillow | 12.3.0 | 13.0.0 | [GHSA-5x8w-8jj5-q52h](https://github.com/advisories/GHSA-5x8w-8jj5-q52h) |
| PyJWT | 2.13.0 | 2.15.1 | [GHSA-ffc3-869f-jxw9](https://github.com/advisories/GHSA-ffc3-869f-jxw9) |
| aiohttp | 3.14.3 | 3.14.5 | [GHSA-9xw5-w5jj-pvcg](https://github.com/advisories/GHSA-9xw5-w5jj-pvcg) |
| cryptography | 48.0.1 | 50.0.2 | [GHSA-g6cj-pr64-35w5](https://github.com/advisories/GHSA-g6cj-pr64-35w5) |
| uv | 0.11.31 | 0.13.6 | [GHSA-hq85-5cpj-mr62](https://github.com/advisories/GHSA-hq85-5cpj-mr62) |

## CI Python security baseline

The compatibility jobs request the latest stable Python **3.14** patch release
with `actions/setup-python`'s `check-latest: true`. A check before the first
dependency installation requires **3.14.10 or newer within 3.14** and
**pip 26.2.2 or newer**. It records the selected versions without local account
or file paths. An older cached interpreter or installer stops the job.

[Python 3.14.10](https://www.python.org/downloads/release/python-31410/)
blocks the compromised eMudhra intermediate CA keys in the `ssl` module and
includes additional security fixes. Future security advisories may require
raising this floor again. The latest-patch lookup is intentional; see the
[setup-python documentation](https://github.com/actions/setup-python/blob/5fda3b95a4ea91299a34e894583c3862153e4b97/docs/advanced-usage.md#check-latest-version).

Dependency installation uses pip with `requirements_ci_security.txt`, which
requires **certifi 2026.10.19 or newer**. A second check after installation
rejects outdated pip or certifi, verifies the selected HA version and reports
the uv policy before tests run. Prerelease package versions fail this check.
These floors follow the [Python security announcement](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576).

The minimum fixture uses **HA 2026.12.2** and the current fixture uses
**HA 2026.12.4**. The two environments have separate hash locks.
Each uses the corresponding official **pytest-homeassistant** release and the uv version pinned by that Core release. The installed check
requires **uv 0.13.4 or newer** in both jobs. The compatibility job sets
[`UV_OFFLINE=true`](https://docs.astral.sh/uv/reference/environment/#uv_offline)
for all steps, including HA subprocesses. A separate hash-checked pip step
supplies the test dependencies.
Regression tests probe the installed uv binary against a loopback-only index:
offline mode must make no requests, while a local positive control proves the
detector works. No public package index is used by this probe.

## Local compatibility checks

Run only a reviewed commit in a disposable Linux x86-64 checkout with Docker,
a non-root user and patched Python 3.14.11. The runner exports the committed
tree from `HEAD`. Uncommitted changes are excluded. Check the working tree
before starting. The Docker daemon is a privileged host resource. Never use
this recipe to run untrusted changes on a workstation with credentials.

The runner and the acquisition container need network access to pull the
digest-pinned Python image and fetch hash-pinned files. The source builds
run offline without the original orjson and Pillow wheels. A separate offline
interpreter installs both wheels, verifies the original files and moves the
ImageMath files out of the test fixture. A read-only mount hides the original
orjson package before site initialization. Its distribution metadata remains
visible. Each job runs seven negative controls. Before and after each suite
it checks the mask, package records, import identities and Home Assistant
JSON operations. It also verifies basic Pillow operations and the absence
of ImageMath. The fixture is read-only throughout testing. The test container
has loopback only.

A Python patch change stops both roles until the image, digest and fixtures
are reviewed. Review changes to the archive, tools and isolation scripts
against the tested Git tree independently. Both roles must pass before the
CI job can assess the findings. Isolation applies only to the test fixture.

The five hash-pinned build wheels in `requirements_ci_build.txt` are audited
alongside the universal locks. The offline build uses a source archive only for
PyRIC. The Linux CPython 3.14 wheel for habluetooth must match its hash in
the corresponding HA lock. Acquisition fails if no compatible wheel is available.

```sh
export UV_OFFLINE=true
python scripts/check_ci_security.py bootstrap
(
  set -eu
  export RUNNER_TEMP="$(mktemp -d)"
  trap 'rm -rf -- "$RUNNER_TEMP"' EXIT
  export GITHUB_STEP_SUMMARY="$RUNNER_TEMP/coverage.md"
  HA_VERSION=2026.12.2 LOCKFILE=requirements_test_min.txt bash .github/ha-isolation/run.sh minimum
  HA_VERSION=2026.12.4 LOCKFILE=requirements_test.txt bash .github/ha-isolation/run.sh current
  cat "$GITHUB_STEP_SUMMARY"
)
```

The official test package version must match HA. The plugin registers itself.
[`home-assistant/core` test package](https://github.com/home-assistant/core/tree/2026.12.4/packages/pytest-homeassistant)
`tests/ha_helpers.py` supplies configuration-entry, clock and Recorder helpers.
`pytest.ini` disables the separate respx plugin so
HA can install its httpx alias first, and sets function-scoped asyncio fixtures.
Writable HA test configuration uses a temporary directory in both fixtures.

### Strict type checking

CI checks the entire integration and the retry call-site contract with strict
mypy in the **current** HA environment. Passing the integration directory
includes new Python modules automatically. The current role adds the hashed typing
wheels to its fixture and verifies resolution against both locks offline.
It runs the following command inside that container.

```sh
python -m mypy --strict --explicit-package-bases --follow-imports=silent \
  custom_components/meteoswiss tests/typing/retry_contract.py
```

Five sensor and binary sensor descriptions keep the mutable dataclass behaviour
supported by Home Assistant’s `FrozenOrThawed` metaclass. Mypy treats their base as frozen. Each class has a
line-specific `misc` exception for that inheritance check. Strict mode detects
unused exceptions, and entity metadata tests cover their runtime contract.

The retry contract checks return types, keyword and positional arguments, and
compatibility with `asyncio.create_task`. Three intentionally invalid calls
have error-specific ignores. If a future change accepts one of them, strict
mypy reports an unused ignore and CI fails. In the forecast client, mypy also
checks that daily aggregates consume numeric values and that the HTTP
helper receives a session. Both HA fixtures exercise gaps, zero values, Swiss
clock changes and session handling in their runtime tests. The warning client
returns a list of parsed alerts on a successful request. Its tests distinguish
an empty warning feed from a transport or parsing failure. The measured pollen
client distinguishes a missing station count from a measured zero. The modelled
client aligns pollen and air quality with the current provider hour and uses
the same HTTP session for the optional UV request. The current-weather client
checks the measurements before attaching the provider timestamp and optional
hourly preview. Only recognised integral WMO codes map to HA weather conditions.
For official station heating degree days, the source keeps missing amounts and
measured zeroes distinct and projects completed UTC periods to native Recorder
statistics. The HTTP transport handles bounded reads and conditional requests. The HGT
import checks native Recorder metadata, input rows and readback rows against
their respective Core types. Its completion callback wakes the waiting HA task
from the Recorder thread. The manager checks the 500-station limit under its
ownership-store lock so concurrent imports cannot exceed the limit accepted at restart.
An existing over-limit store still blocks ownership-dependent work and retains every entry.
When cleaning obsolete location placeholders from a stored repair, a missing
fixability flag keeps that notice non-fixable until the usual ownership check runs.
Legacy forecast cleanup rechecks entity ownership and state after reading Recorder
metadata. An existing statistic whose ID also belonged to another retained registry
identity is excluded from deletion by blocking confirmation of the plan.

### Current fixture update

Keep the current CI fixture on the latest stable Home Assistant Core release
when preparing a MeteoSwiss release. Pair Core with its matching official test
package and regenerate the universal hash lock from the fixture input. The
[2026.12.4 release](https://github.com/home-assistant/core/releases/tag/2026.12.4)
and [test-package source](https://github.com/home-assistant/core/tree/2026.12.4/packages/pytest-homeassistant)
define the current pair. Keep the minimum fixture at 2026.12.2 when updating
the current fixture independently.

[Core #199302](https://github.com/home-assistant/core/pull/199302) moved the
Bluetooth pins into the test package's base dependencies. The 2026.12.4
fixture requires `habluetooth==7.2.1` and `bluetooth-auto-recovery==1.6.4`.
The minimum fixture keeps 9.0.0 and 1.7.2 respectively. Keep the shared
`habluetooth<10` constraint while the minimum fixture still patches
`habluetooth.util.recover_adapter` without pinning habluetooth directly.

The existing two-environment security, graph, translation, regression, coverage,
universal-lock and advisory checks remain required. The aggregate `tests`
check requires both `HA 2026.12.2 (minimum)` and `HA 2026.12.4`. New operator
helpers must verify both exact names on the reviewed head.
Frozen publishers and release-specific evidence retain their original commit,
workflow names and checks; do not rewrite them to publish a different source.
The new minimum applies to the next package. The integration code, version
and existing releases are unchanged.
The station reload regression checks that exact entity IDs and the personal
name in HA's entity registry survive a station change. It also checks the
friendly name, which includes the device name in both supported fixtures.
These checks do not update the separately pinned validator containers, an
installed Home Assistant instance, or existing local environments. Those
runtimes and certificate stores need their own security review.

## Test dependency lockfiles

`requirements_test.in` and `requirements_test_min.in` declare the current and
minimum fixture inputs. Their corresponding `.txt` files are generated universal
lockfiles: direct and transitive test dependencies have exact versions and
SHA-256 hashes, with platform markers where required. A third input,
`requirements_typing.in`, pins mypy. Its universal lock applies only to
static checking in the current fixture. CI and the local recipe
install these lockfiles using pip's `--require-hashes` and verify the installed
graph with `pip check`. The separate certifi security constraint still applies.
The bootstrap pip version remains controlled by the pre-installation security
check; it is not supplied by either fixture lockfile.

Regenerate deliberately in an isolated maintenance environment with a patched
uv (at least 0.13.4, currently pinned to 0.13.8), outside the frozen
minimum fixture. These commands need network access; CI tests retain
`UV_OFFLINE=true` throughout:

```sh
UV_OFFLINE=false uv pip compile --universal --python-version 3.14.10 --generate-hashes --output-file requirements_test.txt requirements_test.in
UV_OFFLINE=false uv pip compile --universal --python-version 3.14.10 --generate-hashes --output-file requirements_test_min.txt requirements_test_min.in
UV_OFFLINE=false uv pip compile --universal --python-version 3.14.10 --generate-hashes --output-file requirements_typing.txt requirements_typing.in
```

An existing lockfile retains its resolved versions by default. For an intended
dependency update, add `--upgrade-package NAME` and review every resulting
change. Commit changed inputs and regenerated locks together. Run the complete
compatibility and coverage checks in each fixture and the typing check in the
current fixture. Keep generated hashes and upstream pins. When changing the minimum,
update the advertised requirement, CI matrix and matching HA/test-package pins
together. Keep private index URLs, credentials and machine-specific paths out
of the generated files.

## Complete test-lock vulnerability gate

The separate `Test dependency advisories` job queries known vulnerability
metadata for every package/version in the two fixture locks, the typing lock
and `requirements_ci_build.txt`, including foreign-platform markers. The existing required `tests` aggregate requires its
success alongside both HA fixtures, Hassfest and universal-lock verification.
The scanner has no ignore switch. Unknowns, changed findings and missing
evidence always block a review. For a PR or its verified squash into development,
[the five reviewed HA-only findings](docs/DEPENDENCY_ADVISORIES.md#temporary-review-of-the-isolated-ha-fixture)
can produce a CI warning on the first complete run. This requires a fresh
scan of every current pin and evidence from both isolated test roles.
New integration dependencies or affected imports block that classification.
A successful aggregate with a warning cannot authorize publication. Before
a release, run the separate strict audit on the exact candidate and review
its outcome independently. Version floors remain mandatory.

The isolated network job installs only the existing hash-pinned compiler/parser
subset after the same bootstrap security check. Before checkout the regular
job reads commit comments with the ephemeral read-only GitHub token and
records the response digest. Comments no longer authorize a warning.
The PyPI scanner receives no token, uses no
integration data and installs no HA fixture. The HA jobs keep uv offline.
The daily/manual `Dependency audit` runs the same scanner without the review
path. Both workflows retain `contents: read`, pinned actions and no persisted
checkout credentials. Actual scheduled execution and notification delivery need
separate evidence, as recorded below.

Manual hosted acceptance passed on 13 November 2026 in
[run 43389137603](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43389137603),
at reviewed merge `b144a0b73d81358f27fd6ecd89a47120c8a0a1b9`: all steps passed,
140 package/version pairs, zero active advisories and zero unknown results.
A later actual scheduled execution is confirmed by
[run 43593878148](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43593878148),
created **14 November 2026 at 12:15:09 UTC**, event `schedule`, completed
successfully at b2 source `f8ea38babdfd44354059927888fb54fd662e5696`.
Failure-notification delivery remains unobserved; successful execution does not
refresh owner-only alert/settings evidence.

From a supported hash-installed maintenance environment:

```sh
python -m scripts.check_dependency_advisories --json > dependency-advisories.json
```

The checker writes JSON to stdout and diagnostics to stderr, with no file-output
argument. The shell owns the chosen report path; CI uses its fixed runner-temp
path. The JSON records selected versions, all three lock inventories, active/withdrawn IDs,
unknown error codes and query start time. Only public package/version names are
sent to PyPI. The [full contract](docs/DEPENDENCY_ADVISORIES.md) records transport
bounds, proxy handling, response validation and limitations. A service outage
must recover before rerunning; a vulnerability needs a reviewed compatible
input/lock update and both full suites. Do not override HA pins or weaken the
aggregate/security gates. This check neither merges updates nor deploys HA.

## Scheduled dependency proposals

`.github/dependabot.yml` schedules weekly GitHub Actions and Python dependency
checks against the default `development` branch. The Python `uv` ecosystem reads
the existing `.in`/`.txt` fixture files. The generated headers identify the uv
compiler flags for universal resolution and hashes. Security alerts and security
updates are configured independently of the version-update schedule.

Python version proposals use `lockfile-only`, including transitive dependencies.
They must fit the reviewed input constraints; they do not automatically raise
the minimum HA version or independently update the matching HA/test-package
pins. Exact direct tool pins also need an intentional input change. Security
fixes that require a newer HA dependency set need a coordinated fixture and
baseline PR rather than an override of HA's pins. There are no ignored packages
or excluded fixture files in the Dependabot configuration.

A separate read-only CI job recompiles copies of all three locks with the
repository's hash-pinned uv compiler and compares package selections, versions,
extras, platform markers and hashes. It rejects a Linux-only lock even when
the Linux compatibility tests pass. The existing `tests` merge gate requires
this job as well as both HA fixtures and Hassfest. Network resolution is confined
to this maintenance job; the HA test jobs keep `UV_OFFLINE=true` throughout.

If an automated proposal fails the universal-lock check, inspect its intended
update and regenerate the affected locks with the commands above before requesting
review. Keep the resolved input versions, hashes and markers together. Do not
merge a proposal by disabling this check, changing the advertised minimum to
match an accidental update, or suppressing its security alert.

### Universal correction for PR #118 — 16 November 2026

The original [#118 proposal](https://github.com/martins-netizen/ha-meteoswiss/pull/118)
selected botocore 1.43.127, coverage 7.17.3 and josepy 2.3.0, but reduced
each lock from 138 to 123 selections and changed existing markers/extras.
The universal-lock job and both fixture contract tests rejected that output.
The observed files establish the incomplete result; they do not independently
establish the updater's exact internal command.

Start this correction from the current reviewed `development` lockfiles, not
from the shortened proposal. With the existing hash-pinned uv 0.13.6, apply
only its three intended version changes:

```sh
UV_OFFLINE=false uv pip compile --universal --python-version 3.14.10 --generate-hashes \
  --upgrade-package botocore==1.43.127 --upgrade-package coverage==7.17.3 \
  --upgrade-package josepy==2.3.0 --output-file requirements_test.txt requirements_test.in
UV_OFFLINE=false uv pip compile --universal --python-version 3.14.10 --generate-hashes \
  --upgrade-package botocore==1.43.127 --upgrade-package coverage==7.17.3 \
  --upgrade-package josepy==2.3.0 --output-file requirements_test_min.txt requirements_test_min.in
```

Both corrected locks retain exactly the 138 existing requirement keys, including
their extras and platform/interpreter markers. Only these three package versions
and their release hashes differ from the reviewed baseline; all other package
records, input manifests and the pinned compiler are unchanged. Re-run the
universal verification, whole-lock advisory audit and complete compatibility
recipe in separate fresh environments before requesting review. The existing
PR must then pass every check on its actual updated head and use the regular
approved merge path.

This repairs one update proposal. It does not make the managed updater a
universal uv compiler. Keep the existing guard for subsequent proposals;
maintainer-edited branches need their own fresh base/head check. No runtime,
HA minimum, integration version, workflow or published release changes here.

Review the actual managed update job and its proposal separately from graph
submissions or empty update checks. Before merging, bring the proposal branch
up to date with `development` and wait for all required checks on that exact
head. The strict branch policy requires this base alignment even when an older
head has green checks. Keep the required checks active and use the regular
approved squash-merge process. There is no automatic merge or HA installation.

### Verified managed proposals — 12 November 2026

Version updates are enabled for this fork. The first managed GitHub Actions
and pip jobs both reached the PR-creation endpoint successfully (HTTP 204),
created their proposals and completed the reviewed merge path:

| Ecosystem | Proposal | Merged update |
|---|---|---|
| GitHub Actions | [#100](https://github.com/martins-netizen/ha-meteoswiss/pull/100) | SHA-pinned setup-python 7.0.0 → 7.1.0 and CodeQL Action 4.37.9 → 4.39.3. |
| pip / requirements | [#101](https://github.com/martins-netizen/ha-meteoswiss/pull/101) | bleak 3.0.2 → 3.1.0 and regex 2026.11.7 → 2026.11.9 in both universal test locks. |

The initial Python proposal reduced each lock from 138 to 123 selections and
changed platform markers/extras. The universal-lock guard and its regression
test correctly rejected it. Both locks were regenerated with the native
universal uv compiler before merge: all 138 selections and their platform
conditions were restored, with only the two reviewed package versions and
their hashes changed. This correction is a reviewed maintenance step; future
pip-compile proposals still need the same universal-lock verification.

Both actual merge commits passed the eight regular checks, including HA
2026.11.0 and 2026.11.1 with 2,357 tests and 83 subtests each, the security and
coverage gates, and both universal locks with 138 selections. See the merge CI
for [#100](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43218969192)
and [#101](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43226584044).
The pip dependency-graph update after #101 also completed successfully; it is
separate from the required merge checks. This acceptance covers the configured
pip/requirements path; other package managers and lockfile formats require
their own acceptance. Published releases and HA installations are separate.

## Branch policy

The `development` branch is an integration branch for changes that have been
tested locally while the corresponding upstream pull requests are pending.

The following rules apply:

- `main` stays aligned with upstream `LNKtwo/main`.
- `fix/*` and `feat/*` branches stay focused on individual upstream pull requests.
- `development` combines the locally validated changes for continued testing
  and development.
- Own prereleases may be tagged from approved, tested `development` commits;
  they remain clearly identified as fork releases, not upstream releases.
- Changes should remain small and reviewable so they can be proposed upstream
  independently.
- This branch is not presented as an official MeteoSwiss integration release.

See `docs/ARCHITECTURE.md` and `docs/MAINTENANCE.md` for data contracts,
localisation, compatibility checks and release acceptance.

If upstream accepts a change, compare the accepted implementation and reconcile
it through a reviewed PR into `development`. Remove superseded local patches
in that PR without discarding fork-specific corrections. Do not rewrite or
force-push the protected integration branch to refresh its upstream history.
