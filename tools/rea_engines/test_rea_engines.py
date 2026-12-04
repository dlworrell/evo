"""Unit tests for the REA engine checks (run by .github/workflows/rea-engines.yml)."""

from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci_security"))

import osv  # noqa: E402
import rea_engines as re_  # noqa: E402
import seclists  # noqa: E402


class ManifestTests(unittest.TestCase):
    def test_repository_manifest_loads_and_matches_the_tree(self):
        manifest = re_.load_manifest()
        self.assertIn(manifest["mode"], re_.MODES)
        for engine in manifest["engines"]:
            with self.subTest(engine=engine["name"]):
                self.assertEqual(re_.problems(manifest, engine), [])

    def test_bad_mode_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "engines.toml"
            path.write_text('schema = "evo.rea-engines.v1"\nmode = "lenient"\n[[engines]]\nname = "x"\npath = "rea/third_party/x"\n')
            with self.assertRaises(re_.ManifestError):
                re_.load_manifest(path)

    def test_unvendored_engine_is_reported_not_planned(self):
        engine = {"name": "pwndbg", "path": "rea/third_party/does-not-exist", "upstream_record": "x"}
        self.assertIn("not vendored", re_.problems({}, engine)[0])
        manifest = {"mode": "report-only", "engines": [engine]}
        planned = re_.plan(manifest, "workflow_dispatch", "", "", "")
        self.assertEqual(json.loads(planned["engines"]), [])

    def test_undeclared_lockfile_is_a_problem(self):
        manifest = re_.load_manifest()
        engine = dict(re_.engine_by_name(manifest, "binwalk"))
        engine["lockfiles"] = [item for item in engine["lockfiles"] if item["path"] != "fuzzing/Cargo.lock"]
        self.assertTrue(any("fuzzing/Cargo.lock" in p for p in re_.problems(manifest, engine)))


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.manifest = re_.load_manifest()

    def test_main_and_fitment_always_run(self):
        for ref in ("main", "fitment"):
            self.assertEqual(re_.plan(self.manifest, "pull_request", ref, "a", "b")["run"], "true")

    def test_dev_daily_runs_only_for_relevant_paths(self):
        with mock.patch.object(re_, "changed_files", return_value=["src/core.c", "docs/x.md"]):
            self.assertEqual(re_.plan(self.manifest, "pull_request", "dev-daily", "a", "b")["run"], "false")
        with mock.patch.object(re_, "changed_files", return_value=["rea/third_party/binwalk/src/main.rs"]):
            self.assertEqual(re_.plan(self.manifest, "pull_request", "dev-daily", "a", "b")["run"], "true")
        with mock.patch.object(re_, "changed_files", return_value=None):
            self.assertEqual(re_.plan(self.manifest, "pull_request", "dev-daily", "a", "b")["run"], "true")

    def test_matrices_come_from_the_manifest(self):
        planned = re_.plan(self.manifest, "schedule", "", "", "")
        engines = {e["engine"] for e in json.loads(planned["engines"])}
        self.assertEqual(engines, {e["name"] for e in self.manifest["engines"] if re_.vendored(e)})
        codeql = {(c["engine"], c["language"]) for c in json.loads(planned["codeql"])}
        self.assertIn(("jadx-headless-mcp", "java-kotlin"), codeql)
        self.assertIn(("binwalk-afl"), {f["target"] for f in json.loads(planned["fuzz"])})


class ParserTests(unittest.TestCase):
    def test_cargo_counts_and_failures(self):
        output = textwrap.dedent("""\
            test a::b ... ok
            test src/binwalk.rs - binwalk::Binwalk::extract (line 537) ... FAILED
            test result: FAILED. 27 passed; 2 failed; 3 ignored; 0 measured; 0 filtered out; finished in 2.85s
            test result: ok. 5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.1s
            """)
        counts = re_.parse_cargo(output)
        self.assertEqual((counts["passed"], counts["failed"], counts["ignored"]), (32, 2, 3))
        self.assertEqual(counts["failures"], ["src/binwalk.rs - binwalk::Binwalk::extract (line 537)"])

    def test_junit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "j.xml"
            path.write_text('<testsuites><testsuite><testcase classname="t.a" name="ok"/>'
                            '<testcase classname="t.a" name="bad[1]"><failure message="x"/></testcase>'
                            '<testcase classname="t.b" name="skip"><skipped/></testcase></testsuite></testsuites>')
            counts = re_.parse_junit([path])
        self.assertEqual((counts["passed"], counts["failed"], counts["ignored"]), (1, 1, 1))
        self.assertEqual(counts["failures"], ["t.a::bad[1]"])

    def test_known_failure_patterns(self):
        engine = {"known_failures": [{"pattern": "tests.test_cli::test_*[[]*", "reason": "lfs"}]}
        self.assertEqual(re_.known_reason(engine, "tests.test_cli::test_skip_extension[zip]"), "lfs")
        self.assertIsNone(re_.known_reason(engine, "tests.test_cli::test_help"))

    def test_gradle_dependencies(self):
        text = textwrap.dedent("""\
            runtimeClasspath - Runtime classpath of source set 'main'.
            +--- io.github.skylot:jadx-core:1.5.6
            |    \\--- com.google.guava:guava:33.5.0-jre -> 33.6.0-jre
            \\--- org.slf4j:slf4j-api:2.0.18 (*)
            """)
        self.assertEqual(re_.parse_gradle_dependencies(text), [
            ("com.google.guava:guava", "33.6.0-jre"), ("io.github.skylot:jadx-core", "1.5.6"),
            ("org.slf4j:slf4j-api", "2.0.18")])

    def test_uv_lock_and_requirements(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / "uv.lock"
            lock.write_text(textwrap.dedent("""\
                version = 1
                [[package]]
                name = "attrs"
                version = "25.1.0"
                source = { registry = "https://pypi.org/simple" }
                [[package]]
                name = "unblob"
                version = "26.6.4"
                source = { editable = "." }
                """))
            self.assertEqual(re_.uv_packages(lock), [("attrs", "25.1.0")])
            req = Path(tmp) / "requirements.txt"
            req.write_text("mkdocs==1.6.1  # docs\nrequests[socks]==2.32.4; python_version>'3'\nloose>=1\n")
            self.assertEqual(re_.requirement_pins(req), [("mkdocs", "1.6.1"), ("requests", "2.32.4")])

    def test_npm_style_reports(self):
        run = re_.Run(1, False, 1.0, json.dumps({"metadata": {"vulnerabilities": {"high": 1, "critical": 0}},
                                                   "vulnerabilities": {"ws": {"severity": "high", "range": "<8"}}}))
        status, summary, details = re_.npm_style(run, "npm")
        self.assertEqual(status, re_.FINDING)
        self.assertEqual(details[0]["package"], "ws")
        status, _, _ = re_.npm_style(re_.Run(1, False, 1.0, "npm ERR! network"), "npm")
        self.assertEqual(status, re_.INDETERMINATE)


class HostileTests(unittest.TestCase):
    def test_classification(self):
        self.assertEqual(re_.classify(None, True, "", 0, 1024), "hang")
        self.assertEqual(re_.classify(101, False, "thread 'main' panicked at src/x.rs:1:1:", 10, 1024), "panic")
        self.assertEqual(re_.classify(0, False, "ok", 2048 * 1024, 1024), "unbounded memory")
        self.assertEqual(re_.classify(-11, False, "", 10, 1024), "crash (signal 11)")
        self.assertEqual(re_.classify(1, False, "Traceback (most recent call last):\nValueError: x", 10, 1024),
                         "unhandled exception")
        self.assertIsNone(re_.classify(1, False, "error: invalid input", 10, 1024))
        self.assertIsNone(re_.classify(0, False, "Traceback (most recent call last): logged", 10, 1024))

    def test_signature_groups_by_location(self):
        a = re_.signature("panic", "thread 'x' (1234) panicked at src/main.rs:277:13:\nboom")
        b = re_.signature("panic", "thread 'y' (9876) panicked at src/main.rs:277:13:\nboom")
        self.assertEqual(a, b)

    def test_missing_corpus_is_indeterminate(self):
        manifest = re_.load_manifest()
        engine = re_.engine_by_name(manifest, "binwalk")
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp)
            re_.write_result(results, re_.Result("binwalk", "build", re_.PASS, "built"))
            with mock.patch.dict(os.environ, {"SECLISTS_DIR": str(results / "empty")}), \
                    mock.patch("sys.stdout", new=io.StringIO()):
                result = re_.check_hostile(manifest, engine, results)
        self.assertEqual(result.status, re_.INDETERMINATE)
        self.assertIn("SecLists corpus unavailable", result.summary)

    def _pinned(self, tmp: str, body: bytes, digest: str, checks: list[str]) -> dict:
        pinned = {"source": {"commit": "c" * 40, "raw_base": seclists.ALLOWED_RAW_BASE},
                  "lists": [{"use": "x", "path": "Fuzzing/x.txt", "sha256": digest, "checks": checks}]}
        Path(tmp, "seclists.json").write_text(json.dumps(pinned))
        Path(tmp, "corpus", "Fuzzing").mkdir(parents=True)
        Path(tmp, "corpus", "Fuzzing", "x.txt").write_bytes(body)
        return {"seclists": "seclists.json", "seclists_check": "rea-engines"}

    def test_corpus_sampling(self):
        body = b"\n".join(f"line{i}".encode() for i in range(1000))
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._pinned(tmp, body, hashlib.sha256(body).hexdigest(), ["rea-engines"])
            with mock.patch.object(re_, "EVO", Path(tmp)), \
                    mock.patch.dict(os.environ, {"SECLISTS_DIR": str(Path(tmp, "corpus"))}):
                inputs = re_.corpus_inputs(manifest, 10)
        self.assertEqual(len(inputs), 11)
        self.assertTrue(inputs[0][2])
        self.assertEqual(inputs[1][1], b"line0")
        self.assertEqual(inputs[-1][1], b"line900")

    def test_tampered_or_untagged_corpus_is_refused(self):
        body = b"a\nb\n"
        for digest, checks in (("0" * 64, ["rea-engines"]), (hashlib.sha256(body).hexdigest(), ["other"])):
            with self.subTest(checks=checks), tempfile.TemporaryDirectory() as tmp:
                manifest = self._pinned(tmp, body, digest, checks)
                with mock.patch.object(re_, "EVO", Path(tmp)), \
                        mock.patch.dict(os.environ, {"SECLISTS_DIR": str(Path(tmp, "corpus"))}), \
                        self.assertRaises(seclists.CorpusError):
                    re_.corpus_inputs(manifest, 10)


class SeclistsTests(unittest.TestCase):
    def test_shared_manifest_tags_the_engine_lists(self):
        manifest = seclists.load_manifest()
        self.assertEqual(manifest.commit, "c4a05c45d5d2120bad53a2e9decdb860b0b516d3")
        tagged = [entry.use for entry in manifest.lists if "rea-engines" in entry.checks]
        self.assertEqual(len(tagged), 10)


class OsvTests(unittest.TestCase):
    def test_cvss3(self):
        self.assertEqual(osv.cvss3_base("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"), 9.8)
        self.assertEqual(osv.cvss3_base("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N"), 6.1)
        self.assertIsNone(osv.cvss3_base("CVSS:4.0/AV:N"))

    def test_rating_order(self):
        self.assertEqual(osv.rate({"database_specific": {"severity": "HIGH"}}), "high")
        self.assertEqual(osv.rate({"severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"}]}),
                         "critical")
        alias = {"GHSA-x": {"database_specific": {"severity": "MODERATE"}}}
        self.assertEqual(osv.rate({"aliases": ["GHSA-x"]}, transport=lambda url, body: alias["GHSA-x"]), "moderate")
        self.assertEqual(osv.rate({}, transport=lambda url, body: {}), "unrated")

    def test_query_maps_results_in_order(self):
        def transport(url, body):
            if url.endswith("/querybatch"):
                return {"results": [{"vulns": [{"id": "V-1"}]}, {}]}
            return {"id": url.rsplit("/", 1)[1]}
        records = osv.query([{"commit": "a"}, {"commit": "b"}], transport=transport)
        self.assertEqual(records, [[{"id": "V-1"}], []])

    def test_malformed_reply_raises(self):
        with self.assertRaises(osv.OsvError):
            osv.query([{"commit": "a"}], transport=lambda url, body: {"results": []})


class AggregateTests(unittest.TestCase):
    def test_missing_results_are_indeterminate_and_mode_controls_exit(self):
        manifest = re_.load_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            results, out = Path(tmp) / "r", Path(tmp) / "o"
            with mock.patch("sys.stdout", new=io.StringIO()):
                re_.write_result(results, re_.Result("binwalk", "build", re_.PASS, "built"))
                re_.write_result(results, re_.Result("binwalk", "test", re_.FINDING, "2 failed"))
            report = re_.aggregate(manifest, results, out)
            binwalk = next(e for e in report["engines"] if e["engine"] == "binwalk")
            by = {c["check"]: c["status"] for c in binwalk["checks"]}
            self.assertEqual(by["build"], re_.PASS)
            self.assertEqual(by["test"], re_.FINDING)
            self.assertEqual(by["audit"], re_.INDETERMINATE)
            self.assertEqual(report["status"], re_.FINDING)
            self.assertTrue((out / "report.json").is_file())
            argv = ["--results", str(results), "aggregate", "--out", str(out)]
            with mock.patch("sys.stdout", new=io.StringIO()):
                self.assertEqual(re_.main(argv), 0)  # report-only
                enforcing = dict(manifest, mode="enforce")
                with mock.patch.object(re_, "load_manifest", return_value=enforcing):
                    self.assertEqual(re_.main(argv), 1)

    def test_skipped_run_reports_success(self):
        manifest = re_.load_manifest()
        with tempfile.TemporaryDirectory() as tmp:
            report = re_.aggregate(manifest, Path(tmp), Path(tmp) / "o", "nothing relevant changed")
        self.assertEqual(report["status"], "skipped")

    def test_issue_bodies(self):
        report = {"engines": [{"engine": "binwalk", "path": "rea/third_party/binwalk", "commit": "4fdab3d4" * 5,
                               "repository": "r", "checks": [{"check": "hostile", "status": re_.FINDING,
                                                              "summary": "1 panic", "items": [{"kind": "panic"}]}]},
                              {"engine": "unblob", "checks": [{"check": "build", "status": re_.PASS}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(re_.issue_bodies(report, Path(tmp), "https://run"), 1)
            body = Path(tmp, "binwalk.md").read_text()
        self.assertTrue(body.startswith("# REA engine findings: binwalk at 4fdab3d44fda"))


if __name__ == "__main__":
    unittest.main()
