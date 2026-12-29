"""Exercise the CI path without starting a nested Docker daemon or using the network."""

import hashlib
import io
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from scripts.check_test_lockfiles import HA_LOCKS, parse_lock

ROOT = Path(__file__).resolve().parents[1]
ISOLATION = ROOT / ".github/ha-isolation"


def test_both_matrix_roles_require_the_complete_isolated_suite():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    job = workflow["jobs"]["compatibility"]
    assert job["env"]["UV_OFFLINE"] == "true"
    assert {
        case["role"]: (case["ha"], case["requirements"])
        for case in job["strategy"]["matrix"]["include"]
    } == {
        "minimum": ("2026.12.2", "requirements_test_min.txt"),
        "current": ("2026.12.4", "requirements_test.txt"),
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


@pytest.mark.parametrize(
    ("role", "version", "lock"),
    [
        ("minimum", "2026.12.4", "requirements_test_min.txt"),
        ("current", "2026.12.2", "requirements_test.txt"),
        ("minimum", "2026.12.2", "requirements_test.txt"),
        ("current", "2026.12.4", "requirements_test_min.txt"),
    ],
)
def test_runner_rejects_crossed_fixtures_before_staging(role, version, lock):
    result = subprocess.run(
        ["bash", str(ISOLATION / "run.sh"), role],
        env={"UV_OFFLINE": "true", "HA_VERSION": version, "LOCKFILE": lock},
        check=False,
    )
    assert result.returncode == 2


@pytest.mark.parametrize(
    ("expected", "other"), [("2026.12.2", "2026.12.4"), ("2026.12.4", "2026.12.2")]
)
def test_runtime_requires_the_matching_test_package(monkeypatch, expected, other):
    check = runpy.run_path(str(ISOLATION / "check.py"))
    monkeypatch.setenv("HA_VERSION", expected)
    with patch.object(check["metadata"], "version", side_effect=[expected, other]):
        with pytest.raises(SystemExit, match="BLOCK: pytest-homeassistant"):
            check["runtime"]()


def test_fetch_separates_original_and_does_not_send_sources_to_pip():
    """Use the real lock entries and substitute only the three network responses."""
    fixture = (ROOT / "requirements_test.txt").read_text()
    data = (b"original", b"pillow", b"pyric")
    for name, content in zip(("orjson", "pillow", "pyric"), data, strict=True):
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
            patch("urllib.request.urlopen", side_effect=map(io.BytesIO, data)) as urls,
            patch("subprocess.run") as run,
        ):
            runpy.run_path(str(script))
        # Check the real pins separately from the simulated response bodies.
        files = [Path(call.args[0]).name for call in urls.call_args_list]
        assert files == [
            "orjson-3.13.0-cp314-cp314-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
            "pillow-13.0.0-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
            "PyRIC-0.1.6.3.tar.gz",
        ]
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
        assert {file.read_bytes() for file in original.iterdir()} == {b"original", b"pillow"}
        assert not list(wheels.glob("orjson-*"))
        assert not list(wheels.glob("pillow-*"))
        build_lock = (wheels / "fixture.txt").read_text()
        binary_lock = (wheels / "binary.txt").read_text()
        assert "\norjson==" not in build_lock and "\norjson==" not in binary_lock
        assert "\npillow==" not in build_lock and "\npillow==" not in binary_lock
        assert "\npyric==" in build_lock and "\npyric==" not in binary_lock
        for name in ("habluetooth", "meteorjson", "meteorjson-orjson", "homeassistant"):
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


def test_reviewed_files_match_both_unmodified_locks():
    """Catch stale explicit downloads even when the network is mocked."""
    files = {
        "orjson==3.13.0":
            "58a9619d88f8818d9ab6b39d70d203789457ba13c1ed5d274f33ce9ae7e81a36",
        "pillow==13.0.0":
            "e91c2b1cbeae768c98752e67e717e283d68dae45717b41f2d91eaee648e37b7d",
        "pyric==0.1.6.3":
            "b539b01cafebd2406c00097f94525ea0f8ecd1dd92f7731f43eac0ef16c2ccc9",
    }
    # CPython 3.14, Linux x86-64. Each role needs its own compatible wheel.
    bluetooth = {
        "requirements_test.txt": {
            "habluetooth==7.2.1":
                "0af7342056ae951fb67df185eca721ddef50d7487eb7de162637192924c9b0ff",
        },
        "requirements_test_min.txt": {
            "habluetooth==9.0.0":
                "5b0704712faa9bc062d0f2ed426cd6c01db9b80d87971ebf4c4a40f1c0533214",
        },
    }
    for filename in HA_LOCKS:
        lock = parse_lock((ROOT / filename).read_text())
        for pin, digest in (files | bluetooth[filename]).items():
            entry = lock[pin.split("==")[0]]
            assert entry.requirement == pin
            assert digest in entry.hashes
