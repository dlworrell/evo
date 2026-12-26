#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
# SPDX-License-Identifier: Apache-2.0
"""Evolve, replay and report real C projects through an installed EVO binary.

Every run uses the real Clang and Bubblewrap providers and the host's compiler.
Bundles are checked here with independent tools: hashlib, `git apply` and `cc`.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time

from test_standalone_cli import InstalledContract, descendants, remove_readonly, snapshot, write_json

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TRANSFORMATION = "catalyst.evo.c.constant-table-to-static"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def journal(checkpoint: Path) -> list:
    """Read the evaluation journal inside the integrity-checked checkpoint file."""
    data = checkpoint.read_bytes()
    text = data[data.index(b'{"schema":"catalyst.evo.evaluation-journal.v1"'):].decode("utf-8", "replace")
    return json.JSONDecoder().raw_decode(text)[0]["evaluations"]


def verify_seal(bundle: Path) -> None:
    recorded = {}
    for line in (bundle / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        recorded[name] = digest
    present = {name: hashlib.sha256(data).hexdigest()
               for name, data in snapshot(bundle).items() if name != "SHA256SUMS"}
    assert recorded == present, "SHA256SUMS does not describe the bundle"


def verify_shape(document: dict, name: str) -> None:
    """Hold the document to the names in its published schema."""
    schema = load(FIXTURES.parents[1] / "docs/schemas" / f"evo-{name}-v1.schema.json")
    assert set(document) == set(schema["required"]) == set(schema["properties"])
    for member, value in document.items():
        rule = schema["properties"][member]
        assert "const" not in rule or rule["const"] == value, member
        if rule.get("type") == "object":
            assert set(value) == set(rule["required"]), member


class Project:
    def __init__(self, contract: InstalledContract, name: str):
        self.contract = contract
        self.name = name
        self.root = contract.root / name
        self.root.mkdir()
        self.source = self.root / "project"
        shutil.copytree(FIXTURES / name, self.source)
        self.manifest = self.root / "manifest.json"
        self.settings = load(FIXTURES / f"{name}.manifest.json")
        write_json(self.manifest, self.settings)
        self.original = snapshot(self.source)
        self.analysis = self.root / "analysis"
        self.bundle = self.root / "bundle"

    def arguments(self, operation: str, output: Path, evidence: Path | None = None, *extra: object):
        chosen = () if operation == "analyze" else ("--evidence", evidence or self.analysis)
        return (operation, "--manifest", self.manifest, "--input", self.source, *chosen, "--output", output, *extra)

    def run(self, operation: str, output: Path, evidence: Path | None = None, *extra: object, status: int = 0):
        result = self.contract.run(*self.arguments(operation, output, evidence, *extra), status=status)
        assert snapshot(self.source) == self.original, "the caller's project changed"
        if status:
            self.contract.no_partial(output)
        return result

    def analyze(self) -> None:
        self.run("analyze", self.analysis)

    def reject(self, bundle: Path, status: int = 3) -> None:
        self.run("replay", self.root / "rejected", bundle, status=status)
        self.contract.run("report", "--evidence", bundle, "--output", self.root / "rejected", status=status)
        self.contract.no_partial(self.root / "rejected")


def check_champion(project: Project, changed_file: str, function: str) -> None:
    """The patch is a small real source change that applies only to the baseline."""
    bundle = project.bundle
    verify_seal(bundle)
    evidence = load(bundle / "evidence.json")
    summary = load(bundle / "summary.json")
    verify_shape(evidence, "evidence-bundle")
    verify_shape(summary, "evolution-summary")
    verify_shape(load(bundle / "search/evaluations.json"), "evaluation-journal")
    assert evidence["decision"] == summary["decision"] == "champion"
    assert not evidence["universal_improvement_claim"] and not evidence["globally_optimal_claim"]
    assert not evidence["source_modified"] and evidence["limitations"]
    assert [provider["identity"] for provider in evidence["providers"]] == [
        f"catalyst.evo.provider.{name}.v1"
        for name in ("clang-analysis", "clang-ast", "linux-bwrap", "local-evaluation")]
    # The improvement is measured, paired and unlikely to be noise.
    measured = evidence["measurement"]
    test = measured["sign_test"]
    assert measured["champion_median_ns"] < measured["baseline_median_ns"]
    assert measured["improvement_ppm"] >= 20000
    assert test["tail_outcomes"] * test["accepted_risk_denominator"] <= test["total_outcomes"]
    assert test["pairs"] == 10 and test["wins"] >= 9

    patch = bundle / "champion/candidate.patch"
    assert patch.read_text().count("\n+") - patch.read_text().count("\n+++") == len(evidence["changes"])
    patched = project.root / "patched"
    shutil.copytree(bundle / "baseline/snapshot", patched)
    # The bundle is published read-only, and a copy keeps those permissions.
    subprocess.run(["chmod", "-R", "u+w", str(patched)], check=True)
    assert snapshot(patched) == {name: data for name, data in project.original.items() if name in snapshot(patched)}
    subprocess.run(["git", "apply", str(patch)], cwd=patched, check=True)
    again = subprocess.run(["git", "apply", "--check", str(patch)], cwd=patched, capture_output=True, check=False)
    assert again.returncode != 0, "the patch applied to something other than the baseline"
    after = snapshot(patched)
    assert {name for name in after if after[name] != project.original[name]} == {changed_file}

    # Every recorded range maps the baseline bytes to the patched bytes.
    before_text, after_text = project.original[changed_file], after[changed_file]
    rebuilt, position = b"", 0
    for change in sorted(evidence["changes"], key=lambda item: item["before_start"]):
        assert change["file"] == changed_file and change["transformation"] == TRANSFORMATION
        assert before_text.count(b"\n", 0, change["before_start"]) + 1 == change["line"]
        assert load(bundle / change["evidence"])["transformation"]["identity"] == TRANSFORMATION
        rebuilt += before_text[position:change["before_start"]]
        assert len(rebuilt) == change["after_start"]
        rebuilt += after_text[change["after_start"]:change["after_end"]]
        position = change["before_end"]
    assert rebuilt + before_text[position:] == after_text
    body = after_text.decode()[after_text.decode().index(f"{function}("):]
    assert re.search(r"\{\s*(int [^;]*;\s*)*static const ", body[:400]), body[:400]

    # An ordinary build of the patched project still passes its own check.
    build = project.root / "patched-build"
    for command in (["cmake", "-S", patched, "-B", build], ["cmake", "--build", build],
                    [build / Path(project.settings["build"]["correctness"][0]).name]):
        subprocess.run([str(part) for part in command], check=True, capture_output=True)
    report = (bundle / "report.md").read_text()
    assert "less time than the baseline" in report and "does not show that no better program exists" in report


def check_replay(project: Project, *extra: object) -> Path:
    output = project.root / "replay"
    result = project.run("replay", output, project.bundle, *extra)
    summary = json.loads(result.stdout)
    assert summary["decision"] == "reproduced" and summary == load(output / "summary.json")
    verify_seal(output)
    verify_shape(load(output / "evidence.json"), "replay-evidence")
    for name in ("champion/candidate.patch", "champion/candidate.json", "champion/recipe.json", "search/search.json"):
        assert (output / name).read_bytes() == (project.bundle / name).read_bytes(), name
    seal = hashlib.sha256((project.bundle / "SHA256SUMS").read_bytes()).hexdigest()
    assert seal in (output / "evidence.json").read_text(), "replay is not bound to the replayed bundle"
    # Fresh measurements, not copied ones.
    assert load(output / "evidence.json")["measurement"] != load(project.bundle / "evidence.json")["measurement"]
    for source, name in ((project.bundle, "bundle-report"), (output, "replay-report")):
        derived = project.root / name
        project.contract.run("report", "--evidence", source, "--output", derived)
        for projection in ("summary.json", "report.md"):
            assert (derived / projection).read_bytes() == (source / projection).read_bytes()
    # A replay is a result, not a bundle that can be replayed again.
    project.run("replay", project.root / "rejected", output, status=3)
    return output


def check_tampering(project: Project) -> None:
    def copied(name: str) -> Path:
        target = project.root / name
        shutil.copytree(project.bundle, target)
        return target

    modified = copied("modified")
    patch = modified / "champion/candidate.patch"
    patch.write_bytes(patch.read_bytes().replace(b"static", b"extern"))
    project.reject(modified)
    missing = copied("missing")
    (missing / "champion/assurance/assurance.json").unlink()
    project.reject(missing)
    extra = copied("extra")
    (extra / "note.txt").write_text("added later\n")
    project.reject(extra)
    # Without its seal a bundle is only analysis evidence: report says no more
    # than that, and replay refuses it.
    unsealed = copied("unsealed")
    (unsealed / "SHA256SUMS").unlink()
    project.run("replay", project.root / "rejected", unsealed, status=3)
    # Resealing hides a change from the checksums, not from replay.
    forged = copied("forged")
    patch = forged / "champion/candidate.patch"
    patch.write_bytes(patch.read_bytes().replace(b"static", b"extern"))
    sums = forged / "SHA256SUMS"
    old = hashlib.sha256((project.bundle / "champion/candidate.patch").read_bytes()).hexdigest()
    sums.write_text(sums.read_text().replace(old, hashlib.sha256(patch.read_bytes()).hexdigest()))
    project.run("replay", project.root / "rejected", forged, status=24)

    changed = project.source / "main.c"
    changed.write_bytes(project.original["main.c"] + b"\n")
    tracked, project.original = project.original, snapshot(project.source)
    project.run("replay", project.root / "rejected", project.bundle, status=24)
    project.run("evolve", project.root / "rejected", status=3)
    changed.write_bytes(tracked["main.c"])
    project.original = tracked


def check_checkpoint(project: Project, checkpoint: Path) -> None:
    project.run("evolve", project.root / "rejected", None, "--checkpoint", checkpoint, status=3)
    project.run("evolve", project.root / "rejected", None,
                "--checkpoint", project.root / "absent", "--resume", status=3)
    recorded = checkpoint.read_bytes()
    resumed = project.root / "resumed"
    project.run("evolve", resumed, None, "--checkpoint", checkpoint, "--resume")
    assert checkpoint.read_bytes() == recorded, "a finished search was evaluated again"
    for name in ("search/search.json", "search/evaluations.json"):
        assert (resumed / name).read_bytes() == (project.bundle / name).read_bytes(), name
    checkpoint.write_bytes(recorded.replace(b'"ordinal":0', b'"ordinal":7'))
    project.run("evolve", project.root / "rejected", None, "--checkpoint", checkpoint, "--resume", status=3)
    checkpoint.write_bytes(recorded)


def check_interruption(project: Project) -> None:
    """A stopped evolve publishes nothing and resumes from its checkpoint."""
    contract = project.contract
    for interrupt in (signal.SIGINT, signal.SIGTERM):
        checkpoint = project.root / f"checkpoint-{interrupt.name}"
        output = project.root / f"interrupted-{interrupt.name}"
        process = subprocess.Popen(
            ["evo", *map(str, project.arguments("evolve", output, None, "--checkpoint", checkpoint))],
            cwd=contract.cwd, env=contract.environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 60
            while process.poll() is None and time.monotonic() < deadline:
                if checkpoint.is_file() and journal(checkpoint):
                    break
                time.sleep(0.005)
            assert process.poll() is None, f"evolve ended before {interrupt.name}: {process.communicate()}"
            active = descendants(process.pid)
            process.send_signal(interrupt)
            stdout, stderr = process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=10)
        assert process.returncode == 130 and not stdout, (process.returncode, stdout, stderr)
        contract.no_partial(output)
        deadline = time.monotonic() + 2
        while any(Path(f"/proc/{child}").exists() for child in active) and time.monotonic() < deadline:
            time.sleep(0.025)
        assert not any(Path(f"/proc/{child}").exists() for child in active), "a sandboxed process survived"
        assert snapshot(project.source) == project.original
        first = journal(checkpoint)
        project.run("evolve", output, None, "--checkpoint", checkpoint, "--resume")
        assert journal(checkpoint)[:len(first)] == first, "resume discarded finished work"
        assert load(output / "evidence.json")["decision"] == "champion"
        contract.checks += 1


def check_refusals(project: Project) -> None:
    def variant(name: str, **build: object) -> Project:
        settings = copy.deepcopy(project.settings)
        settings["build"].update(build)
        write_json(project.manifest, settings)
        project.analysis = project.root / f"analysis-{name}"
        project.analyze()
        return project

    kept = project.analysis
    # The workload never reaches the changed code, so nothing can be faster.
    variant("no-champion", benchmark=["/bin/sleep", "0.05"])
    project.run("evolve", project.root / "rejected", status=23)
    variant("no-benchmark", benchmark=["/bin/true"], benchmark_required=False)
    project.run("evolve", project.root / "rejected", status=13)
    write_json(project.manifest, project.settings)
    project.analysis = kept


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, required=True)
    prefix = parser.parse_args().prefix.resolve(strict=True)
    assert (prefix / "bin/evo").is_file(), "installed canonical executable missing"
    # The digests in the fixture's README pin the upstream code.
    upstream = FIXTURES / "representative-c"
    pinned = re.findall(r"^\| `(\S+)` \| `([0-9a-f]{64})` \|$", (upstream / "README.md").read_text(), re.M)
    assert len(pinned) == 5
    for name, digest in pinned:
        assert hashlib.sha256((upstream / name).read_bytes()).hexdigest() == digest, f"{name} was modified"

    root = Path(tempfile.mkdtemp(prefix="evo-installed-evolution-")).resolve()
    try:
        contract = InstalledContract(prefix, root)
        oracle = Project(contract, "oracle-c")
        oracle.analyze()
        checkpoint = oracle.root / "checkpoint"
        oracle.run("evolve", oracle.bundle, None, "--checkpoint", checkpoint)
        check_champion(oracle, "digest.c", "digest_step")
        check_replay(oracle, "--checkpoint", checkpoint)
        check_tampering(oracle)
        check_checkpoint(oracle, checkpoint)
        check_interruption(oracle)
        check_refusals(oracle)

        representative = Project(contract, "representative-c")
        representative.analyze()
        representative.run("evolve", representative.bundle)
        check_champion(representative, "wire_pins.c", "fdev_macc_outbit")
        check_replay(representative)
        print(f"Installed evolution: {contract.checks} checks passed.")
    finally:
        shutil.rmtree(root, onerror=lambda function, path, error: remove_readonly(function, path, error, root))


if __name__ == "__main__":
    main()
