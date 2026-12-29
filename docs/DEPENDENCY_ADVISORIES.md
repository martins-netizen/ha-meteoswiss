# Complete test-lock vulnerability checks

**Status:** implemented CI/security control introduced after PR #106 and
verified on the actual #107 merge. The dated evidence below retains that scope.
CI checks both HA/pytest-homeassistant fixtures (minimum **2026.12.2**,
current **2026.12.4**) and the mypy toolchain. Re-run the complete audit for each
candidate. [Fixture and integrity contract](../DEVELOPMENT.md#current-fixture-update).

The `Test dependency advisories` CI job checks all three universal lockfiles
and the five pinned wheels in `requirements_ci_build.txt`.
The existing required `tests` aggregate also requires this job to succeed.
A separate `Dependency audit` workflow runs the same scanner daily at 05:17 UTC
and supports manual dispatch. Every active or unknown result blocks that
workflow. GitHub controls scheduling and notifications.

## Inventory and result

The checker reuses the strict hash-lock parser. It includes every selection,
including Windows/macOS markers, and deduplicates only identical package/version
pairs. Each HA lock contains 138 selections. The versions of Core,
pytest-homeassistant, habluetooth and bluetooth-auto-recovery differ,
giving 142 distinct pairs across the two locks. The typing lock adds five
distinct pairs across its six selections. The isolated builder adds five
more, for **152 distinct package/version pairs** overall. Inputs are bounded and symlink locks are rejected.

[Core 2026.12.2](https://github.com/home-assistant/core/pull/197772) redirects
`orjson` imports to `meteorjson`. Both locks retain `orjson==3.13.0` as required
by Core and `webrtc-models`. Its advisories still count in the full audit.

For each pair, it requests PyPI's [release-specific JSON metadata](https://docs.pypi.org/api/json/#get-a-release)
and verifies the returned package and version. PyPI supplies known advisories in
`vulnerabilities`; a valid upstream `withdrawn` timestamp records a retraction.
The checker blocks on every active advisory, regardless of severity or whether
a patched version is available. A missing/invalid inventory, identity mismatch,
invalid withdrawal, future withdrawal or failed request is an unknown result
and also fails the job. The CI classification below runs only after the full scan. Only valid, already effective withdrawals are excluded.
There are no package exclusions, ignore lists or alternate-index switches.

## Transport and supply-chain boundaries

Scanner requests use only `https://pypi.org/pypi/<project>/<version>/json`, with verified
origin TLS, no redirects, a two-MiB response limit and a ten-second socket timeout.
The client retains Python's secure default context and explicitly requires
certificate validation and hostname checking, including at the HTTPS handler.
Eight workers perform at most two attempts per pair. Only transient transport
errors and selected transient HTTP statuses can retry, with one second of delay;
an excessive/invalid Retry-After stops that pair. The job has a 15-minute bound.
Standard configured proxies remain supported; proxy settings, raw exception
strings and response bodies never enter reports. No API credential or cookie is
added. The report contains package/version identities, lock owners, advisory IDs,
fixed error codes, aggregate counts and the query start time.
The checker has no file-output argument or report-writing operation. `--json`
emits the report on stdout and safe diagnostics on stderr; the CI shell redirects
stdout to its fixed runner-temporary report path. CLI arguments cannot select
or overwrite a file, traverse parent directories or follow an output symlink.

The isolated job checks the existing Python/pip bootstrap floor and installs
only the existing SHA-256-pinned compiler/parser subset. It does not execute uv
or install either HA fixture. Both HA compatibility jobs retain their
`UV_OFFLINE=true` policy and full regression/coverage checks. Workflows keep
`contents: read`, pinned actions and checkout credential persistence disabled.

## Reproduce and handle a failure

Use the patched maintenance environment with the hash-pinned parser described
in [DEVELOPMENT.md](../DEVELOPMENT.md#test-dependency-lockfiles).

```sh
python -m scripts.check_dependency_advisories --json > dependency-advisories.json
```

The command returns nonzero for an active advisory, unknown result, invalid lock,
outdated bootstrap or audit error. Shell redirection owns the chosen output
file; use a path intended for this report. Inspect its safe package/version/ID
diagnostic and the JSON report. For a service outage, confirm recovery and rerun;
do not change failure into success. For a vulnerability in an HA fixture, coordinate the matching HA and test-package
inputs. For a checker dependency, review its typing input and resolution.
Regenerate affected locks with their platform markers and hashes, then run
the full compatibility suites and strict typing check. Do not
override HA's dependency pins, lower a security floor, suppress an advisory or
dismiss an alert to make CI pass. [Dependency maintenance](../DEVELOPMENT.md#test-dependency-lockfiles)
and [confidential reporting](../SECURITY.md) retain their existing procedures.

## Inspecting a failed pull request audit

The advisory job logs the normalized report for a failed pull request scan.
Use the job for the exact tested revision and attempt. Read the `PR-AUDIT header`
JSON object, then append the `PR-AUDIT package` records in order as its
`packages` array. Check the count and compare every entry with the locks.
The SHA-256 at `PR-AUDIT sha256` covers the exact scanner output, including
the timestamp, two-space JSON indentation and final newline. It serves only
to check the reconstruction. The classifier compares the complete report with
the current locks. Missing or incomplete evidence blocks classification.

Both HA roles must reject the original orjson files, missing metadata, a
startup hook, a staging mount and a copied native binary. They must also
reject separate copies of Pillow's ImageMath wrapper and native extension.
Verify that basic Pillow operations work and ImageMath remains unavailable
before and after each suite. The audit still counts every advisory ID.

## Temporary review of the isolated HA fixture

The full scanner still reports nine active identifiers and exits with status 1.
For a regular PR targeting `development` or its verified squash, the
advisory job can issue **ci_warning** for the following five findings.
The [reference report from #196](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/52111158615/job/161136884142)
covered 150 distinct pairs and 287 lock selections. A report from an
earlier commit cannot replace the current scan.

- For orjson 3.13.0 the four PYSEC identifiers and their GitHub aliases
  describe four findings. Check [4403](https://osv.dev/vulnerability/PYSEC-2026-4403)
  (`GHSA-8w9h-qcf8-jg86`), [4404](https://osv.dev/vulnerability/PYSEC-2026-4404)
  (`GHSA-gxwc-9pfr-x84p`), [4405](https://osv.dev/vulnerability/PYSEC-2026-4405)
  (`GHSA-xx49-6mph-j9xm`) and [4406](https://osv.dev/vulnerability/PYSEC-2026-4406)
  (`GHSA-x24x-6cph-g679`).
- For Pillow 13.0.0 also assess
  [GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9).
  The isolated fixtures exclude ImageMath. The dependency remains in the locks.
  A mistake in isolation could expose a test runner. This assessment covers
  neither installed Home Assistant systems nor other consumers of these wheels.

### Conditions for a warning

1. The repository owner or Dependabot opened the PR inside this repository.
   Both HA roles passed the full isolated suite, including seven negative
   controls per role. The role receipts must match this run, attempt, tested
   revision and tree. They must precede the scan and remain under 24 hours old.
   For a push, the checker verifies the associated merged PR, matching trees,
   previous base, single parent and GitHub signature using public metadata.
2. The full report agrees with every current lock selection. Only the two
   reviewed versions in the HA locks have findings. Additional, unknown,
   withdrawn or changed results require a new assessment. Build and typing
   dependencies receive no exemption. Ordinary unrelated upgrades can pass
   with fresh evidence without replacing the historical report.
3. The CI workflow, scanners, HA inputs, isolation scripts and key lock
   sections must match the reviewed SHA-256 in `scripts/check_isolation_review.py`.
   The sections include hashes and generated dependency paths linking Pillow
   to Core and orjson to Core and webrtc-models. Check any change to these
   inputs independently before updating the fingerprint. Review
   [CVE-2026-120505](https://www.kb.cert.org/vuls/id/691395) as well as PyPI data.
4. The integration must retain its reviewed manifest dependency declarations
   and import roots. The checker inspects Python syntax without running the
   component. Direct imports, common dynamic access patterns and additional
   external libraries block the warning. Static checks cannot prove that a
   Home Assistant helper never reaches a library. Review changes to indirect
   calls and CI code separately. A PR can change its own checks.

The warning appears in the job log and the aggregate checks the same
attempt and expiry. A failed role, changed evidence, fork, ambiguous merge
or unavailable merge metadata blocks the warning. A fresh clean scan needs
no warning. The earlier comment procedure for #194 belongs to that revision.
Comments cannot authorize a different result here.

### Release boundary

The daily and manual `Dependency audit` workflow stays strict. Run it on the
exact candidate before publishing and verify its recorded SHA. Investigate
all failures separately. A warning in PR or push CI gives no authority to
publish, tag, or change a running installation. Never infer release approval
from a green aggregate. Dispatch, schedule, tags and release workflows cannot
use this classification. If an HA update removes the exposure, verify the
minimum and current fixtures and retire obsolete conditions together.

## Evidence and limits

Regression tests cover all-platform inventory, deduplication, unsafe inputs, exact
release identity, active/withdrawn/invalid advisories, malformed/ambiguous JSON,
TLS/redirect/body limits, bounded retries, unknown-result failure, redacted CLI
errors and the aggregate gate for failed/skipped/cancelled advisory jobs.
In-memory TLS handshakes using ephemeral local certificates accept a trusted,
valid matching identity and reject an untrusted issuer, wrong hostname or
expired certificate. CLI regressions reject file-output arguments and retain
existing files and symlink targets without starting a query.
The initial live check found 140/140 known results and no active advisories;
its timestamped report is a point-in-time observation. A separate request of a
known vulnerable old release checks the positive path without installing it.
The initial PR #107 head passed its isolated advisory job and both HA jobs, but
failed SonarCloud's security gate. Explicit TLS verification and removal of
arbitrary report paths corrected those findings. All ten checks passed on head
`c18c96ca693d0282c008ccaad9f377810d17230c`; all nine actual merge checks passed
on `b144a0b73d81358f27fd6ecd89a47120c8a0a1b9`, including SonarCloud. No issues
were accepted to pass the gate.
Corrective local validation passes all 72 checker cases and, on each HA
2026.11.0/2026.11.1 fixture, 2,660 tests plus 83 subtests with five existing
upstream warnings and all strict integration coverage gates. The corrected
isolated job returns 140 known results, no active advisories and no unknowns;
this remains a dated observation, not permanent security clearance.

The separate manual `Dependency audit` workflow
[run 43389137603](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43389137603)
completed successfully on that exact merge on 13 November 2026. All steps
passed; the job checked 140 package/version pairs with zero active advisories
and zero unknown results. This accepts the hosted manual workflow, including
its isolated bootstrap/parser installation. The default branch is development;
the workflow declares a daily 05:17 UTC schedule. Actual scheduling was later
confirmed by [run 43593878148](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/43593878148),
created **14 November 2026 at 12:15:09 UTC**, event `schedule`, successful at
b2 source `f8ea38babdfd44354059927888fb54fd662e5696`. Failure-notification
delivery remains unobserved. A successful run does not refresh owner-only
alert/settings evidence.

PyPI coverage and publication delay limit what this feed can establish. A clean
result does not prove absence of unknown vulnerabilities, malicious packages,
OS/container/action issues or exposure in an installed HA environment. The
dated owner-authenticated GitHub inventory is separate. This CI change alone
does not establish a Gold assessment, independent security review or installed
operator acceptance; [current project evidence](RELEASE_EVIDENCE_8.3.5.md) records
those later source/package milestones within their own scopes.
