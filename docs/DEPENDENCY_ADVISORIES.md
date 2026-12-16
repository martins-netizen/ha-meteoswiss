# Complete test-lock vulnerability checks

**Status:** implemented CI/security control introduced after PR #106 and
verified on the actual #107 merge. The dated evidence below retains that scope.
CI checks both HA/pytest-homeassistant fixtures (minimum and current at
**2026.12.2**) and the mypy toolchain. Re-run the complete audit for each
candidate. [Fixture and integrity contract](../DEVELOPMENT.md#current-fixture-update).

The `Test dependency advisories` CI job checks all three universal lockfiles
and the five pinned wheels in `requirements_ci_build.txt`.
The existing required `tests` aggregate also requires this job to succeed.
A separate `Dependency audit` workflow schedules the same read-only steps daily
at 05:17 UTC and supports manual dispatch. GitHub controls actual scheduling and
workflow notifications; this does not create an automatic update or merge.

## Inventory and result

The checker reuses the strict hash-lock parser. It includes every selection,
including Windows/macOS markers, and deduplicates only identical package/version
pairs. Each HA lock contains 139 selections. The typing lock adds five distinct
pairs across its six selections. The isolated builder adds five more, for
**149 distinct package/version pairs** overall. Inputs are bounded and symlink locks are rejected.

[Core 2026.12.2](https://github.com/home-assistant/core/pull/197772) redirects
`orjson` imports to `meteorjson`. Both locks retain `orjson==3.13.0` as required
by Core and `webrtc-models`. Its advisories still count in the full audit.

For each pair, it requests PyPI's [release-specific JSON metadata](https://docs.pypi.org/api/json/#get-a-release)
and verifies the returned package and version. PyPI supplies known advisories in
`vulnerabilities`; a valid upstream `withdrawn` timestamp records a retraction.
The checker blocks on every active advisory, regardless of severity or whether
a patched version is available. A missing/invalid inventory, identity mismatch,
invalid withdrawal, future withdrawal or failed request is an unknown result
and also fails the job. Only valid, already effective withdrawals are excluded.
There are no package exclusions, ignore lists or alternate-index switches.

## Transport and supply-chain boundaries

Requests use only `https://pypi.org/pypi/<project>/<version>/json`, with verified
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

Use the patched, hash-installed maintenance environment from
[DEVELOPMENT.md](../DEVELOPMENT.md#local-compatibility-checks):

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
