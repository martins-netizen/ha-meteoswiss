"""Assess one owner decision for this exact isolated test run. Never edit the audit."""

from __future__ import annotations

import hashlib
from http.client import HTTPException, HTTPSConnection
import json
import os
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

OWNER = "martins-netizen"
OWNER_ID = 299523863
REPOSITORY = "martins-netizen/ha-meteoswiss"
REPOSITORY_ID = 1333898084
BRANCH = "development"
WORKFLOW = "ci"
ROLES = ("minimum", "current")
# Canonical SHA-256 of the entire independently reviewed failed report except its time.
# This includes all platform selections, versions, lock owners and advisory IDs.
AUDIT = "44f3e0cecc06bf9f33a6bdb6c88e1fa972e258eed948d58db9105fae39e82112"
PR = 194
SOURCE = "fix/station-window-polling"
BASE = "4e76ca3985fa29575b9baac6670cf9d763957eed"
START = datetime(2026, 12, 27, tzinfo=UTC)
STOP = datetime(2026, 12, 29, 23, tzinfo=UTC)
DAY = timedelta(hours=24)
PREFIX = "HA-isolation-v2 "
SCOPE = (
    "PR194 orjson==3.13.0 PYSEC-2026-4403/4404/4405/4406+4aliases CVE-2026-120505 "
    "pillow==13.0.0 GHSA-rr9w-vmjp-9cg9"
)


class Blocked(ValueError):
    """A fixed diagnostic, never a comment body or raw event value."""


def require(condition, reason):
    if not condition:
        raise Blocked(reason)


def unique(items):
    result = dict(items)
    require(len(result) == len(items), "duplicate JSON field")
    return result


def read_json(path, expected=None):
    require(path.is_file() and not path.is_symlink(), "missing regular input")
    with path.open("rb") as stream:
        raw = stream.read(1048577)
    require(len(raw) <= 1048576, "input too large")
    if expected is not None:
        require(hashlib.sha256(raw).hexdigest() == expected, "metadata digest")
    return json.loads(raw, object_pairs_hook=unique)


def verify_audit(report, now):
    timestamp = datetime.fromisoformat(report["checked_at_utc"])
    require(timedelta() <= now - timestamp < DAY, "audit time")
    stable = {k: v for k, v in report.items() if k != "checked_at_utc"}
    payload = json.dumps(stable, sort_keys=True, separators=(",", ":"), allow_nan=False)
    require(
        hashlib.sha256(payload.encode()).hexdigest() == AUDIT,
        "unreviewed inventory or findings",
    )
    return timestamp


def checked_sha(value):
    require(re.fullmatch("[0-9a-f]{40}", value), "revision")
    return value


def public_metadata(path):
    """Read public merge evidence only. No token, redirect, or alternate origin."""
    conn = HTTPSConnection("api.github.com", timeout=10)
    try:
        conn.request(
            "GET", f"/repos/{REPOSITORY}/{path}",
            headers={"User-Agent": "ha-meteoswiss-merge-review", "Accept": "application/vnd.github+json"},
        )
        response = conn.getresponse()
        require(response.status == 200, "merge metadata unavailable")
        raw = response.read(1048577)
        require(len(raw) <= 1048576, "merge metadata too large")
        return json.loads(raw, object_pairs_hook=unique)
    finally:
        conn.close()


def check_pr(pr):
    require(pr["number"] == PR, "PR number")
    require(pr["user"]["id"] == OWNER_ID, "PR author")
    require(pr["base"]["repo"]["id"] == REPOSITORY_ID, "base repository")
    require(pr["base"]["ref"] == BRANCH, "base branch")
    require(pr["head"]["repo"]["id"] == REPOSITORY_ID, "fork")
    require(pr["head"]["ref"] == SOURCE, "source branch")
    return checked_sha(pr["head"]["sha"])


def check_squash(sha, tree):
    """Only the signed, single-parent merge of the reviewed PR can qualify."""
    pr = public_metadata(f"pulls/{PR}")
    head = check_pr(pr)
    require(pr["merged"] is True and pr["merge_commit_sha"] == sha, "different merge")
    source = public_metadata(f"git/commits/{head}")
    merge = public_metadata(f"git/commits/{sha}")
    require(source["sha"] == head and merge["sha"] == sha, "wrong commit metadata")
    require(source["tree"]["sha"] == tree == merge["tree"]["sha"], "changed merge tree")
    require([p["sha"] for p in merge["parents"]] == [BASE], "squash parent")
    require(merge["verification"]["verified"] is True, "unverified merge")


def context(env, event):
    require(env["GITHUB_REPOSITORY"] == REPOSITORY, "repository")
    require(event["repository"]["id"] == REPOSITORY_ID, "repository id")
    require(event["repository"]["owner"]["id"] == OWNER_ID, "owner")
    ref = env["GITHUB_REF"]
    sha = checked_sha(env["GITHUB_SHA"])
    workflow = WORKFLOW
    if env["GITHUB_EVENT_NAME"] == "pull_request":
        pr = event["pull_request"]
        require(event["number"] == PR and ref == f"refs/pull/{PR}/merge", "PR ref")
        head, base = check_pr(pr), checked_sha(pr["base"]["sha"])
    else:
        require(env["GITHUB_EVENT_NAME"] == "push", "event")
        require(event["ref"] == ref and event["after"] == sha, "push revision")
        head, base = sha, checked_sha(event["before"])
        require(ref == f"refs/heads/{BRANCH}", "branch")
    require(
        env["GITHUB_WORKFLOW_REF"]
        == f"{REPOSITORY}/.github/workflows/{workflow}.yml@{ref}",
        "workflow",
    )
    require(base == BASE, "unreviewed base")
    return head, base


def check_roles(env, tree, now):
    require(env["MATRIX_RESULT"] == "success", "matrix")
    run, attempt = env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"]
    require(
        all(re.fullmatch("[1-9][0-9]{0,19}", v) for v in (run, attempt)), "run identity"
    )
    times = []
    for key, role in zip(("MINIMUM_RECEIPT", "CURRENT_RECEIPT"), ROLES, strict=True):
        fields = env[key].split(":")
        require(
            fields[:-1] == [role, run, attempt, env["GITHUB_SHA"], tree],
            "role or run mismatch",
        )
        require(re.fullmatch("[0-9]{10}", fields[-1]), "role timestamp")
        stamp = datetime.fromtimestamp(int(fields[-1]), UTC)
        require(timedelta() <= now - stamp < DAY, "role time")
        times.append(stamp)
    return min(times), max(times)


def statement(env, head, base, tree, attempt):
    return (
        f"{PREFIX}approve {REPOSITORY} {env['GITHUB_REF']} head={head} base={base} "
        f"tested={env['GITHUB_SHA']} tree={tree} run={env['GITHUB_RUN_ID']}/{attempt} "
        f"minimum+current {SCOPE} audit={AUDIT} max=24h until=2026-12-29T23:00Z"
    )


def verify_comment(rows, head, expected, run, earliest, now):
    require(isinstance(rows, list) and len(rows) < 100, "incomplete comment list")
    matches = [
        r
        for r in rows
        if r["user"]["id"] == OWNER_ID
        and r["body"].startswith(PREFIX)
        and run in r["body"]
    ]
    require(len(matches) == 1, "missing or ambiguous owner decision")
    row = matches[0]
    require(row["user"]["type"] == "User" and row["user"]["login"] == OWNER, "identity")
    require(row["commit_id"] == head and row["path"] is None, "commit scope")
    require(row["body"] == expected, "decision scope")
    require(row["updated_at"] == row["created_at"], "edited decision")
    created = datetime.fromisoformat(row["created_at"])
    require(START <= created < earliest and now - created < DAY, "decision time")
    return min(created + DAY, STOP)


def evaluate(env, event, report, rows, now):
    require(START <= now < STOP, "review window")
    checked = verify_audit(report, now)
    head, base = context(env, event)
    require(env["CHECKED_SHA"] == env["GITHUB_SHA"], "different checkout")
    tree = checked_sha(env["CHECKED_TREE"])
    earliest, latest = check_roles(env, tree, now)
    require(latest <= checked, "audit precedes matrix")
    attempt = int(env["GITHUB_RUN_ATTEMPT"])
    require(attempt in (1, 2), "only one full rerun")
    if env["GITHUB_EVENT_NAME"] == "push":
        check_squash(head, tree)
        # Print only the exact normalized report already matched by verify_audit.
        print("Merge audit inventory:", AUDIT, file=sys.stderr)
        print(json.dumps(report, sort_keys=True, indent=2), file=sys.stderr)
    print("Review candidate (independent review required):", file=sys.stderr)
    print(statement(env, head, base, tree, 2), file=sys.stderr, flush=True)
    require(attempt > 1, "first attempt requires independent owner review")
    require(env["REVIEW_ACTOR"] == OWNER, "rerun actor")
    run = f" run={env['GITHUB_RUN_ID']}/{attempt} "
    return verify_comment(
        rows, head, statement(env, head, base, tree, attempt), run, earliest, now
    )


def main():
    try:
        env = os.environ
        event = read_json(Path(env["GITHUB_EVENT_PATH"]))
        report = read_json(
            Path(env["RUNNER_TEMP"]) / "meteoswiss-dependency-audit.json"
        )
        rows = read_json(
            Path(env["RUNNER_TEMP"]) / "commit-review.json", env["REVIEW_DIGEST"]
        )
        expires = evaluate(env, event, report, rows, datetime.now(UTC))
    except Blocked as err:
        print(f"Isolation review blocked: {err}", file=sys.stderr)
        return 1
    except (
        HTTPException,
        OSError,
        ValueError,
        IndexError,
        TypeError,
        KeyError,
        OverflowError,
        RecursionError,
        AttributeError,
    ):
        print(
            "Isolation review blocked: incomplete or invalid evidence", file=sys.stderr
        )
        return 1
    print(
        f"::warning::Active advisories remain. Owner decision for this isolated run only. Expires {expires.isoformat()}",
        file=sys.stderr,
    )
    print(f"Review scope: {SCOPE}", file=sys.stderr)
    print(int(expires.timestamp()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
