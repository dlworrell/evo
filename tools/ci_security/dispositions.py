#!/usr/bin/env python3
"""Check and apply the recorded dispositions of code scanning alerts.

docs/engineering/code-scanning-dispositions.toml records, for each alert that
EVO does not fix, its path, rule, exact count, GitHub dismissal reason, comment
and (for "won't fix") waiver.

``check`` validates the file and compares it with SARIF results. A result that
no entry covers is reported as a warning: it needs a fix or a disposition.
``dismiss`` applies the entries to the open alerts of one branch through the
GitHub API. It changes nothing without ``--apply``, and it leaves every alert
of a path and rule open when there are more of them than the entry counts.
With ``--approved`` it handles only the alerts that
docs/engineering/code-scanning-approvals.toml names, on the ref named there. It
fails before any change unless it can dismiss each of them. An approved alert
that is already dismissed counts as done.

Exit codes: 0 done, 1 undisposed results with ``check --strict``, 2 invalid
input or a failed request.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

import sarif_gate

ROOT = Path(__file__).resolve().parents[2]
DISPOSITIONS = ROOT / "docs/engineering/code-scanning-dispositions.toml"
WAIVERS = ROOT / "docs/engineering/CODE-SCANNING-WAIVERS.md"
APPROVALS = ROOT / "docs/engineering/code-scanning-approvals.toml"
SCHEMA = "evo.code-scanning-dispositions.v1"
APPROVALS_SCHEMA = "evo.code-scanning-approvals.v1"
# The branches that security.yml scans on every push. It skips pull requests into fitment and main, so
# their merge refs hold no alerts.
SCANNED_REFS = ("refs/heads/main", "refs/heads/fitment", "refs/heads/dev-daily")
WONT_FIX = "won't fix"
REASONS = ("false positive", "used in tests", WONT_FIX)
COMMENT_LIMIT = 280  # GitHub's limit for dismissed_comment
API = "https://api.github.com"


def load(path: Path = DISPOSITIONS, waivers: Path = WAIVERS, root: Path = ROOT) -> dict[tuple[str, str], dict]:
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != SCHEMA:
        raise ValueError(f"schema must be {SCHEMA}")
    waiver_text = waivers.read_text(encoding="utf-8")
    entries: dict[tuple[str, str], dict] = {}
    for entry in document.get("alert") or []:
        key = (entry.get("path"), entry.get("rule"))
        name = f"{key[0]} {key[1]}"
        if key in entries:
            raise ValueError(f"{name}: listed twice")
        if not all(isinstance(part, str) and part for part in key):
            raise ValueError(f"{name}: path and rule are required")
        if not (root / key[0]).is_file():
            raise ValueError(f"{name}: the file does not exist")
        count = entry.get("count")
        if type(count) is not int or count < 1:
            raise ValueError(f"{name}: count must be a positive number")
        if entry.get("reason") not in REASONS:
            raise ValueError(f"{name}: reason must be one of {', '.join(REASONS)}")
        comment = entry.get("comment")
        if not isinstance(comment, str) or not comment.strip() or len(comment) > COMMENT_LIMIT:
            raise ValueError(f"{name}: a comment of 1 to {COMMENT_LIMIT} characters is required")
        waiver = entry.get("waiver")
        if (entry["reason"] == WONT_FIX) != (waiver is not None):
            raise ValueError(f"{name}: a waiver is required for, and only for, \"{WONT_FIX}\"")
        if waiver is not None and f"## {waiver}:" not in waiver_text:
            raise ValueError(f"{name}: {waiver} is not in {waivers.name}")
        entries[key] = entry
    return entries


def load_approvals(entries: dict, path: Path = APPROVALS) -> tuple[str, set[tuple[str, str]]]:
    """The scanned branch and the listed (path, rule) pairs, each of which needs a disposition."""
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != APPROVALS_SCHEMA:
        raise ValueError(f"schema must be {APPROVALS_SCHEMA}")
    ref = document.get("ref")
    if ref not in SCANNED_REFS:
        raise ValueError(f"ref must be one of {', '.join(SCANNED_REFS)}")
    approved = [(alert.get("path"), alert.get("rule")) for alert in document.get("alert") or []]
    if not approved or len(set(approved)) != len(approved):
        raise ValueError("approvals must name at least one alert, each once")
    for key in approved:
        if key not in entries:
            raise ValueError(f"{key[0]} {key[1]}: approved without a disposition")
    return ref, set(approved)


def compare(entries: dict, found: list[dict]) -> tuple[list[dict], list[tuple]]:
    """Results without a disposition, and entries that count more than the scan reports."""
    counts = Counter((item["path"], item["rule"]) for item in found)
    missing = [item for item in found
               if counts[item["path"], item["rule"]] > entries.get((item["path"], item["rule"]), {"count": 0})["count"]]
    # One SARIF file covers one language, so only its own rules can be stale.
    languages = {rule.split("/")[0] for _, rule in counts}
    stale = [(key, entry["count"], counts[key]) for key, entry in entries.items()
             if key[1].split("/")[0] in languages and counts[key] < entry["count"]]
    return missing, stale


def plan(entries: dict, alerts: list[dict]) -> tuple[list[tuple[int, dict]], list[tuple]]:
    """Open alerts to dismiss, and the paths and rules that hold more alerts than their entry."""
    groups = defaultdict(list)
    for alert in alerts:
        groups[key_of(alert)].append(alert)
    dismissals, skipped = [], []
    for key, group in sorted(groups.items(), key=str):
        opened = [alert["number"] for alert in group if alert["state"] == "open"]
        if not opened:
            continue
        entry = entries.get(key)
        # Dismissed alerts use up the count, so a new alert cannot take their place.
        if entry is None or len(group) > entry["count"]:
            skipped.append((key, opened))
        else:
            dismissals += [(number, entry) for number in opened]
    return dismissals, skipped


def request(method: str, path: str, token: str, body: dict | None = None):
    call = urllib.request.Request(
        API + path, method=method, data=None if body is None else json.dumps(body).encode(),
        headers={"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
                 "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(call, timeout=60) as response:
        return json.load(response)


def key_of(alert: dict) -> tuple:
    return (((alert.get("most_recent_instance") or {}).get("location") or {}).get("path"),
            (alert.get("rule") or {}).get("id"))


def list_alerts(repository: str, ref: str, token: str, states=("open", "dismissed")) -> list[dict]:
    alerts = []
    for state in states:
        page = 1
        while True:
            batch = request("GET", f"/repos/{repository}/code-scanning/alerts?tool_name=CodeQL"
                            f"&state={state}{f'&ref={ref}' if ref else ''}&per_page=100&page={page}", token)
            alerts += batch
            if len(batch) < 100:
                break
            page += 1
    return alerts


def run_check(args, entries: dict) -> int:
    found = []
    for path in args.sarif:
        found += sarif_gate.results(json.loads(path.read_text(encoding="utf-8")))
    missing, stale = compare(entries, found)
    print(f"{len(entries)} entries are valid; {len(found)} result(s), {len(missing)} without a disposition.")
    for item in missing:
        print(f"::warning file={item['path']},line={item['line'] or 1}::{item['rule']} has no disposition: fix it, "
              f"or record why not in {DISPOSITIONS.relative_to(ROOT)}")
    for (path, rule), listed, seen in stale:
        print(f"::notice::{path} {rule}: {listed} listed, {seen} reported. Lower or remove the entry.")
    return 1 if missing and args.strict else 0


def run_dismiss(args, entries: dict) -> int:
    token = os.environ["GITHUB_TOKEN"]
    ref, approved = load_approvals(entries) if args.approved else (args.ref, None)
    alerts = list_alerts(args.repository, ref, token)
    dismissals, skipped = plan(entries, alerts)
    if approved is not None:
        if not alerts:
            raise ValueError(f"nothing dismissed: GitHub lists no CodeQL alerts for {ref}")
        seen = {key_of(alert) for alert in alerts}
        blocked = {key for key, _ in skipped}
        problems = [f"{path} {rule}: " + ("not found" if (path, rule) not in seen else "more than the recorded count")
                    for path, rule in sorted(approved) if (path, rule) not in seen or (path, rule) in blocked]
        if problems:
            # Where GitHub does hold the missing ones, on any ref and in any state.
            for alert in list_alerts(args.repository, "", token, ("open", "dismissed", "fixed")):
                if key_of(alert) in approved - seen:
                    latest = alert["most_recent_instance"]
                    print(f"elsewhere: #{alert['number']} {' '.join(key_of(alert))}: {alert['state']}, "
                          f"last seen {latest.get('state')} on {latest.get('ref')}")
            base = f"/repos/{args.repository}/code-scanning"  # Temporary: why main does not show them.
            for branch in ("main", "fitment"):
                for one in request("GET", f"{base}/analyses?ref=refs/heads/{branch}&per_page=60", token):
                    if "javascript" in (one.get("category") or "") and "language:" in one["category"]:
                        print("diagnose analysis", branch, one["commit_sha"][:10], one["created_at"], one["category"],
                              one["results_count"] > 0, repr(one.get("error")), repr(one.get("warning")))
            for query in ("ref=refs/heads/fitment&state=open", "ref=refs/heads/fitment&state=open&tool_name=CodeQL"):
                pages = [request("GET", f"{base}/alerts?per_page=100&page={page}&{query}", token) for page in range(1, 8)]
                print("diagnose query", query, [n for n in (339, 351) if n in {a["number"] for p in pages for a in p}])
            pages = [request("GET", f"{base}/alerts?per_page=100&page={page}&ref=refs/heads/main", token)
                     for page in range(1, 8)]
            shown = {key_of(alert) for page in pages for alert in page}
            recorded = [key for key in entries if key[1].startswith("js/")]
            print("diagnose main shows a recorded js key:", any(key in shown for key in recorded),
                  "all:", all(key in shown for key in recorded))
            raise ValueError(f"nothing dismissed on {ref}: " + "; ".join(problems))
        dismissals = [(number, entry) for number, entry in dismissals if (entry["path"], entry["rule"]) in approved]
        skipped = []
    for (path, rule), numbers in skipped:
        print(f"left open: {path} {rule} {numbers}: no entry covers all of them")
    for number, entry in dismissals:
        print(f"{'dismiss' if args.apply else 'would dismiss'} #{number} as {entry['reason']}: "
              f"{entry['path']} {entry['rule']}")
        if args.apply:
            request("PATCH", f"/repos/{args.repository}/code-scanning/alerts/{number}", token,
                    {"state": "dismissed", "dismissed_reason": entry["reason"],
                     "dismissed_comment": entry["comment"]})
    print(f"{len(dismissals)} alert(s) {'dismissed' if args.apply else 'would be dismissed'}, "
          f"{sum(len(numbers) for _, numbers in skipped)} left open.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="validate the file and compare it with SARIF results")
    check.add_argument("sarif", nargs="*", type=Path)
    check.add_argument("--strict", action="store_true", help="exit 1 when a result has no disposition")
    dismiss = commands.add_parser("dismiss", help="dismiss the listed alerts (dry run without --apply)")
    dismiss.add_argument("--repository", required=True)
    dismiss.add_argument("--ref", default="refs/heads/main")
    dismiss.add_argument("--approved", action="store_true", help="only the alerts and ref of the approvals file")
    dismiss.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        entries = load()
        return run_check(args, entries) if args.command == "check" else run_dismiss(args, entries)
    except (OSError, ValueError, KeyError, urllib.error.URLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
