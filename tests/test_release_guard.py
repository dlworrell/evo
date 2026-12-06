"""Release guard decisions (scripts/release_guard.py; fitment #144)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts import release_guard as guard

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/release-publish.yml"


def run(name, status="completed", conclusion="success"):
    return {"name": name, "status": status, "conclusion": conclusion}


class VersionTests(unittest.TestCase):
    def test_valid_versions(self):
        for version in ("0.1.0", "10.20.30", "1.0.0-rc.1", "1.0.0-beta", "2.0.0-0.3.7"):
            with self.subTest(version=version):
                self.assertTrue(guard.valid_version(version))

    def test_invalid_versions(self):
        for version in ("v0.1.0", "0.1", "0.1.0.0", "0.1.0-", "0.1.0+build", "0.1.0-rc 1",
                        "0.1.0\n", "", "01.0.0x", "0.1.0-rc_1"):
            with self.subTest(version=version):
                self.assertFalse(guard.valid_version(version))

    def test_cli_exit_codes(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(guard.main(["version", "0.1.0"]), 0)
            self.assertEqual(guard.main(["version", "v0.1.0"]), 1)


class JobNameTests(unittest.TestCase):
    def test_workflow_job_names_are_the_ones_excluded(self):
        # The release must never wait on its own jobs' check runs.
        self.assertEqual(guard.job_names(WORKFLOW.read_text(encoding="utf-8")),
                         {"Verify main", "Publish (parks for owner approval)"})

    def test_step_names_and_other_sections_are_ignored(self):
        text = ("name: Release\non:\n  workflow_dispatch:\njobs:\n  a:\n    name: 'Job A'\n"
                "    steps:\n      - name: Step\n  b:\n    name: Job B\nenv:\n    name: not a job\n")
        self.assertEqual(guard.job_names(text), {"Job A", "Job B"})


class EvaluateTests(unittest.TestCase):
    OWN = {"Verify main", "Publish (parks for owner approval)"}

    def test_all_passing_including_neutral_and_skipped(self):
        passed, problems, considered = guard.evaluate(
            [run("ci"), run("docs", conclusion="neutral"), run("macos", conclusion="skipped"),
             run("Verify main", status="in_progress", conclusion=None)], self.OWN)
        self.assertEqual((passed, problems, considered), (True, [], 3))

    def test_pending_failed_and_cancelled_runs_refuse(self):
        for bad in (run("ci", status="in_progress", conclusion=None), run("ci", status="queued", conclusion=None),
                    run("ci", conclusion="failure"), run("ci", conclusion="cancelled"),
                    run("ci", conclusion="timed_out"), run("ci", conclusion="action_required")):
            with self.subTest(run=bad):
                passed, problems, _ = guard.evaluate([run("docs"), bad], self.OWN)
                self.assertFalse(passed)
                self.assertEqual(len(problems), 1)

    def test_empty_or_only_own_runs_refuse(self):
        for runs in ([], [run("Verify main"), run("Publish (parks for owner approval)")]):
            with self.subTest(runs=runs):
                passed, problems, considered = guard.evaluate(runs, self.OWN)
                self.assertEqual((passed, considered), (False, 0))
                self.assertIn("no check has run", problems[0])

    def test_cli_reads_json_lines(self):
        lines = "\n".join(json.dumps(r) for r in (run("ci"), run("Verify main", "in_progress", None))) + "\n"
        for stdin, expected in ((lines, 0), (lines + json.dumps(run("x", conclusion="failure")) + "\n", 1), ("", 1)):
            with self.subTest(expected=expected), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                import sys
                saved, sys.stdin = sys.stdin, io.StringIO(stdin)
                try:
                    self.assertEqual(guard.main(["checks", "--workflow", str(WORKFLOW)]), expected)
                finally:
                    sys.stdin = saved

    def test_cli_refuses_a_workflow_without_jobs(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "w.yml"
            path.write_text("name: x\non: push\n", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(guard.main(["checks", "--workflow", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
