# Complete test-lock vulnerability checks

**Status:** implemented CI/security control introduced after PR #106 and
verified on the actual #107 merge. The dated evidence below retains that scope.
CI checks both HA/pytest-homeassistant fixtures (minimum **2026.12.2**,
current **2026.12.3**) and the mypy toolchain. Re-run the complete audit for each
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
pairs. Each HA lock contains 138 selections. Only the Core and test-package
versions differ, giving 140 distinct pairs across the two locks. The typing
lock adds five distinct pairs across its six selections. The isolated builder
adds five more, for **150 distinct package/version pairs** overall. Inputs are bounded and symlink locks are rejected.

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
to check the reconstruction. The owner review still uses its separate,
timestamp-independent digest. Missing, incomplete or
oversized evidence cannot support a review.

Both HA roles must reject the original orjson files, missing metadata, a
startup hook, a staging mount and a copied native binary. They must also
reject separate copies of Pillow's ImageMath wrapper and native extension.
Verify that basic Pillow operations work and ImageMath remains unavailable
before and after each suite. The audit still counts every advisory ID.

## Temporary review of the isolated HA fixture

For [PR #194](https://github.com/martins-netizen/ha-meteoswiss/pull/194)
and its signed squash into `development`, review v2 replaces the earlier
four-ID scope. It requires the complete 150-pair inventory reconstructed
from [the failed report](https://github.com/martins-netizen/ha-meteoswiss/actions/runs/52103736459/job/161112692901).
The canonical SHA-256, excluding only the check time, is
`44f3e0cecc06bf9f33a6bdb6c88e1fa972e258eed948d58db9105fae39e82112`.
The scanner still reports all nine active identifiers and exits with status 1.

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

Only the owner-authored branch `fix/station-window-polling` in this repository
against `4e76ca3985fa29575b9baac6670cf9d763957eed` can qualify. For the
separate push review, the checker uses three read-only, unauthenticated
GitHub API requests to confirm the merge of #194, the exact PR and merge
trees, a single parent matching the reviewed base and a verified signature.
Missing evidence or an API error blocks review. The push log includes the
matched inventory. Review it again and compare the tree with the approved PR.
A prior decision cannot authorize the push or a different revision.

The first attempt remains blocked. Changed findings, unknowns, failed tests
or missing evidence block the exception. A clean audit needs no decision.
The job waits for both test roles and still scans the locks if a role fails.

1. Independently inspect the exact PR head and base, tested commit and tree,
   workflow and scripts. A PR can change its own checks. Compare the full
   inventory with the locks. Verify that both `minimum` and `current` passed
   all seven negative controls and both sets of runtime checks. Include
   [CVE-2026-120505](https://www.kb.cert.org/vuls/id/691395) in the assessment
   even though it is absent from the four PyPI records.
2. Only if the repository owner accepts that residual test risk, use the
   exact decision text shown under **Review candidate**. The owner must post
   it as a new top-level [commit comment](https://docs.github.com/en/rest/commits/comments#list-commit-comments)
   on the PR head commit, or on the actual pushed commit for a push.
   Issue comments, PR reviews, inline comments and edited decisions do not
   qualify. The job reads GitHub metadata before checkout with its existing
   read-only token. If the lookup fails, only a clean audit can pass.
3. As the owner, select [Re-run all jobs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs)
   on the same run. The decision covers only the second attempt for that
   repository, event, ref and exact source. Retrying failed jobs alone
   cannot supply fresh evidence for both roles. The full audit runs again.

The aggregate verifies the run, attempt, commit and expiration again.
If Docker Hub is unavailable the runner can pull the identical Python
image digest via Google's public Docker Hub cache at `mirror.gcr.io`.
Review v2 starts on **2026-12-27 UTC**. The decision and test evidence
must be less than 24 hours old. The exception
ends at **2026-12-29 23:00 UTC**. Missing or ambiguous approval blocks it.
To withdraw a decision, remove the comment. Completed GitHub checks retain
their historical status. Recheck the evidence, comment and deadline before
merging or publishing. The actual merge commit needs a fresh assessment.
This decision gives no permission to merge, tag, publish or change a running HA
installation.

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
