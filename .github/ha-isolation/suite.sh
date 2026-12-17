#!/bin/bash
set -euo pipefail
cd /work
cp -R /source/. .
export PATH="/fixture/bin:$PATH"
python -I -S /probe/check.py preflight
python -I /probe/check.py runtime
# Resolve the complete unmodified lock again without network or staging mounts.
python -m pip install --no-index --only-binary :all: --dry-run --require-hashes \
    --constraint requirements_ci_security.txt -r "$LOCKFILE"
python -m pip check
uv pip check --python /fixture/bin/python
python scripts/check_ci_security.py installed --ha-version "$HA_VERSION"
python -m compileall -q custom_components/meteoswiss tests
python scripts/check_translations.py
quality_prefix="$(python scripts/check_quality_rules.py prepare)"
python -m pytest -q --cov=custom_components.meteoswiss --cov-branch \
    --cov-report=term-missing --cov-report=json:coverage.json \
    --junitxml="$(python scripts/check_quality_rules.py junit-path)" --junit-prefix="$quality_prefix"
python scripts/check_quality_coverage.py
python scripts/check_quality_rules.py verify
if [[ $1 == current ]]; then
    python -m pip install --no-index --only-binary :all: --dry-run --require-hashes \
        --constraint requirements_ci_security.txt -r "$LOCKFILE" -r requirements_typing.txt
    python -m pip check
    python -m mypy --strict --explicit-package-bases --follow-imports=silent \
        custom_components/meteoswiss tests/typing/retry_contract.py
fi
# Require the same isolation and intact distribution records after the suite.
python -I -S /probe/check.py preflight
python -I /probe/check.py runtime
