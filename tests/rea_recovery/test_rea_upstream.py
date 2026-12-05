"""Upstream REA record for the rea/ scope (tools/rea_recovery/rea_upstream.py).

U1 record writes UPSTREAM.json with commit, tree digest, license files and submodules not ingested;
U2 check passes when rea/ matches the recorded tree;
U3 an unrecorded edit, added or removed file fails the check;
U4 the same edit passes once LOCAL-CHANGES.md records a local change;
U5 executable bits are part of the digest;
U6 record refuses a tree that does not match the checkout, and a dirty checkout;
U7 a malformed UPSTREAM.json is refused (exit 2);
U8 EVO-owned ci/ and docs/engineering/ are outside the digest, and record refuses upstream files there;
U9 a vendored submodule is recorded with its own digest, LFS files left out, and edits inside it fail check;
   a checkout at the wrong commit is refused;
U10 UPSTREAM.json is written the way REA's oxfmt formats JSON (scalar arrays inline when the line fits
    in 80 columns, counting a trailing comma), and still parses to the same data.
U11 an engine that is not a REA submodule is vendored with --copy and recorded under vendored_engines:
    its pin must be named in a REA file, excluded files are listed with their size, link targets are
    kept, check verifies its digest, and record keeps the entry; copying over REA's own files is refused;
U12 an engine's own submodule is recorded against the parent's gitlink and checked on its own.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "rea_recovery"))
import rea_upstream as ru  # noqa: E402

NOW = dt.datetime(2026, 11, 7, 4, 0, tzinfo=dt.timezone.utc)
LOCAL_TEMPLATE = """# REA local changes

| Commit | Paths | Reason | Upstream status |
| --- | --- | --- | --- |
{rows}
| Path | Date | Reason | Last upstream commit taken |
| --- | --- | --- | --- |
"""


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout


class ReaUpstreamTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.up = self.root / "upstream"
        (self.up / "src").mkdir(parents=True)
        (self.up / "LICENSE").write_text("MIT\n")
        (self.up / "licenses").mkdir()
        (self.up / "licenses" / "Apache-2.0.txt").write_text("apache\n")
        (self.up / "src" / "a.ts").write_text("export const a = 1;\n")
        tool = self.up / "run.sh"
        tool.write_text("#!/bin/sh\n")
        tool.chmod(0o755)
        sh(self.up, "init", "--quiet", "-b", "main")
        sh(self.up, "config", "user.email", "t@example.invalid")
        sh(self.up, "config", "user.name", "Test")
        sh(self.up, "add", ".")
        sh(self.up, "commit", "--quiet", "-m", "one")
        # A submodule pointer, as upstream REA has for third_party projects.
        sh(self.up, "update-index", "--add", "--cacheinfo", f"160000,{'c' * 40},third_party/dep")
        (self.up / "third_party" / "dep").mkdir(parents=True)  # an uninitialised submodule, as in a plain clone
        (self.up / ".gitmodules").write_text(
            '[submodule "third_party/dep"]\n\tpath = third_party/dep\n\turl = https://example.invalid/dep.git\n')
        sh(self.up, "add", ".gitmodules")
        sh(self.up, "commit", "--quiet", "-m", "dep")
        self.evo = self.root / "evo"
        self.evo.mkdir()
        sh(self.evo, "init", "--quiet", "-b", "main")
        self.rea = self.evo / "rea"
        self.rea.mkdir()
        archive = subprocess.run(["git", "-C", str(self.up), "archive", "HEAD"], check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(self.rea)], input=archive, check=True)
        shutil.rmtree(self.rea / "third_party", ignore_errors=True)
        (self.rea / "LOCAL-CHANGES.md").write_text(LOCAL_TEMPLATE.format(rows=""))

    def track(self) -> None:
        sh(self.evo, "add", "-A")

    def test_u1_record(self) -> None:
        data = ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        on_disk = json.loads((self.rea / "UPSTREAM.json").read_text())
        self.assertEqual(on_disk, data)
        self.assertEqual(data["commit"], sh(self.up, "rev-parse", "HEAD").strip())
        self.assertEqual(data["file_count"], 5)  # LICENSE, licenses/…, src/a.ts, run.sh, .gitmodules
        self.assertEqual(data["license_files"], ["LICENSE", "licenses/Apache-2.0.txt"])
        self.assertEqual(data["submodules_not_ingested"],
                         [{"path": "third_party/dep", "commit": "c" * 40, "url": "https://example.invalid/dep.git"}])

    def test_u2_check_matches(self) -> None:
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        self.track()
        self.assertEqual(ru.check(self.rea)[0], True)
        self.assertEqual(ru.main(["check", "--rea", str(self.rea)]), 0)

    def test_u3_unrecorded_changes_fail(self) -> None:
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        self.track()
        sh(self.evo, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet", "-m", "base")
        for change in ("edit", "add", "remove"):
            with self.subTest(change=change):
                if change == "edit":
                    (self.rea / "src" / "a.ts").write_text("export const a = 2;\n")
                elif change == "add":
                    (self.rea / "src" / "b.ts").write_text("x\n")
                else:
                    (self.rea / "LICENSE").unlink()
                self.track()
                ok, message = ru.check(self.rea)
                self.assertFalse(ok)
                self.assertIn("records no local change", message)
                sh(self.evo, "reset", "--quiet", "--hard")
                sh(self.evo, "clean", "--quiet", "-fd")
                self.assertTrue(ru.check(self.rea)[0])

    def test_u4_recorded_local_change_passes(self) -> None:
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        (self.rea / "src" / "a.ts").write_text("export const a = 2;\n")
        (self.rea / "LOCAL-CHANGES.md").write_text(LOCAL_TEMPLATE.format(
            rows="| abc1234 | src/a.ts | fix off-by-one | not offered |"))
        self.track()
        ok, message = ru.check(self.rea)
        self.assertTrue(ok)
        self.assertIn("1 local change", message)

    def test_u5_mode_is_digested(self) -> None:
        files = ["run.sh"]
        before = ru.tree_digest(self.rea, files)
        (self.rea / "run.sh").chmod(0o644)
        self.assertNotEqual(ru.tree_digest(self.rea, files), before)

    def test_u6_record_refusals(self) -> None:
        (self.rea / "src" / "a.ts").write_text("changed\n")
        with self.assertRaises(ru.UpstreamError):
            ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        (self.up / "LICENSE").write_text("dirty\n")
        with self.assertRaises(ru.UpstreamError):
            ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)

    def test_u7_malformed_record(self) -> None:
        (self.rea / "UPSTREAM.json").write_text(json.dumps({"schema": "other"}))
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            self.assertEqual(ru.main(["check", "--rea", str(self.rea)]), 2)
        self.assertIn("is not a evo.rea-upstream.v1 record", err.getvalue())

    def test_u8_evo_owned_paths(self) -> None:
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)
        (self.rea / "ci").mkdir()
        (self.rea / "ci" / "check.sh").write_text("#!/bin/sh\n")
        (self.rea / "docs" / "engineering").mkdir(parents=True)
        (self.rea / "docs" / "engineering" / "SECURE-C-CXX.md").write_text("profile\n")
        self.track()
        self.assertTrue(ru.check(self.rea)[0])
        (self.up / "ci").mkdir()
        (self.up / "ci" / "upstream.sh").write_text("x\n")
        sh(self.up, "add", ".")
        sh(self.up, "commit", "--quiet", "-m", "ci")
        with self.assertRaisesRegex(ru.UpstreamError, "EVO-owned paths"):
            ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)

    def make_sub(self) -> tuple[Path, str]:
        sub = self.root / "dep-src"
        (sub / "ci").mkdir(parents=True)
        (sub / "ci" / "build.sh").write_text("make\n")  # a submodule's ci/ is its own, not EVO's
        (sub / "LICENSE").write_text("Apache\n")
        (sub / ".gitattributes").write_text("fixtures/** filter=lfs diff=lfs merge=lfs -text\n")
        (sub / "fixtures").mkdir()
        (sub / "fixtures" / "big.bin").write_text("version https://git-lfs.github.com/spec/v1\n")
        (sub / "AGENTS.md").write_text("agents\n")
        (sub / "CLAUDE.md").symlink_to("AGENTS.md")
        sh(sub, "init", "--quiet", "-b", "main")
        sh(sub, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "-c", "filter.lfs.clean=cat",
           "-c", "filter.lfs.smudge=cat", "add", ".")
        sh(sub, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet", "-m", "dep")
        head = sh(sub, "rev-parse", "HEAD").strip()
        sh(self.up, "update-index", "--cacheinfo", f"160000,{head},third_party/dep")
        sh(self.up, "commit", "--quiet", "-m", "bump dep")
        target = self.rea / "third_party" / "dep"
        archive = subprocess.run(["git", "-C", str(sub), "archive", "HEAD"], check=True, capture_output=True).stdout
        target.mkdir(parents=True)
        subprocess.run(["tar", "-x", "-C", str(target)], input=archive, check=True)
        (target / "fixtures" / "big.bin").unlink()
        (target / "CLAUDE.md").unlink()
        return sub, head

    def test_u9_vendored_submodule(self) -> None:
        sub, head = self.make_sub()
        data = ru.record(self.up, "https://example.invalid/rea", self.rea, NOW, {"third_party/dep": sub})
        self.assertEqual(data["submodules_not_ingested"], [])
        entry = data["vendored_submodules"][0]
        self.assertEqual((entry["path"], entry["commit"], entry["repository"]),
                         ("third_party/dep", head, "https://example.invalid/dep.git"))
        self.assertEqual(entry["file_count"], 4)  # .gitattributes, AGENTS.md, LICENSE, ci/build.sh
        self.assertEqual(entry["symlinks_not_ingested"], ["CLAUDE.md"])
        self.assertEqual(entry["license_files"], ["LICENSE"])
        self.assertEqual(entry["lfs_files_not_ingested"]["count"], 1)
        # #202: the record says how to get the objects for a vendored (non-clone) tree.
        lfs = entry["lfs_files_not_ingested"]
        self.assertEqual(lfs["top_paths"], ["fixtures/big.bin"])
        self.assertNotIn("top_directories", lfs)
        self.assertIn(f"clone https://example.invalid/dep.git at {head}, run git lfs pull", lfs["reason"])
        self.assertIn("into rea/third_party/dep.", lfs["reason"])
        self.assertEqual(data["file_count"], 5)
        self.track()
        ok, message = ru.check(self.rea)
        self.assertTrue(ok, message)
        self.assertIn("1 vendored submodule", message)
        (self.rea / "third_party" / "dep" / "ci" / "build.sh").write_text("changed\n")
        self.track()
        ok, message = ru.check(self.rea)
        self.assertFalse(ok)
        self.assertIn("third_party/dep", message)
        (self.rea / "third_party" / "dep" / "ci" / "build.sh").write_text("make\n")
        sh(sub, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet",
           "--allow-empty", "-m", "newer")
        with self.assertRaisesRegex(ru.UpstreamError, "pins third_party/dep"):
            ru.record(self.up, "https://example.invalid/rea", self.rea, NOW, {"third_party/dep": sub})

    def test_u10_oxfmt_compatible_json(self) -> None:
        exact = "x" * 69  # '  "k": ["' + 69 + '"]' is 80 columns as the last key, 81 with a comma
        data = {"a": ["LICENSE", "NOTICE"], "k": [exact]}
        text = ru.dumps(data)
        self.assertEqual(text, '{\n  "a": ["LICENSE", "NOTICE"],\n  "k": ["' + exact + '"]\n}')
        self.assertEqual(max(len(line) for line in text.splitlines()), 80)
        wrapped = ru.dumps({"k": [exact], "z": 1})
        self.assertIn('  "k": [\n    "' + exact + '"\n  ],', wrapped)
        nested = {"list": [{"path": "p", "files": []}], "empty": {}}
        self.assertEqual(json.loads(ru.dumps(nested)), nested)
        self.assertIn('"files": []', ru.dumps(nested))

    def make_engine(self, name: str, extra: dict[str, str] | None = None) -> tuple[Path, str]:
        src = self.root / f"{name}-src"
        (src / "assets").mkdir(parents=True)
        (src / "LICENSE.md").write_text("MIT\n")
        (src / "main.py").write_text("print('engine')\n")
        (src / "assets" / "demo.mp4").write_bytes(b"\0" * 1000)
        (src / "examples").mkdir()
        (src / "examples" / "a.bin").write_bytes(b"\0" * 24)
        (src / "examples" / "a.c").write_text("int main(void) { return 0; }\n")
        (src / "alias.py").symlink_to("main.py")
        for rel, text in (extra or {}).items():
            (src / rel).parent.mkdir(parents=True, exist_ok=True)
            (src / rel).write_text(text)
        sh(src, "init", "--quiet", "-b", "main")
        sh(src, "remote", "add", "origin", f"https://example.invalid/{name}.git")
        sh(src, "add", ".")
        sh(src, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet", "-m", name)
        return src, sh(src, "rev-parse", "HEAD").strip()

    def pin(self, rel: str, text: str) -> None:
        """A REA file naming an engine's release, in upstream and in rea/ alike, then re-recorded."""
        for root in (self.up, self.rea):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        sh(self.up, "add", ".")
        sh(self.up, "commit", "--quiet", "-m", "pin")
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)

    def test_u11_vendored_engine(self) -> None:
        eng, head = self.make_engine("eng")
        self.pin("third_party/eng/README.md", f"Bring-your-own eng 1.2.3, commit `{head}`.\n")
        with self.assertRaisesRegex(ru.UpstreamError, "does not name release 9.9"):
            ru.engine_record(eng, "third_party/eng/eng", self.rea, "third_party/eng/README.md", "9.9")
        with self.assertRaisesRegex(ru.UpstreamError, "does not name commit"):
            ru.engine_record(eng, "third_party/eng/eng", self.rea, "LICENSE", "1.2.3")
        with self.assertRaisesRegex(ru.UpstreamError, "not a recorded engine"):
            ru.engine_record(eng, "third_party/eng", self.rea, "third_party/eng/README.md", "1.2.3", copy=True)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(ru.main(["engine", str(eng), "--path", "third_party/eng/eng", "--release", "1.2.3",
                                      "--pin-source", "third_party/eng/README.md", "--exclude", "assets",
                                      "--exclude", "examples/*.bin", "--exclude-reason", "demo media",
                                      "--copy", "--rea", str(self.rea)]), 0)
        self.assertIn("3 files, 2 excluded", out.getvalue())
        data = ru.load(self.rea)
        entry = data["vendored_engines"][0]
        self.assertEqual((entry["path"], entry["release"], entry["commit"], entry["repository"]),
                         ("third_party/eng/eng", "1.2.3", head, "https://example.invalid/eng.git"))
        self.assertEqual(entry["pin_source"], "third_party/eng/README.md")
        self.assertEqual(entry["license_files"], ["LICENSE.md"])
        self.assertEqual(entry["symlinks_not_ingested"], {"alias.py": "main.py"})
        self.assertEqual((entry["excluded"]["count"], entry["excluded"]["bytes"]), (2, 1024))
        self.assertEqual(entry["excluded"]["patterns"], ["assets", "examples/*.bin"])
        self.assertIn(f"Deliberately excluded: demo media. To get them, clone https://example.invalid/eng.git at {head}",
                      entry["excluded"]["reason"])
        self.assertFalse((self.rea / "third_party/eng/eng/assets").exists())
        self.assertTrue((self.rea / "third_party/eng/README.md").is_file())  # REA's own file is untouched
        self.track()
        ok, message = ru.check(self.rea)
        self.assertTrue(ok, message)
        self.assertIn("1 vendored engine", message)
        ru.record(self.up, "https://example.invalid/rea", self.rea, NOW)  # a REA re-record keeps engines
        self.assertEqual(ru.load(self.rea)["vendored_engines"], [entry])
        (self.rea / "third_party/eng/eng/main.py").write_text("changed\n")
        self.track()
        ok, message = ru.check(self.rea)
        self.assertFalse(ok)
        self.assertIn("third_party/eng/eng", message)

    def test_u12_engine_submodule(self) -> None:
        child, child_head = self.make_engine("child")
        parent, head = self.make_engine("parent")
        sh(parent, "update-index", "--add", "--cacheinfo", f"160000,{child_head},third_party/child")
        (parent / "third_party" / "child").mkdir(parents=True)  # uninitialised, as in a plain clone
        (parent / ".gitmodules").write_text(
            '[submodule "c"]\n\tpath = third_party/child\n\turl = https://example.invalid/child.git\n')
        sh(parent, "add", ".gitmodules")
        sh(parent, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet", "-m", "sub")
        head = sh(parent, "rev-parse", "HEAD").strip()
        self.pin("third_party/p/README.md", f"parent {head}\n")
        entry = ru.engine_record(parent, "third_party/p/parent", self.rea, "third_party/p/README.md", copy=True)
        self.assertNotIn("release", entry)
        self.assertEqual(entry["submodules"], [{"path": "third_party/child", "commit": child_head,
                                                "url": "https://example.invalid/child.git", "vendored": False}])
        with self.assertRaisesRegex(ru.UpstreamError, "not a submodule of the engine"):
            ru.engine_record(child, "third_party/p/parent/third_party/other", self.rea, "gitlink:third_party/p/parent")
        sh(child, "-c", "user.email=t@example.invalid", "-c", "user.name=Test", "commit", "--quiet",
           "--allow-empty", "-m", "newer")
        with self.assertRaisesRegex(ru.UpstreamError, "pins third_party/child"):
            ru.engine_record(child, "third_party/p/parent/third_party/child", self.rea, "gitlink:third_party/p/parent")
        sh(child, "reset", "--quiet", "--hard", child_head)
        ru.engine_record(child, "third_party/p/parent/third_party/child", self.rea, "gitlink:third_party/p/parent",
                         copy=True)
        data = ru.load(self.rea)
        self.assertTrue(data["vendored_engines"][0]["submodules"][0]["vendored"])
        self.track()
        ok, message = ru.check(self.rea)
        self.assertTrue(ok, message)
        self.assertIn("2 vendored engine", message)
        (self.rea / "third_party/p/parent/third_party/child/main.py").write_text("changed\n")
        self.track()
        ok, message = ru.check(self.rea)
        self.assertFalse(ok)
        self.assertIn("third_party/p/parent/third_party/child", message)
        self.assertNotIn("third_party/p/parent,", message)


if __name__ == "__main__":
    unittest.main()
