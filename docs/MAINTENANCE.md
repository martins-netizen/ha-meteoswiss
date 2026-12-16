# Maintenance and release procedure

## Stable 8.3.5 on approved corrective source

The pre-stable correction is complete in signed approved #131,
`115ddad474dcae15aa49fb5f368cbed600adf80d`. All ten exact-head and nine actual-
merge checks passed. The [completion record](COORDINATOR_CANONICAL_COMPLETION.md)
retains the canonical ninth coordinator and calculated-HGT midnight fixes and
their concrete native/structural regressions. B7 publication and bounded sight
acceptance remain complete; earlier b3/b5/b6/b7 operator scopes stay closed.

Prepare stable 8.3.5 with only the two component version fields changed relative
to that source, preserving its other 50 component files and protected policies.
Fixed publisher **V1.9** is bound to the actual corrective source; unpublished
V1.8 preparation with the old pin is parked. Review the final package, trusted
exact-head checks, normal approved signed package merge and actual-merge checks
before authorized publication. Preserve all 23 prior release records/tags and
31 historical publication-profile paths. Never rewrite an old tag or body.
Use [cumulative notes](RELEASE_8.3.5.md), [dated evidence](RELEASE_EVIDENCE_8.3.5.md),
[publication guidance](PUBLISHING.md) and [ordinary update guidance](ACCEPTANCE_8.3.5.md).
The [catalogue](https://github.com/martins-netizen/ha-meteoswiss/releases)
establishes availability. No extra migration or operator observation window
follows solely from this promotion; documentation changes no HA installation.

## Working procedure

1. Keep `main` aligned with `LNKtwo/main`; review upstream changes before
   integrating them into `development`. Keep individual upstream PR branches
   focused. If an upstream fix is accepted, rebuild/rebase the integration
   branch without duplicate patches, preserving the known deployed baseline.
2. Changes go through a branch and PR to protected `development`. Keep required
   checks `tests`, CodeQL's `Analyze Python` and `HACS validation`; do not bypass
   protection. External PRs follow the [unprivileged CodeQL review procedure](CODEQL_FORK_REVIEW.md);
   a skipped analysis is not a successful security scan.
3. Follow the [local compatibility checks](../DEVELOPMENT.md#local-compatibility-checks)
   in separate environments for `requirements_test_min.txt` and
   `requirements_test.txt`. Both currently use HA and the official test package
   at 2026.12.2. Verify both `HA 2026.12.2 (minimum)` and `HA 2026.12.2`.
   Apply the Python/pip bootstrap,
   hash-checked generated lockfiles, `pip check`, certifi constraint,
   installed-version check and offline uv policy before
   running the complete translations/tests/coverage sequence. Add regression
   tests for real failures. Retain `scripts/check_quality_coverage.py` and review
   the per-module report and
   `docs/QUALITY_SCALE.md` before making any quality-level claim. Review Hassfest and
   CodeQL results; do not suppress a failed check to obtain a release.
   For dependency maintenance, update the `.in` inputs and regenerate their
   universal SHA-256 lockfiles together using the
   [documented maintenance environment](../DEVELOPMENT.md#test-dependency-lockfiles).
   Keep the tested minimum aligned with `hacs.json` and review transitive
   dependency updates explicitly.
   The required `tests` gate also requires the complete
   [test-lock advisory check](DEPENDENCY_ADVISORIES.md). The daily/manual audit
   always fails on active advisories or unknown results. Regular CI can consider
   only the [documented owner decision](DEPENDENCY_ADVISORIES.md#temporary-review-of-the-isolated-ha-fixture)
   for the exact isolated fixture. Recheck the source, both roles, the audit
   and the decision deadline immediately before merging or releasing.
   Resolve service outages or coordinate a compatible input/lock update without
   ignoring advisories, overriding HA pins or dropping platform selections.
4. Before release, verify the installed source/commit and create a restorable
   backup including the integration and affected dashboard configuration.
   Run a live read-only check of observations, forecasts, active/upcoming alerts,
   pollen and precipitation statistics. Test an unavailable warning feed with
   mocks; do not simulate danger by actuating devices. Verify that existing IDs
   and history persist and that active/upcoming warning consumers use the
   verified catalogue and preserve the provider's concrete event text.
5. Update manifest.json, version.py and CHANGELOG.md together when preparing a
   release. Align the minimum HA requirement, installation guidance and
   release notes. Use the [release status](../README.md#release-status) and
   [release evidence](RELEASE_READINESS.md) to distinguish published and
   planned changes. Tag the approved tested commit on `development` and
   preserve existing immutable stable/beta tags. Marketplace (HACS for 8.3.4
   on older HA) must point at
   `martins-netizen/ha-meteoswiss` and the selected tested release; never infer
   the installation's source or change it without checking the live state.
6. Review HA breaking changes before upgrades. Review dependencies, GitHub
   Actions and security alerts regularly. Existing GitHub monitoring continues;
   an unanswered upstream PR does not prevent maintenance of the fork. No
   automatic merging or device deployment is introduced.
7. If a deployment fails, restore the previous integration backup and restart
   HA. Do not delete/recreate config entries, entity registries or statistics.

CI and release records are the reproducible evidence for a version. Record
manual acceptance with the actual installed commit/version and HA version.
Do not record tokens, account data or full private diagnostic payloads.

Follow [the publication checklist](PUBLISHING.md) for repository metadata,
the official HACS validation, local brand assets and explicit release selection.
[HACS catalogue admission](HACS_ACCEPTANCE.md#hacs-catalogue-admission) is complete.
Keep **Settings → Marketplace** first in user guides for HA 2026.11+, with
HACS guidance for 8.3.4 on older HA and custom registration as a fallback. Preserve
historical HACS evidence and technical `hacs.json`/validation names; UI wording
does not establish a new live acceptance result. HACS checks and admission remain separate
from live acceptance and the [Quality Scale engineering checklist](QUALITY_SCALE.md).

## Local tool input boundaries

`python scripts/check_quality_coverage.py` takes no arguments. It reads only
`coverage.json` beside this repository's root README, independently of the
current working directory, and rejects a symbolic-link report. Generate that
file with the documented pytest coverage command before each gate run; a
different report pathname is no longer a supported argument. The per-module,
strict source/flow, branch-coverage and aggregate requirements are unchanged.

The historical [8.3 publishers](PUBLISHING.md#stable-830) retain version-specific
preflight and publication paths. Their tests exercise source equality, check
provenance, old tags, stable selection/preservation and uncertain writes. They
perform no HA deployment. Keep these fixed-version tools as historical recipes;
do not reuse them for a future release. Regression profiles run independently
of the current root version.

All three historical versioned release helpers use Bash `[[ ... ]]` conditions, including
their help and argument guards. Their embedded Python publication code, fixed
release targets, commit/check validation and immutable-tag protections remain
unchanged. These are historical package-specific recipes, not publishers for
the next development release. This maintenance correction neither creates a
release nor changes already published scripts/tags or a Home Assistant instance.

The local tool regressions run without HA or GitHub access:

```sh
python -m unittest discover -s tests -p test_development_tools.py -v
```

They cover fixed-root report selection, rejected path arguments/symlinks,
retained coverage failures and all three shell entry points. Existing mocked
publisher tests continue to verify publication/refusal/retry behaviour.
Removing source patterns is not a claim that SonarQube Cloud has reanalysed
the commit or computed a quality gate; verify its actual result separately.

See [SonarQube Cloud source/test classification](SONAR_ANALYSIS.md) for the
automatic-analysis configuration, Python version and coverage evidence limits.
