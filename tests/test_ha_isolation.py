"""Exercise the CI path without starting a nested Docker daemon or using the network."""

import hashlib
import io
import runpy
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
ISOLATION = ROOT / ".github/ha-isolation"


def test_both_matrix_roles_require_the_complete_isolated_suite():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    job = workflow["jobs"]["compatibility"]
    assert job["env"]["UV_OFFLINE"] == "true"
    assert {
        case["role"]: case["requirements"]
        for case in job["strategy"]["matrix"]["include"]
    } == {
        "minimum": "requirements_test_min.txt",
        "current": "requirements_test.txt",
    }
    checkout, setup, bootstrap, run = job["steps"]
    assert checkout["with"] == {"persist-credentials": False}
    assert not setup["with"].get("cache")
    assert bootstrap["run"] == "python scripts/check_ci_security.py bootstrap"
    assert run["env"] == {
        "ROLE": "${{ matrix.role }}",
        "HA_VERSION": "${{ matrix.ha }}",
        "LOCKFILE": "${{ matrix.requirements }}",
    }
    assert run["run"] == 'bash .github/ha-isolation/run.sh "$ROLE"'
    assert "if" not in run and "continue-on-error" not in run
    runner = (ISOLATION / "run.sh").read_text()
    assert 'cp "$root/source/requirements_ci_build.txt" "$root/inputs/build.txt"' in runner
    assert "--network=none -e PIP_NO_INDEX=1" in runner
    assert '"$root/fixture:/fixture:ro"' in runner
    assert '"$root/empty:$site/orjson:ro"' in runner
    assert '"${testbox[@]}" "${mask[@]}" -v "$root/source:/source:ro"' in runner
    assert 'bash /probe/suite.sh "$1"' in runner
    suite = (ISOLATION / "suite.sh").read_text()
    assert suite.count("python -I -S /probe/check.py preflight") == 2
    assert suite.count("python -I /probe/check.py runtime") == 2
    assert (
        suite.index("check.py preflight")
        < suite.index("check.py runtime")
        < suite.index("python -m pytest")
    )
    assert suite.index("check_quality_rules.py verify") < suite.index(
        "python -m mypy --strict"
    )
    assert suite.index("python -m mypy --strict") < suite.rindex("check.py preflight")


def test_fetch_separates_original_and_does_not_send_sources_to_pip():
    """Use the real lock entries and substitute only the three network responses."""
    fixture = (ROOT / "requirements_test.txt").read_text()
    data = (b"original", b"pyric", b"habluetooth")
    for name, content in zip(("orjson", "pyric", "habluetooth"), data, strict=True):
        start = fixture.index("\n" + name + "==")
        offset = fixture.index("--hash=sha256:", start) + len("--hash=sha256:")
        fixture = (
            fixture[:offset]
            + hashlib.sha256(content).hexdigest()
            + fixture[offset + 64 :]
        )
    with tempfile.TemporaryDirectory() as directory:
        wheels, original, inputs = [
            Path(directory) / name for name in ("wheels", "origin", "inputs")
        ]
        for folder in wheels, original, inputs:
            folder.mkdir()
        (inputs / "fixture.txt").write_text(fixture)
        (inputs / "typing.txt").touch()
        script = ISOLATION / "fetch.py"
        with (
            patch.object(
                sys, "argv", list(map(str, (script, wheels, original, inputs)))
            ),
            patch("urllib.request.urlopen", side_effect=map(io.BytesIO, data)),
            patch("subprocess.run") as run,
        ):
            runpy.run_path(str(script))
        bootstrap, download = run.call_args_list
        assert bootstrap.args[0][-1] == "bootstrap" and bootstrap.kwargs["check"]
        command = download.args[0]
        assert {
            "download",
            "--no-deps",
            "--require-hashes",
            "--only-binary=:all:",
            "--no-cache-dir",
        } <= set(command)
        assert str(inputs / "typing.txt") in command and download.kwargs["check"]
        assert [file.read_bytes() for file in original.iterdir()] == [b"original"]
        assert not list(wheels.glob("orjson-*"))
        build_lock = (wheels / "fixture.txt").read_text()
        binary_lock = (wheels / "binary.txt").read_text()
        assert "\norjson==" not in build_lock and "\norjson==" not in binary_lock
        for name in ("pyric", "habluetooth"):
            assert f"\n{name}==" in build_lock and f"\n{name}==" not in binary_lock
        for name in ("meteorjson", "meteorjson-orjson", "homeassistant"):
            assert f"\n{name}==" in build_lock and f"\n{name}==" in binary_lock


def test_fetch_blocks_hash_mismatch_before_staging_original():
    with tempfile.TemporaryDirectory() as directory:
        inputs = Path(directory)
        (inputs / "fixture.txt").write_bytes(
            (ROOT / "requirements_test_min.txt").read_bytes()
        )
        script = ISOLATION / "fetch.py"
        with (
            patch.object(sys, "argv", [str(script), directory, directory, directory]),
            patch(
                "urllib.request.urlopen", return_value=io.BytesIO(b"unexpected bytes")
            ),
            patch("subprocess.run") as run,
        ):
            try:
                runpy.run_path(str(script))
            except SystemExit as error:
                assert str(error) == "File does not match the lock"
            else:
                raise AssertionError("A mismatched wheel must be rejected")
        run.assert_called_once()
        assert not list(inputs.glob("*.whl"))
