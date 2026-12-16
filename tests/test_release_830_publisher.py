"""Verify the candidate-only publication boundary without live GitHub writes."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(
    params=[
        ("v1.0", "8.2.0", "8.3.0b1", "4c8169206fdcb8688a438c16a93f867a633a344f"),
        ("v1.1", "8.3.0b1", "8.3.0b2", "781ba3a41fafc2e8dd5bc5f867f55c646c4a2412"),
        ("v1.2", "8.3.0b2", "8.3.0b3", "97338f68038eab80c75c2028c9deb5e24ad552e6"),
        ("v1.3", "8.3.0b3", "8.3.0b4", "95890788c12bfc675d41f81052c2143522434924"),
        ("stable-v1.3", "8.3.0b4", "8.3.0", "a8728e35837cc93ccc0ef0780e8f3dc2c0b65ce5"),
        ("v1.4", "8.3.0", "8.3.1b1", "22004177b96adb4452fdbd116174915de4dc18cf"),
        ("stable-v1.4", "8.3.1b1", "8.3.1", "c7b20c78d4273a33ba8c6f06c1834fc2f22c8665"),
        ("v1.5", "8.3.1", "8.3.2b1", "d6ae2a0b1ae9c195c9647f6b416d347891f91a74"),
        ("stable-v1.5", "8.3.2b1", "8.3.2", "5a39c3cdbf31f0807f52bcb4acb26190cc1e8423"),
        ("v1.6", "8.3.2", "8.3.3b1", "c7c64d64e0efa582873d2e8e492531deb2aa6112"),
        ("stable-v1.6", "8.3.3b1", "8.3.3", "d9fbc3fd49220b0ecc019d2babe0c173c46986f5"),
        ("v1.7", "8.3.3", "8.3.4b1", "5a7eae00963d47294281da8812cb1ede35713b7f"),
        ("stable-v1.7", "8.3.4b1", "8.3.4", "1e5c5d1a7fc1c18d520e99189ae4dd5894621706"),
        ("v1.8", "8.3.4", "8.3.5b1", "b144a0b73d81358f27fd6ecd89a47120c8a0a1b9"),
        ("v1.9", "8.3.5b1", "8.3.5b2", "71c4c6269ea0c06cc5d2c43db9b0a24d8e6e9c08"),
        ("v1.10", "8.3.5b2", "8.3.5b3", "9d7be4f935e751314bb950c70869bf09b143a6b1"),
        ("v1.11", "8.3.5b3", "8.3.5b4", "29d9bc73b2ad0dedc91c73cf167f46223330d22a"),
        ("v1.12", "8.3.5b4", "8.3.5b5", "6873c0390cb276dc6afa2c347d055e995d7bf956"),
    ],
    ids=["beta1", "beta2", "beta3", "beta4", "stable", "beta831", "stable831", "beta832", "stable832", "beta833", "stable833", "beta834", "stable834", "beta835", "beta835b2", "beta835b3", "beta835b4", "beta835b5"],
)
def publisher(request):
    """Exercise each historical/follow-up boundary independently."""
    revision, source_version, tag, reviewed = request.param
    if tag == "8.3.0":
        script = ROOT / "scripts/veroeffentliche_meteoswiss_stable_v1.3.sh"
    elif tag == "8.3.1b1":
        script = ROOT / "scripts/publish_meteoswiss_831_beta_v1.4.sh"
    elif tag == "8.3.1":
        script = ROOT / "scripts/veroeffentliche_meteoswiss_stable_v1.4.sh"
    elif tag == "8.3.2b1":
        script = ROOT / "scripts/publish_meteoswiss_832_beta_v1.5.sh"
    elif tag == "8.3.2":
        script = ROOT / "scripts/veroeffentliche_meteoswiss_stable_v1.5.sh"
    elif tag == "8.3.3b1":
        script = ROOT / "scripts/publish_meteoswiss_833_beta_v1.6.sh"
    elif tag == "8.3.3":
        script = ROOT / "scripts/publish_meteoswiss_833_stable_v1.6.sh"
    elif tag == "8.3.4b1":
        script = ROOT / "scripts/publish_meteoswiss_834_beta_v1.7.sh"
    elif tag == "8.3.5b5":
        script = ROOT / "scripts/publish_meteoswiss_835_beta_v1.12.sh"
    elif tag == "8.3.5b4":
        script = ROOT / "scripts/publish_meteoswiss_835_beta_v1.11.sh"
    elif tag == "8.3.5b3":
        script = ROOT / "scripts/publish_meteoswiss_835_beta_v1.10.sh"
    elif tag == "8.3.5b2":
        script = ROOT / "scripts/publish_meteoswiss_835_beta_v1.9.sh"
    elif tag == "8.3.5b1":
        script = ROOT / "scripts/publish_meteoswiss_835_beta_v1.8.sh"
    elif tag == "8.3.4":
        script = ROOT / "scripts/publish_meteoswiss_834_stable_v1.7.sh"
    else:
        script = ROOT / f"scripts/publish_meteoswiss_830_beta_{revision}.sh"
    payload = (
        script.read_text().split("<<'PY_PUBLISH'\n", 1)[1].split("\nPY_PUBLISH", 1)[0]
    )
    module = types.ModuleType("release_830_publisher_under_test")
    exec(compile(payload, str(script), "exec"), module.__dict__)
    assert module.TAG == tag and module.REVIEWED_SOURCE == reviewed
    module._script = script
    module._source_version = source_version
    module._is_stable = tag in {"8.3.0", "8.3.1", "8.3.2", "8.3.3", "8.3.4"}
    module._identical_files = {
        "8.3.0b4": 37, "8.3.0": 37, "8.3.1b1": 38, "8.3.1": 38, "8.3.2b1": 38, "8.3.2": 38, "8.3.3b1": 39, "8.3.3": 39, "8.3.4b1": 39, "8.3.4": 39, "8.3.5b1": 42, "8.3.5b2": 44, "8.3.5b3": 46, "8.3.5b4": 50, "8.3.5b5": 50
    }.get(tag, 36)
    return module


STABLE_PROFILE = ("stable-v1.3", "8.3.0b4", "8.3.0", "a8728e35837cc93ccc0ef0780e8f3dc2c0b65ce5")
BETA831_PROFILE = ("v1.4", "8.3.0", "8.3.1b1", "22004177b96adb4452fdbd116174915de4dc18cf")
STABLE831_PROFILE = ("stable-v1.4", "8.3.1b1", "8.3.1", "c7b20c78d4273a33ba8c6f06c1834fc2f22c8665")
BETA832_PROFILE = ("v1.5", "8.3.1", "8.3.2b1", "d6ae2a0b1ae9c195c9647f6b416d347891f91a74")
STABLE832_PROFILE = ("stable-v1.5", "8.3.2b1", "8.3.2", "5a39c3cdbf31f0807f52bcb4acb26190cc1e8423")
BETA833_PROFILE = ("v1.6", "8.3.2", "8.3.3b1", "c7c64d64e0efa582873d2e8e492531deb2aa6112")
STABLE833_PROFILE = ("stable-v1.6", "8.3.3b1", "8.3.3", "d9fbc3fd49220b0ecc019d2babe0c173c46986f5")
STABLE834_PROFILE = ("stable-v1.7", "8.3.4b1", "8.3.4", "1e5c5d1a7fc1c18d520e99189ae4dd5894621706")


COMMIT = "a" * 40
OTHER = "b" * 40
PREFIX = "custom_components/meteoswiss/"


def blob(text):
    content = text.encode() if isinstance(text, str) else text
    return hashlib.sha1(
        b"blob " + str(len(content)).encode() + b"\0" + content
    ).hexdigest()


class GitHub:
    """Public response fixtures; the only simulated write creates this beta."""

    def __init__(self, publisher):
        self.publisher = publisher
        # Keep the historical publisher's 38-file footprint independent of
        # later source additions. The fixture inventory is pinned to b3.
        files = json.loads(
            (ROOT / "tests/fixtures/release_830_component_paths.json").read_text()
        )
        if publisher.TAG in {"8.3.0b4", "8.3.0", "8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2", "8.3.3b1", "8.3.3", "8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.append(PREFIX + "station_condition.py")
        if publisher.TAG in {"8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2", "8.3.3b1", "8.3.3", "8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.append(PREFIX + "repair_issues.py")
        if publisher.TAG in {"8.3.3b1", "8.3.3", "8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.append(PREFIX + "icons.json")
        if publisher.TAG in {"8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.extend(PREFIX + name for name in ("wind_statistics.py", "diagnostic_lifecycle.py", "device_removal.py"))
        if publisher.TAG in {"8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.extend(PREFIX + name for name in ("forecast_statistics.py", "statistics_archive.py"))
        if publisher.TAG in {"8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            files.extend(PREFIX + name for name in ("hgt_cleanup.py", "repairs.py"))
        if publisher.TAG in {"8.3.5b4", "8.3.5b5"}:
            files.extend(PREFIX + name for name in ("hgt_ogd.py", "hgt_ogd_coordinator.py", "hgt_ogd_manager.py", "hgt_ogd_recorder.py"))
        self.candidate = {
            path: ("100644", blob((ROOT / path).read_bytes())) for path in files
        }
        if publisher.TAG in {"8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            policy = [
                *ROOT.glob("requirements*"),
                *(ROOT / name for name in ("pyproject.toml", "pytest.ini", ".coveragerc")
                  if (ROOT / name).is_file()),
                *ROOT.glob("scripts/check_*.py"),
                *(p for p in (ROOT / ".github").rglob("*") if p.is_file()),
            ]
            for path in policy:
                self.candidate[str(path.relative_to(ROOT))] = ("100644", blob(path.read_bytes()))
        self.source = copy.deepcopy(self.candidate)
        self.manifest = {
            **json.loads((ROOT / PREFIX / "manifest.json").read_text()),
            "version": self.publisher.TAG,
        }
        self.source_manifest = {
            **self.manifest,
            "version": self.publisher._source_version,
        }
        root_version = json.loads((ROOT / PREFIX / "manifest.json").read_text())[
            "version"
        ]
        self.version = (
            (ROOT / PREFIX / "version.py")
            .read_text()
            .replace(f'"{root_version}"', f'"{self.publisher.TAG}"')
        )
        self.source_version = self.version.replace(
            f'"{self.publisher.TAG}"', f'"{self.publisher._source_version}"'
        )
        self.hacs = json.loads((ROOT / "hacs.json").read_text())
        # These frozen publishers compare two historical HACS manifests.
        if self.publisher.TAG in {"8.3.5b4", "8.3.5b5"}:
            self.hacs["homeassistant"] = "2026.11.0"
        self.source_hacs = dict(self.hacs)
        self.notes = (ROOT / f"docs/RELEASE_{self.publisher.TAG}.md").read_text()
        self.rows = [
            dict(
                id=i + 1,
                name=name,
                status="completed",
                conclusion="success",
                head_sha=COMMIT,
                app={"id": 12526 if name.startswith("Sonar") else 57789 if name == "CodeQL" else 15368},
            )
            for i, name in enumerate(sorted(self.publisher.REQUIRED_CHECKS))
        ]
        self.calls = []
        self.branch = COMMIT
        self.protected = True
        self.branch_reads = 0
        self.move = False
        self.tag = None
        self.tags = dict(self.publisher.PRESERVED_TAGS)
        self.release = None
        self.stable = dict(
            id=self.publisher.STABLE_RELEASE_ID,
            tag_name={
                "8.3.1b1": "8.3.0",
                "8.3.1": "8.3.0",
                "8.3.2b1": "8.3.1",
                "8.3.2": "8.3.1",
                "8.3.3b1": "8.3.2",
                "8.3.3": "8.3.2",
                "8.3.4b1": "8.3.3",
                "8.3.4": "8.3.3",
                "8.3.5b1": "8.3.4",
                "8.3.5b2": "8.3.4",
                "8.3.5b3": "8.3.4",
                "8.3.5b4": "8.3.4",
                "8.3.5b5": "8.3.4",
            }.get(publisher.TAG, "8.2.0"),
            draft=False,
            prerelease=False,
        )
        self.previous_stable = copy.deepcopy(self.stable)
        accepted_sources = {
            "8.3.1": (423899845, "8.3.1b1"),
            "8.3.2": (425962004, "8.3.2b1"),
            "8.3.3": (429321251, "8.3.3b1"),
            "8.3.4": (437718127, "8.3.4b1"),
        }
        source_id, source_tag = accepted_sources.get(publisher.TAG, (422790421, "8.3.0b4"))
        self.source_release = {
            "id": source_id,
            "tag_name": source_tag,
            "draft": False,
            "prerelease": True,
        }
        if publisher.TAG == "8.3.4":
            self.source_release["body"] = (ROOT / "tests/fixtures/accepted_834b1_release_body.txt").read_text()
        self.fail_after_post = False
        self.change_stable_after_post = False
        self.truncated = False
        self.extra_entry = None
        self.repo = dict(
            full_name=self.publisher.REPOSITORY,
            default_branch="development",
            private=False,
            archived=False,
            permissions={"push": True},
        )
        if publisher.TAG == "8.3.5b5":
            self.account = {"login": "martins-netizen", "id": 299523863}
            self.approved_merge = {
                "sha": COMMIT,
                "parents": [{"sha": publisher.REVIEWED_SOURCE}],
                "verification": {"verified": True, "reason": "valid"},
                "author": {"name": "martins-netizen", "email": "299523863+martins-netizen@users.noreply.github.com"},
                "committer": {"name": "GitHub", "email": "noreply@github.com"},
            }
            self.prior_records = [
                {"tag_name": name, "id": release_id, "name": name,
                 "body": "unchanged historical notes", "assets": []}
                for name, release_id in publisher.PRESERVED_RELEASE_IDS.items()
            ]
            self.change_prior_after_post = False
        self.source[".github/workflows/ci.yml"] = ("100644", "c" * 40)
        self.candidate[".github/workflows/ci.yml"] = ("100644", "c" * 40)

    def __call__(self, path, *, method="GET", body=None, missing_ok=False):
        self.calls.append((method, path, copy.deepcopy(body)))
        if self.publisher.TAG == "8.3.5b5" and method == "GET":
            if path == "user":
                return copy.deepcopy(self.account)
            if path.endswith("/git/commits/" + COMMIT):
                return copy.deepcopy(self.approved_merge)
            if path.endswith("/releases?per_page=100"):
                rows = copy.deepcopy(self.prior_records)
                if self.release is not None:
                    rows.append(copy.deepcopy(self.release))
                    if self.change_prior_after_post:
                        rows[0]["body"] = "changed during publication"
                return rows
        suffix = path.removeprefix(self.publisher.API_PREFIX)
        if method == "POST":
            assert suffix == "/releases"
            assert body["tag_name"] == self.publisher.TAG
            assert body["target_commitish"] == COMMIT
            is_stable = self.publisher._is_stable
            assert body["prerelease"] is (not is_stable) and body["draft"] is False
            assert body["make_latest"] == ("true" if is_stable else "false")
            self.tag = COMMIT
            self.release = dict(
                id=7,
                tag_name=self.publisher.TAG,
                draft=False,
                prerelease=not is_stable,
                html_url=self.publisher.RELEASE_URL,
                body=body["body"],
                published_at="2026-10-24T08:00:00Z",
            )
            if is_stable:
                self.stable = copy.deepcopy(self.release)
            if self.change_stable_after_post:
                self.stable["id"] = 1
            if self.fail_after_post:
                raise subprocess.TimeoutExpired("gh", 90)
            return copy.deepcopy(self.release)
        assert method == "GET"
        if suffix == "":
            return copy.deepcopy(self.repo)
        if suffix == "/branches/development":
            self.branch_reads += 1
            sha = OTHER if self.move and self.branch_reads > 1 else self.branch
            return {"commit": {"sha": sha}, "protected": self.protected}
        if suffix.startswith("/git/trees/"):
            files = (
                self.source
                if suffix.endswith(self.publisher.REVIEWED_SOURCE + "?recursive=1")
                else self.candidate
            )
            rows = [
                dict(path=k, mode=v[0], sha=v[1], type="blob") for k, v in files.items()
            ]
            if self.extra_entry:
                rows.append(self.extra_entry)
            return {"truncated": self.truncated, "tree": rows}
        if "/check-runs?" in suffix:
            return {
                "total_count": len(self.rows),
                "check_runs": copy.deepcopy(self.rows),
            }
        if suffix.endswith("/status?per_page=100"):
            return {"total_count": 0, "statuses": []}
        if suffix.startswith("/git/ref/tags/"):
            tag = suffix.rsplit("/", 1)[1]
            sha = self.tag if tag == self.publisher.TAG else self.tags.get(tag)
            return {"object": {"type": "commit", "sha": sha}} if sha else None
        if suffix == "/releases/latest":
            return copy.deepcopy(self.stable)
        if suffix == "/releases/tags/" + self.publisher.TAG:
            return copy.deepcopy(self.release)
        if suffix == "/releases/tags/" + self.previous_stable["tag_name"]:
            return copy.deepcopy(self.previous_stable)
        if suffix == "/releases/tags/" + self.source_release["tag_name"] and self.publisher._is_stable:
            return copy.deepcopy(self.source_release)
        if suffix.startswith("/contents/"):
            source = suffix.endswith("?ref=" + self.publisher.REVIEWED_SOURCE)
            if "manifest.json?" in suffix:
                text = json.dumps(self.source_manifest if source else self.manifest)
            elif "version.py?" in suffix:
                text = self.source_version if source else self.version
            elif "hacs.json?" in suffix:
                text = json.dumps(self.source_hacs if source else self.hacs)
            else:
                text = self.notes
            return {
                "encoding": "base64",
                "size": len(text),
                "content": base64.b64encode(text.encode()).decode(),
            }
        raise AssertionError(path)

    def writes(self):
        return [call for call in self.calls if call[0] != "GET"]


def run(fake, *, write=False):
    with patch.object(fake.publisher, "api", fake):
        return fake.publisher.publish(
            COMMIT, {"release_write_attempted": False}, allow_write=write
        )


def test_default_preflight_is_read_only_and_preserves_stable(publisher):
    fake = GitHub(publisher)
    result = run(fake)
    assert result["status"] == "ready_to_publish"
    assert result["component_files_identical"] == publisher._identical_files
    assert result["version_files_checked"] == 2
    assert result["country"] == "CH" and result["existing_tags_unchanged"]
    assert result["stable_release_id"] == publisher.STABLE_RELEASE_ID
    assert not fake.writes() and fake.tag is None


def test_publish_creates_exact_beta_once_and_resolves_note_links(publisher):
    fake = GitHub(publisher)
    result = run(fake, write=True)
    assert result["status"] == "published_and_verified"
    assert result["release_id"] == 7
    assert len(fake.writes()) == 1
    body = fake.writes()[0][2]["body"]
    assert "Prepared candidate" not in body
    assert f"/blob/{COMMIT}/docs/ACCEPTANCE_{publisher.TAG}.md" in body
    fake.calls.clear()
    assert run(fake, write=True)["status"] == "already_published_and_verified"
    assert fake.writes() == []


@pytest.mark.parametrize(
    "path,value",
    [
        (PREFIX + "weather.py", ("100644", OTHER)),
        (PREFIX + "repair_issues.py", ("100644", OTHER)),
        (PREFIX + "extra.py", ("100644", OTHER)),
        (PREFIX + "weather.py", None),
        (".github/workflows/ci.yml", ("100644", OTHER)),
        (PREFIX + "version.py", ("120000", OTHER)),
    ],
)
def test_unreviewed_file_changes_stop_before_write(publisher, path, value):
    fake = GitHub(publisher)
    if value is None:
        fake.candidate.pop(path)
    else:
        fake.candidate[path] = value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize(
    "area,key,value",
    [
        ("manifest", "requirements", ["unreviewed"]),
        ("source_manifest", "version", "8.2.0b2"),
        ("hacs", "hide_default_branch", False),
        ("source_hacs", "country", None),
        ("repo", "private", True),
        ("stable", "id", 1),
    ],
)
def test_unreviewed_metadata_stops_before_write(publisher, area, key, value):
    fake = GitHub(publisher)
    getattr(fake, area)[key] = value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize(
    "attribute,value",
    [
        ("truncated", True),
        (
            "extra_entry",
            dict(path=PREFIX + "external", type="commit", mode="160000", sha=OTHER),
        ),
        ("branch", OTHER),
        ("protected", False),
        ("move", True),
        ("tag", OTHER),
    ],
)
def test_invalid_provenance_stops_before_write(publisher, attribute, value):
    fake = GitHub(publisher)
    setattr(fake, attribute, value)
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


def test_added_code_in_version_module_stops_before_write(publisher):
    fake = GitHub(publisher)
    fake.version += "unreviewed = True\n"
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


def test_all_immutable_old_tags_are_checked(publisher):
    for tag in publisher.PRESERVED_TAGS:
        fake = GitHub(publisher)
        fake.tags[tag] = OTHER
        with pytest.raises(publisher.PublicationError):
            run(fake, write=True)
        assert not fake.writes(), tag


@pytest.mark.parametrize(
    "change", ["missing", "pending", "failure", "wrong_app", "wrong_head", "sonar_app"]
)
def test_checks_require_successful_exact_head_and_expected_apps(publisher, change):
    fake = GitHub(publisher)
    if change == "missing":
        fake.rows.pop()
    elif change == "pending":
        fake.rows[0].update(status="in_progress", conclusion=None)
    elif change == "failure":
        fake.rows[0]["conclusion"] = "failure"
    elif change == "wrong_app":
        fake.rows[0]["app"] = {"id": 1}
    elif change == "wrong_head":
        fake.rows[0]["head_sha"] = OTHER
    elif change == "sonar_app":
        next(row for row in fake.rows if row["name"].startswith("Sonar"))["app"] = {
            "id": 15368
        }
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize(
    "field,value",
    [("draft", True), ("prerelease", "toggle"), ("body", "different"), ("id", None)],
)
def test_conflicting_existing_release_is_never_rewritten(publisher, field, value):
    fake = GitHub(publisher)
    run(fake, write=True)
    fake.calls.clear()
    fake.release[field] = not fake.release[field] if value == "toggle" else value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


def test_uncertain_write_records_receipt_and_retry_does_not_post_again(
    publisher, tmp_path
):
    fake = GitHub(publisher)
    fake.fail_after_post = True
    path = tmp_path / "receipt.json"
    with patch.object(publisher, "api", fake):
        assert publisher.main(COMMIT, path, "--publish") == 1
    receipt = json.loads(path.read_text())
    assert receipt["status"] == "publication_result_unconfirmed"
    assert receipt["release_write_attempted"] is True
    assert receipt["ha_writes_performed"] is False
    assert receipt["focused_ha_ui_acceptance"] == (f"operator_confirmed_{publisher._source_version}" if publisher._is_stable
                                                    else f"pending_{publisher.TAG}")
    fake.fail_after_post = False
    fake.calls.clear()
    assert run(fake, write=True)["status"] == "already_published_and_verified"
    assert not fake.writes()


def test_changed_latest_stable_after_post_is_not_reported_as_success(
    publisher, tmp_path
):
    fake = GitHub(publisher)
    fake.change_stable_after_post = True
    path = tmp_path / "receipt.json"
    with patch.object(publisher, "api", fake):
        assert publisher.main(COMMIT, path, "--publish") == 1
    assert json.loads(path.read_text())["status"] == "publication_result_unconfirmed"


def test_unusable_receipt_path_stops_before_any_api_access(publisher, tmp_path):
    with patch.object(publisher, "api") as api:
        with pytest.raises(OSError):
            publisher.main(COMMIT, tmp_path / "missing" / "receipt.json", "--publish")
    api.assert_not_called()


def test_check_receipt_is_explicitly_read_only(publisher, tmp_path):
    fake = GitHub(publisher)
    path = tmp_path / "receipt.json"
    with patch.object(publisher, "api", fake):
        assert publisher.main(COMMIT, path) == 0
    receipt = json.loads(path.read_text())
    assert receipt["status"] == "ready_to_publish"
    assert receipt["release_write_attempted"] is False
    assert not fake.writes()


def test_api_boundary_rejects_other_writes_and_hides_gh_stderr(publisher):
    for path, method in [
        (publisher.API_PREFIX + "/git/refs", "POST"),
        ("repos/other/repo", "GET"),
    ]:
        with patch.object(publisher.subprocess, "run") as process:
            with pytest.raises(publisher.PublicationError):
                publisher.api(path, method=method)
            process.assert_not_called()
    with patch.object(
        publisher.subprocess,
        "run",
        return_value=types.SimpleNamespace(
            returncode=1, stderr="private_marker token=secret", stdout=""
        ),
    ) as process:
        with pytest.raises(publisher.PublicationError) as caught:
            publisher.api(publisher.API_PREFIX)
    assert "private_marker" not in str(caught.value)
    assert process.call_args.args[0][2:4] == ["--hostname", "github.com"]


def test_standalone_read_only_shell_works_without_a_checkout(publisher, tmp_path):
    """Run the whole shell/Python/log chain with an executable fake gh."""
    fake = GitHub(publisher)
    run(fake)
    responses = {
        path: fake(path) for method, path, _ in list(fake.calls) if method == "GET"
    }
    fixtures = tmp_path / "responses.json"
    fixtures.write_text(json.dumps(responses))
    calls = tmp_path / "calls.log"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "python3").symlink_to(sys.executable)
    gh = bin_dir / "gh"
    gh.write_text(
        f"#!{sys.executable}\n"
        "import json,sys\nfrom pathlib import Path\n"
        f"responses=json.loads(Path({str(fixtures)!r}).read_text())\n"
        "assert sys.argv[1:4] == ['api','--hostname','github.com']\n"
        "assert sys.argv[sys.argv.index('--method')+1] == 'GET'\n"
        f"with Path({str(calls)!r}).open('a') as log: log.write(sys.argv[-1]+'\\n')\n"
        "value=responses[sys.argv[-1]]\n"
        "if value is None:\n print('HTTP 404',file=sys.stderr)\n sys.exit(1)\n"
        "print(json.dumps(value))\n"
    )
    gh.chmod(0o700)
    diagnostics = tmp_path / "diagnostics"
    script = tmp_path / publisher._script.name
    # Redirect only the diagnostic directory; do not repurpose HOME.
    source = publisher._script.read_text()
    line = 'DIAG_DIR="${HOME}/Downloads/HA/05_Diagnose"'
    assert source.count(line) == 1
    script.write_text(source.replace(line, f'DIAG_DIR="{diagnostics}"'))
    result = subprocess.run(
        ["/bin/bash", str(script), "--check", COMMIT],
        cwd=tmp_path,
        env={**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin"},
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    receipts = list(diagnostics.glob("*.json"))
    assert len(receipts) == 1
    receipt = json.loads(receipts[0].read_text())
    assert receipt["status"] == "ready_to_publish"
    assert receipt["release_write_attempted"] is False
    assert receipt["component_files_identical"] == publisher._identical_files
    assert len(list(diagnostics.glob("*.log"))) == 1
    assert calls.read_text().splitlines()


@pytest.mark.parametrize(
    "args,status",
    [
        (["--help"], 0),
        ([], 2),
        (["--publish"], 2),
        (["--check", "a" * 40], 1),
        (["--publish", "a" * 40], 1),
        (["--unknown", "a" * 40], 2),
    ],
)
def test_shell_guard_runs_before_any_external_command(publisher, args, status):
    result = subprocess.run(
        ["/bin/bash", str(publisher._script), *args],
        env={"PATH": "/nonexistent"},
        text=True,
        capture_output=True,
        timeout=5,
        check=False,
    )
    assert result.returncode == status
    assert "unbound variable" not in result.stderr


def test_profiles_preserve_the_preceding_published_betas(publisher):
    if publisher.TAG in {"8.3.3b1", "8.3.3", "8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
        expected = {
            "8.2.0b1": "abbb6b7701134ac2573f35b425ab3f0697a80540",
            "8.2.0b2": "80bf9195ecc3d42d9e4d1beb4ce8143e2c2df2c8",
            "8.2.0": "5a0bf684eb44fd54c4e91d7cbce9e90798b72fa5",
            "8.3.0b1": "a6b9df9f57dec3e93c8f698133cdb0e7e4c3e937",
            "8.3.0b2": "50b5711213bd8a1706871718a283b9fcb4db257d",
            "8.3.0b3": "9d75aa8673c417f24caaa1f83181b5ef811d56fc",
            "8.3.0b4": "a8728e35837cc93ccc0ef0780e8f3dc2c0b65ce5",
            "8.3.0": "3ca9a1c166920fbdda88d15238affafe520f4b68",
            "8.3.1b1": "c7b20c78d4273a33ba8c6f06c1834fc2f22c8665",
            "8.3.1": "fa298ca72bf62da727797f9bfcacf95c83ffeaf1",
            "8.3.2b1": "5a39c3cdbf31f0807f52bcb4acb26190cc1e8423",
            "8.3.2": "aea4c5eab0534a6e675a4f564bde7521df193c58",
        }
        if publisher.TAG == "8.3.3":
            expected["8.3.3b1"] = "d9fbc3fd49220b0ecc019d2babe0c173c46986f5"
            assert publisher.SOURCE_RELEASE_ID == 429321251
        if publisher.TAG in {"8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            expected["8.3.3b1"] = "d9fbc3fd49220b0ecc019d2babe0c173c46986f5"
            expected["8.3.3"] = "3d4fad2330c89f134eba208e8b2db55705177e7d"
        if publisher.TAG == "8.3.4":
            expected["8.3.4b1"] = "1e5c5d1a7fc1c18d520e99189ae4dd5894621706"
            assert publisher.SOURCE_RELEASE_ID == 437718127
        if publisher.TAG in {"8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            expected["8.3.4b1"] = "1e5c5d1a7fc1c18d520e99189ae4dd5894621706"
            expected["8.3.4"] = "f4479897023fa35d7c2fcb4c4859c4de8861fdda"
        if publisher.TAG in {"8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            expected["8.3.5b1"] = "af1220249e672bd8a6742c73022a7c42aca2f20a"
        if publisher.TAG in {"8.3.5b3", "8.3.5b4", "8.3.5b5"}:
            expected["8.3.5b2"] = "f8ea38babdfd44354059927888fb54fd662e5696"
        if publisher.TAG in {"8.3.5b4", "8.3.5b5"}:
            expected["8.3.5b3"] = "b6c4502e5cdeb48121be628fdb7eda579df4f7c3"
        if publisher.TAG == "8.3.5b5":
            expected["8.3.5b4"] = "a6a233513ac8e7c5937f9c41eee085e76108e801"
        assert publisher.PRESERVED_TAGS == expected
        assert publisher.STABLE_RELEASE_ID == (437853341 if publisher.TAG in {"8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"} else 429354633 if publisher.TAG in {"8.3.4b1", "8.3.4", "8.3.5b1", "8.3.5b2", "8.3.5b3", "8.3.5b4", "8.3.5b5"} else 426633496)
        return
    if publisher.TAG in {"8.3.0b2", "8.3.0b3", "8.3.0b4", "8.3.0", "8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2"}:
        assert (
            publisher.PRESERVED_TAGS["8.3.0b1"]
            == "a6b9df9f57dec3e93c8f698133cdb0e7e4c3e937"
        )
    else:
        assert "8.3.0b1" not in publisher.PRESERVED_TAGS
    if publisher.TAG in {"8.3.0b3", "8.3.0b4", "8.3.0", "8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2"}:
        assert publisher.PRESERVED_TAGS["8.3.0b2"] == "50b5711213bd8a1706871718a283b9fcb4db257d"
    else:
        assert "8.3.0b2" not in publisher.PRESERVED_TAGS
    if publisher.TAG in {"8.3.0b4", "8.3.0", "8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2"}:
        assert publisher.PRESERVED_TAGS["8.3.0b3"] == "9d75aa8673c417f24caaa1f83181b5ef811d56fc"
    else:
        assert "8.3.0b3" not in publisher.PRESERVED_TAGS
    if publisher.TAG in {"8.3.1b1", "8.3.1", "8.3.2b1", "8.3.2"}:
        assert publisher.PRESERVED_TAGS["8.3.0b4"] == "a8728e35837cc93ccc0ef0780e8f3dc2c0b65ce5"
        assert publisher.PRESERVED_TAGS["8.3.0"] == "3ca9a1c166920fbdda88d15238affafe520f4b68"
        assert publisher.STABLE_RELEASE_ID == (424249153 if publisher.TAG in {"8.3.2b1", "8.3.2"} else 422817883)
        if publisher.TAG == "8.3.1":
            assert publisher.PRESERVED_TAGS["8.3.1b1"] == publisher.REVIEWED_SOURCE
        if publisher.TAG in {"8.3.2b1", "8.3.2"}:
            assert len(publisher.PRESERVED_TAGS) == (11 if publisher.TAG == "8.3.2" else 10)
            assert publisher.PRESERVED_TAGS["8.3.1b1"] == "c7b20c78d4273a33ba8c6f06c1834fc2f22c8665"
            assert publisher.PRESERVED_TAGS["8.3.1"] == "fa298ca72bf62da727797f9bfcacf95c83ffeaf1"
        if publisher.TAG == "8.3.2":
            assert publisher.PRESERVED_TAGS["8.3.2b1"] == publisher.REVIEWED_SOURCE
    else:
        assert publisher.STABLE_RELEASE_ID == 420392277


@pytest.mark.parametrize("publisher", [STABLE_PROFILE, STABLE831_PROFILE, STABLE832_PROFILE, STABLE833_PROFILE, STABLE834_PROFILE], indirect=True)
def test_stable_profile_retains_accepted_beta_and_marks_the_latest_release(publisher):
    assert publisher.PRESERVED_TAGS[publisher._source_version] == publisher.REVIEWED_SOURCE
    fake = GitHub(publisher)
    result = run(fake, write=True)
    assert result["prerelease"] is False
    assert result["stable_release_id"] == fake.release["id"]
    assert result["latest_stable_verified"] is True
    fake.calls.clear()
    assert run(fake)["status"] == "already_published_and_verified"
    assert not fake.writes()


@pytest.mark.parametrize("area,key,value", [
    ("previous_stable", "id", 1),
    ("source_release", "id", 1),
    ("source_release", "draft", True),
    ("source_release", "prerelease", False),
])
@pytest.mark.parametrize("publisher", [STABLE_PROFILE, STABLE831_PROFILE, STABLE832_PROFILE, STABLE833_PROFILE, STABLE834_PROFILE], indirect=True)
def test_stable_profile_requires_actual_unchanged_accepted_publications(publisher, area, key, value):
    fake = GitHub(publisher)
    getattr(fake, area)[key] = value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [STABLE_PROFILE, BETA831_PROFILE, STABLE831_PROFILE, BETA832_PROFILE, STABLE832_PROFILE, BETA833_PROFILE, STABLE833_PROFILE, STABLE834_PROFILE], indirect=True)
def test_publication_profile_rechecks_latest_immediately_before_creation(publisher):
    fake = GitHub(publisher)
    latest_reads = 0
    def changing_api(path, **kwargs):
        nonlocal latest_reads
        if path.endswith("/releases/latest"):
            latest_reads += 1
            if latest_reads == 2:
                fake.stable["id"] = 1
        return fake(path, **kwargs)
    with patch.object(publisher, "api", changing_api), pytest.raises(publisher.PublicationError):
        publisher.publish(COMMIT, {"release_write_attempted": False}, allow_write=True)
    assert latest_reads == 2
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [BETA831_PROFILE, BETA832_PROFILE, BETA833_PROFILE], indirect=True)
@pytest.mark.parametrize(
    "field,value",
    [("tag_name", "8.2.0"), ("draft", True), ("prerelease", True)],
)
def test_beta_profile_requires_the_reviewed_latest_stable(publisher, field, value):
    fake = GitHub(publisher)
    fake.stable[field] = value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [STABLE834_PROFILE], indirect=True)
@pytest.mark.parametrize("body", [None, "changed accepted notes"])
def test_stable834_requires_the_exact_accepted_beta_body(publisher, body):
    fake = GitHub(publisher)
    fake.source_release["body"] = body
    with pytest.raises(publisher.PublicationError, match="accepted beta release notes"):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [STABLE834_PROFILE], indirect=True)
def test_stable834_refuses_the_deferred_hgt_runtime_change(publisher):
    fake = GitHub(publisher)
    fake.candidate[PREFIX + "sensor.py"] = ("100644", blob("deferred HGT descriptor change"))
    with pytest.raises(publisher.PublicationError, match="Component code differs"):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [("v1.8", "8.3.4", "8.3.5b1", "b144a0b73d81358f27fd6ecd89a47120c8a0a1b9"),
                                       ("v1.9", "8.3.5b1", "8.3.5b2", "71c4c6269ea0c06cc5d2c43db9b0a24d8e6e9c08"),
                                       ("v1.10", "8.3.5b2", "8.3.5b3", "9d7be4f935e751314bb950c70869bf09b143a6b1"),
                                       ("v1.11", "8.3.5b3", "8.3.5b4", "29d9bc73b2ad0dedc91c73cf167f46223330d22a"),
                                       ("v1.12", "8.3.5b4", "8.3.5b5", "6873c0390cb276dc6afa2c347d055e995d7bf956")], indirect=True)
@pytest.mark.parametrize("path", ["requirements_test.txt", "requirements_test_min.txt", "requirements_ci_security.txt",
                                  "pytest.ini", "pyproject.toml", "scripts/check_ci_security.py", "scripts/check_dependency_advisories.py",
                                  "scripts/check_test_lockfiles.py", "scripts/check_quality_coverage.py", ".github/dependabot.yml"])
def test_beta835_rejects_changed_validation_policy_or_dependency_locks(publisher, path):
    fake = GitHub(publisher)
    assert (path in fake.candidate) is (path != "pyproject.toml")
    fake.candidate[path] = ("100644", OTHER)
    with pytest.raises(publisher.PublicationError, match="CI policy"):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [("v1.11", "8.3.5b3", "8.3.5b4", "29d9bc73b2ad0dedc91c73cf167f46223330d22a"),
                                       ("v1.12", "8.3.5b4", "8.3.5b5", "6873c0390cb276dc6afa2c347d055e995d7bf956")], indirect=True)
@pytest.mark.parametrize("change", ["wrong_head", "wrong_app"])
def test_beta835b4_checks_codeql_aggregate_provenance_when_emitted(publisher, change):
    fake = GitHub(publisher)
    fake.rows.append(dict(id=1000, name="CodeQL", status="completed", conclusion="success",
                          head_sha=OTHER if change == "wrong_head" else COMMIT,
                          app={"id": 15368 if change == "wrong_app" else 57789}))
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [("v1.11", "8.3.5b3", "8.3.5b4", "29d9bc73b2ad0dedc91c73cf167f46223330d22a"),
                                       ("v1.12", "8.3.5b4", "8.3.5b5", "6873c0390cb276dc6afa2c347d055e995d7bf956")], indirect=True)
@pytest.mark.parametrize("different_minimum", ["2026.8.3", "2026.12.2"])
def test_beta835b4_preserves_the_core_security_minimum(publisher, different_minimum):
    fake = GitHub(publisher)
    assert fake.source_hacs["homeassistant"] == fake.hacs["homeassistant"] == "2026.11.0"
    fake.source_hacs["homeassistant"] = fake.hacs["homeassistant"] = different_minimum
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()



BETA835B5_PROFILE = ("v1.12", "8.3.5b4", "8.3.5b5", "6873c0390cb276dc6afa2c347d055e995d7bf956")


@pytest.mark.parametrize("publisher", [BETA835B5_PROFILE], indirect=True)
@pytest.mark.parametrize("area,key,value", [
    ("account", "login", "unrelated-account"),
    ("account", "id", 1),
    ("approved_merge", "sha", OTHER),
    ("approved_merge", "parents", [{"sha": OTHER}]),
    ("approved_merge", "parents", []),
    ("approved_merge", "verification", {"verified": False, "reason": "unsigned"}),
    ("approved_merge", "author", {"name": "unrelated-account", "email": "example@example.invalid"}),
    ("approved_merge", "committer", {"name": "unrelated-account", "email": "example@example.invalid"}),
])
def test_b5_requires_fixed_identity_and_signed_direct_parent(publisher, area, key, value):
    fake = GitHub(publisher)
    getattr(fake, area)[key] = value
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [BETA835B5_PROFILE], indirect=True)
@pytest.mark.parametrize("change", ["missing", "duplicate", "wrong-id", "unexpected"])
def test_b5_requires_complete_prior_release_inventory(publisher, change):
    fake = GitHub(publisher)
    if change == "missing":
        fake.prior_records.pop()
    elif change == "duplicate":
        fake.prior_records.append(copy.deepcopy(fake.prior_records[0]))
    elif change == "wrong-id":
        fake.prior_records[0]["id"] = -1
    else:
        fake.prior_records.append({"tag_name": "unexpected", "id": 1})
    with pytest.raises(publisher.PublicationError):
        run(fake, write=True)
    assert not fake.writes()


@pytest.mark.parametrize("publisher", [BETA835B5_PROFILE], indirect=True)
def test_b5_detects_changed_old_notes_without_overwriting_them(publisher):
    fake = GitHub(publisher)
    fake.change_prior_after_post = True
    with pytest.raises(publisher.PublicationError, match="release record changed"):
        run(fake, write=True)
    assert len(fake.writes()) == 1
    assert fake.writes()[0][1] == publisher.API_PREFIX + "/releases"


@pytest.mark.parametrize("publisher", [BETA835B5_PROFILE], indirect=True)
def test_b5_records_preservation_of_all_twenty_old_releases(publisher):
    fake = GitHub(publisher)
    assert run(fake)["preserved_release_records_verified"] == 20
    assert not fake.writes()
    assert run(fake, write=True)["preserved_release_records_verified"] == 20
    assert len(fake.writes()) == 1
    assert run(fake)["status"] == "already_published_and_verified"
    assert len(fake.writes()) == 1
