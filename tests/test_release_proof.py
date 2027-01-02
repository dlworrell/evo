#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
# SPDX-License-Identifier: Apache-2.0
"""The retained 1.0 proof is intact, real and reproduced (roadmap, 1.0 gate; issue #69)."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT / "docs/engineering/release-proof"
PROJECT = ROOT / "tests/fixtures/representative-c"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(folder: Path) -> dict[str, str]:
    lines = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    return {name: recorded for recorded, name in (line.split("  ", 1) for line in lines)}


def evidence(folder: Path) -> dict:
    return json.loads((folder / "evidence.json").read_text(encoding="utf-8"))


class ReleaseProof(unittest.TestCase):
    def test_bundle_is_complete_and_unchanged(self):
        bundle = PROOF / "evolve"
        present = {path.relative_to(bundle).as_posix(): digest(path) for path in bundle.rglob("*")
                   if path.is_file() and path.name != "SHA256SUMS"}
        self.assertEqual(present, seal(bundle))

    def test_patch_changes_only_the_real_project(self):
        snapshot = PROOF / "evolve/baseline/snapshot"
        names = sorted(path.name for path in snapshot.iterdir())
        self.assertEqual({name: digest(snapshot / name) for name in names},
                         {name: digest(PROJECT / name) for name in names})
        with tempfile.TemporaryDirectory() as folder:
            patched = Path(folder) / "project"
            shutil.copytree(snapshot, patched)
            subprocess.run(["git", "apply", str(PROOF / "evolve/champion/candidate.patch")], cwd=patched, check=True)
            changed = [name for name in names if digest(patched / name) != digest(snapshot / name)]
            self.assertEqual(changed, ["wire_pins.c"])
            before, after = (snapshot / changed[0]).read_bytes(), (patched / changed[0]).read_bytes()
            for change in evidence(PROOF / "evolve")["changes"]:
                self.assertEqual(before[change["before_start"]:change["before_end"]], b"const int map")
                self.assertEqual(after[change["after_start"]:change["after_end"]], b"static const int map")

    def test_result_is_measured_and_reproduced(self):
        evolved, replayed = evidence(PROOF / "evolve"), evidence(PROOF / "replay")
        self.assertEqual((evolved["decision"], replayed["decision"]), ("champion", "reproduced"))
        self.assertEqual([provider["identity"] for provider in evolved["providers"]], [
            f"catalyst.evo.provider.{name}.v1"
            for name in ("clang-analysis", "clang-ast", "linux-bwrap", "local-evaluation")])
        for run in (evolved, replayed):
            measured, test = run["measurement"], run["measurement"]["sign_test"]
            self.assertLess(measured["champion_median_ns"], measured["baseline_median_ns"])
            self.assertLessEqual(test["tail_outcomes"] * test["accepted_risk_denominator"], test["total_outcomes"])
            self.assertTrue(run["limitations"])
            self.assertFalse(run["universal_improvement_claim"] or run["globally_optimal_claim"])
        # The replay names the bundle it replayed, and built the same candidate.
        self.assertIn(digest(PROOF / "evolve/SHA256SUMS"), (PROOF / "replay/evidence.json").read_text())
        first, second = seal(PROOF / "evolve"), seal(PROOF / "replay")
        for name in ("champion/candidate.patch", "champion/candidate.json", "champion/recipe.json", "search/search.json"):
            self.assertEqual(first[name], second[name], name)
        for name in ("evidence.json", "report.md", "summary.json"):
            self.assertEqual(digest(PROOF / "replay" / name), second[name], name)


if __name__ == "__main__":
    unittest.main()
