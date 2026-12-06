#!/usr/bin/env python3
"""Decisions the Release workflow (.github/workflows/release-publish.yml) makes
before it cuts a tag (Catylist ADR-0013 section 5; fitment #144).

    release_guard.py version VERSION
        exit 0 when VERSION is a plain release version such as 0.1.0 or
        0.1.0-rc.1, else 1.

    release_guard.py checks --workflow FILE < check-runs.jsonl
        read one GitHub check-run object per line (``gh api --paginate ...
        --jq '.check_runs[]'``), ignore the runs of FILE's own jobs, and exit 0
        only when at least one other run exists and every one completed as
        success, neutral or skipped. The ignored names are read from FILE's job
        ``name:`` fields, so renaming a job cannot make the release wait on
        itself.

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable

VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?")
PASSING = frozenset({"success", "neutral", "skipped"})


def valid_version(version: str) -> bool:
    return VERSION.fullmatch(version) is not None


def job_names(workflow: str) -> set[str]:
    """The ``name:`` of every job in a workflow file (two-space indentation)."""
    names: set[str] = set()
    in_jobs = False
    for line in workflow.splitlines():
        if re.match(r"^\S", line):
            in_jobs = line.rstrip() == "jobs:"
            continue
        match = re.match(r"^    name:\s*(.+?)\s*$", line) if in_jobs else None
        if match:
            names.add(match.group(1).strip("'\""))
    return names


def evaluate(runs: Iterable[dict], own_jobs: set[str]) -> tuple[bool, list[str], int]:
    """(passed, problems, considered) for the check runs on one commit."""
    considered = [r for r in runs if r.get("name") not in own_jobs]
    if not considered:
        return False, ["no check has run on this commit; nothing proves it is releasable"], 0
    problems = [f"{r.get('name')}\t{r.get('status')}\t{r.get('conclusion') or ''}" for r in considered
                if r.get("status") != "completed" or r.get("conclusion") not in PASSING]
    return not problems, problems, len(considered)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("version")
    v.add_argument("version")
    c = sub.add_parser("checks")
    c.add_argument("--workflow", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "version":
        if valid_version(args.version):
            return 0
        print("Version must look like 0.1.0 or 0.1.0-rc.1.", file=sys.stderr)
        return 1
    own = job_names(args.workflow.read_text(encoding="utf-8"))
    if not own:
        print(f"{args.workflow} names no jobs; refusing to guess which runs are its own.", file=sys.stderr)
        return 1
    runs = [json.loads(line) for line in sys.stdin if line.strip()]
    passed, problems, considered = evaluate(runs, own)
    if not passed:
        print("Not every check passed:" if considered else "No check to rely on:", file=sys.stderr)
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1
    print(f"All {considered} checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
