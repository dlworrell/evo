"""Upstream REA release tracking for the rea/ scope (tools/rea_recovery/rea_release_watch.py).

Offline: every upstream is a local git repository reached through file:// URLs.

W1 tags: ls-remote parsing (peeled tags win), only rea-agents-MAJOR.MINOR.PATCH counts, numeric
   ordering (6.10.1 > 6.9.0), pre-release and build-metadata tags are not stable;
W2 decision: no change, newer minor, MAJOR bump, re-pin to the tag of the pinned version, pin ahead;
W3 submodule moves at a tag against UPSTREAM.json (changed, unchanged, added, removed, not ingested);
W4 LOCAL-CHANGES rows: bare names share the first path's folder, divergences, dropping retired rows;
W5 three-way results per file: retired, applies, clean merge, conflict (overlap, lockfile, removal,
   both added, binary, both moved the mode);
W6 row status from file results: shared files, stale rows, divergences kept, folder rows;
W7 end to end: re-ingest at a newer tag re-applies a fix, retires one upstream took, keeps a
   divergence, moves a vendored submodule, re-records UPSTREAM.json and drops the retired row;
W8 a conflicting row blocks: exit 3, rea/ untouched, the report names the row and reason;
W9 status reads tags from a remote and flags a MAJOR release in the title and report;
W10 one verified commit: size limit, new executable files and mode changes are refused;
W11 engines EVO vendors itself (UPSTREAM.json vendored_engines) are carried over unchanged, with their rows.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "rea_recovery"))
import rea_release_watch as rw  # noqa: E402
import rea_upstream as ru  # noqa: E402

NOW = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
A, B, C, D = "a" * 40, "b" * 40, "c" * 40, "d" * 40


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout


def init_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    sh(path, "init", "--quiet", "-b", "main")
    sh(path, "config", "user.email", "t@example.invalid")
    sh(path, "config", "user.name", "Test")
    sh(path, "config", "uploadpack.allowAnySHA1InWant", "true")


def commit_all(path: Path, message: str) -> str:
    sh(path, "add", "-A")
    sh(path, "commit", "--quiet", "-m", message)
    return sh(path, "rev-parse", "HEAD").strip()


def write(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)


class TagTests(unittest.TestCase):
    def test_w1_tags(self) -> None:
        text = "\n".join([
            f"{A}\trefs/tags/rea-agents-6.9.0",
            f"{B}\trefs/tags/rea-agents-6.10.1",
            f"{C}\trefs/tags/rea-agents-7.0.0",
            f"{D}\trefs/tags/rea-agents-7.0.0^{{}}",  # annotated: the peeled commit wins
            f"{A}\trefs/tags/rea-agents-7.1.0-rc.1",
            f"{A}\trefs/tags/rea-agents-7.0.1+build.5",
            f"{A}\trefs/tags/rea-release-attempt/{C}",
            f"{A}\trefs/tags/rea-0.2.1",
            f"{A}\trefs/tags/experiment/atomic-codemode-wait-runtime-20261016",
            f"{A}\trefs/tags/rea-agents-07.0.0",
            f"{A}\trefs/heads/main",
        ])
        tags = rw.parse_ls_remote(text)
        self.assertEqual(tags["rea-agents-7.0.0"], D)
        found = rw.releases(tags)
        self.assertEqual([r.tag for r in found], ["rea-agents-6.9.0", "rea-agents-6.10.1", "rea-agents-7.0.0",
                                                  "rea-agents-7.0.1+build.5", "rea-agents-7.1.0-rc.1"])
        self.assertFalse(next(r for r in found if r.tag.endswith("rc.1")).stable)
        self.assertFalse(next(r for r in found if "+build" in r.tag).stable)
        latest = rw.latest_stable(found)
        self.assertEqual((latest.tag, latest.commit, latest.name), ("rea-agents-7.0.0", D, "7.0.0"))
        self.assertIsNone(rw.latest_stable([r for r in found if not r.stable]))
        with self.assertRaises(rw.WatchError):
            rw.parse_version("7.0.0-rc.1")


class DecisionTests(unittest.TestCase):
    def releases(self, *pairs: tuple[str, str]) -> list[rw.Release]:
        return rw.releases({f"rea-agents-{v}": c for v, c in pairs})

    def test_w2_no_change(self) -> None:
        out = rw.decide(B, (6, 10, 1), self.releases(("6.9.0", A), ("6.10.1", B)))
        self.assertEqual((out["action"], out["major"], out["pinned_tag"]), ("none", False, "rea-agents-6.10.1"))

    def test_w2_newer_minor(self) -> None:
        out = rw.decide(A, (6, 9, 0), self.releases(("6.9.0", A), ("6.10.1", B)))
        self.assertEqual((out["action"], out["major"], out["latest_tag"]), ("update", False, "rea-agents-6.10.1"))

    def test_w2_major(self) -> None:
        out = rw.decide(D, (6, 8, 0), self.releases(("6.8.0", A), ("6.10.1", B), ("7.0.0", C)))
        self.assertEqual((out["action"], out["major"], out["latest_version"]), ("update", True, "7.0.0"))
        self.assertIsNone(out["pinned_tag"])
        self.assertTrue(rw.title(out, "pr").startswith("MAJOR: REA 7.0.0"))
        self.assertTrue(rw.title(out, "issue").startswith("MAJOR: REA 7.0.0"))

    def test_w2_repin_and_ahead(self) -> None:
        out = rw.decide(D, (6, 10, 1), self.releases(("6.10.1", B)))
        self.assertEqual(out["action"], "repin")
        out = rw.decide(D, (7, 0, 0), self.releases(("6.10.1", B)))
        self.assertEqual(out["action"], "ahead")
        self.assertEqual(rw.decide(D, (7, 0, 0), [])["action"], "none")


class SubmoduleTests(unittest.TestCase):
    def test_w3_moves(self) -> None:
        record = {"vendored_submodules": [{"path": "third_party/a", "commit": A, "repository": "u/a"},
                                          {"path": "third_party/b", "commit": B, "repository": "u/b"},
                                          {"path": "third_party/gone", "commit": C, "repository": "u/g"}],
                  "submodules_not_ingested": [{"path": "third_party/skip", "commit": A, "url": "u/s"}]}
        links = [{"path": "third_party/a", "commit": A, "url": "u/a"},
                 {"path": "third_party/b", "commit": D, "url": "u/b"},
                 {"path": "third_party/new", "commit": D, "url": "u/n"},
                 {"path": "third_party/skip", "commit": B, "url": "u/s"}]
        out = {c["path"]: c for c in rw.submodule_changes(record, links)}
        self.assertEqual(out["third_party/a"]["status"], "unchanged")
        self.assertEqual((out["third_party/b"]["status"], out["third_party/b"]["to"]), ("changed", D))
        self.assertEqual(out["third_party/new"]["status"], "added")
        self.assertTrue(out["third_party/new"]["vendored"])
        self.assertEqual(out["third_party/gone"]["status"], "removed")
        self.assertFalse(out["third_party/skip"]["vendored"])


LOCAL = """# REA local changes

## Local fixes

| Commit           | Paths                                             | Reason        | Upstream status |
| ---------------- | ------------------------------------------------- | ------------- | --------------- |
| 1111111          | src/a.ts                                          | race fix      | Not offered yet |
| 2222222, 3333333 | third_party/dep/pkg/package.json, package-lock.json | dep bump      | Not offered yet |
| 4444444          | `src/b.ts`, src/c.ts                              | retired soon  | Not offered yet |

## Divergences

| Path            | Date       | Reason  | Last upstream commit taken |
| --------------- | ---------- | ------- | -------------------------- |
| tests/old/x.cfg | 2026-12-03 | removed | the pin                    |
"""


class RowTests(unittest.TestCase):
    def test_w4_rows(self) -> None:
        rows = rw.parse_local_changes(LOCAL)
        self.assertEqual([r.kind for r in rows], ["fix", "fix", "fix", "divergence"])
        self.assertEqual(rows[1].paths, ["third_party/dep/pkg/package.json", "third_party/dep/pkg/package-lock.json"])
        self.assertEqual(rows[2].paths, ["src/b.ts", "src/c.ts"])
        self.assertEqual(rows[3].paths, ["tests/old/x.cfg"])
        self.assertEqual(rows[0].key, "1111111")
        dropped = rw.drop_rows(LOCAL, [rows[2]])
        self.assertNotIn("4444444", dropped)
        self.assertIn("1111111", dropped)
        self.assertEqual(len(rw.parse_local_changes(dropped)), 3)


def side(text: str | None, executable: bool = False) -> rw.Side:
    return rw.Side(None if text is None else text.encode(), executable)


class MergeTests(unittest.TestCase):
    BASE = "one\ntwo\nthree\nfour\nfive\nsix\nseven\n"

    def test_w5_retired_and_applies(self) -> None:
        ours = self.BASE.replace("two", "TWO")
        self.assertEqual(rw.merge_file("f", side(self.BASE), side(ours), side(ours)).outcome, "retired")
        out = rw.merge_file("f", side(self.BASE), side(ours), side(self.BASE))
        self.assertEqual((out.outcome, out.result.data), ("applies", ours.encode()))

    def test_w5_clean_merge_and_merge_equal_to_upstream(self) -> None:
        ours = self.BASE.replace("two", "TWO")
        theirs = self.BASE.replace("six", "SIX")
        out = rw.merge_file("f", side(self.BASE), side(ours), side(theirs))
        self.assertEqual((out.outcome, out.result.data), ("applies", self.BASE.replace("two", "TWO")
                                                          .replace("six", "SIX").encode()))
        both = ours.replace("six", "SIX")
        self.assertEqual(rw.merge_file("f", side(self.BASE), side(ours), side(both)).outcome, "retired")

    def test_w5_conflicts(self) -> None:
        ours = self.BASE.replace("two", "TWO")
        cases = {
            "overlap": (side(self.BASE), side(ours), side(self.BASE.replace("two", "2"))),
            "removed upstream": (side(self.BASE), side(ours), side(None)),
            "removed locally": (side(self.BASE), side(None), side(self.BASE + "eight\n")),
            "both added": (side(None), side("mine\n"), side("theirs\n")),
            "binary": (side("a\0b"), side("a\0c"), side("a\0d")),
        }
        for name, (base, ours_side, theirs) in cases.items():
            with self.subTest(name):
                self.assertEqual(rw.merge_file("f", base, ours_side, theirs).outcome, "conflict")
        # Both changed the mode differently is a conflict too.
        weird = rw.merge_file("f", rw.Side(b"x", False), rw.Side(b"y", True), rw.Side(b"z", True))
        self.assertEqual(weird.outcome, "conflict")

    def test_w5_lockfiles_are_never_text_merged(self) -> None:
        base = '{\n  "a": "1",\n  "b": "1",\n  "c": "1",\n  "d": "1"\n}\n'
        ours = base.replace('"a": "1"', '"a": "2"')
        theirs = base.replace('"d": "1"', '"d": "2"')
        self.assertEqual(rw.merge_file("x/package.json", side(base), side(ours), side(theirs)).outcome, "applies")
        out = rw.merge_file("x/package-lock.json", side(base), side(ours), side(theirs))
        self.assertEqual(out.outcome, "conflict")
        self.assertIn("lockfile", out.reason)
        self.assertEqual(rw.merge_file("Cargo.lock", side(base), side(ours), side(ours)).outcome, "retired")

    def test_w5_mode_only(self) -> None:
        out = rw.merge_file("f", side("x", False), side("x", True), side("y", False))
        self.assertEqual((out.outcome, out.result.data, out.result.executable), ("applies", b"y", True))
        out = rw.merge_file("f", side("x", False), side("y", False), side("x", True))
        self.assertEqual((out.outcome, out.result.data, out.result.executable), ("applies", b"y", True))

    def test_w5_divergence_is_kept(self) -> None:
        out = rw.merge_file("f", side("x"), side(None), side("changed"), divergence=True)
        self.assertEqual((out.outcome, out.result.data), ("kept", None))
        self.assertIn("EVO keeps", out.reason)
        self.assertEqual(rw.merge_file("f", side("x"), side(None), side(None), divergence=True).outcome, "retired")


class ClassifyTests(unittest.TestCase):
    def test_w6_rows(self) -> None:
        rows = rw.parse_local_changes(LOCAL)
        files = {
            "src/a.ts": rw.FileResult("src/a.ts", "applies", "merged"),
            "third_party/dep/pkg/package.json": rw.FileResult("third_party/dep/pkg/package.json", "applies", "ok"),
            "third_party/dep/pkg/package-lock.json": rw.FileResult("third_party/dep/pkg/package-lock.json",
                                                                   "conflict", "lockfile changed upstream"),
            "src/b.ts": rw.FileResult("src/b.ts", "retired", "upstream has it"),
            "tests/old/x.cfg": rw.FileResult("tests/old/x.cfg", "kept", "divergence"),
        }
        out = rw.classify_rows(rows, files)
        self.assertEqual([r["status"] for r in out], ["applies", "conflict", "retired", "kept"])
        self.assertIn("lockfile", out[1]["detail"])
        self.assertIn("no local difference in src/c.ts", out[2]["detail"])
        self.assertEqual(rw.classify_rows(rows[:1], {})[0]["status"], "stale")
        # A row path ending in / covers a whole folder, e.g. an engine EVO vendors itself.
        folder = rw.parse_local_changes("| Commit | Paths | Reason | Upstream status |\n| --- | --- | --- | --- |\n"
                                        "| 5555555 | third_party/engine/ | vendored engine | EVO only |\n")
        out = rw.classify_rows(folder, {"third_party/engine/a.py": rw.FileResult("third_party/engine/a.py",
                                                                                 "applies", "absent upstream")})
        self.assertEqual(out[0]["status"], "applies")


class EndToEndTests(unittest.TestCase):
    """A two-release upstream with one submodule, and an EVO checkout pinned to the first."""

    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.dep = self.root / "dep"
        init_repo(self.dep)
        write(self.dep, {"LICENSE": "MIT\n", "pkg/package.json": '{\n  "x": "1"\n}\n',
                         "pkg/package-lock.json": "{}\n", "lib.c": "int a;\n"})
        self.dep_v1 = commit_all(self.dep, "dep one")
        write(self.dep, {"lib.c": "int a;\nint b;\n"})
        self.dep_v2 = commit_all(self.dep, "dep two")

        self.up = self.root / "up"
        init_repo(self.up)
        base_src = "line1\nline2\nline3\nline4\nline5\nline6\nline7\n"
        write(self.up, {"LICENSE": "MIT\n", "package.json": '{\n  "version": "1.0.0"\n}\n',
                        "src/a.ts": base_src, "src/b.ts": "old b\n", "src/c.ts": "conflicted\nbase\n",
                        "tests/old/x.cfg": "cfg\n",
                        ".gitmodules": f'[submodule "third_party/dep"]\n\tpath = third_party/dep\n'
                                       f'\turl = {self.dep.as_uri()}\n'})
        (self.up / "third_party" / "dep").mkdir(parents=True)  # an uninitialised submodule, as in a plain clone
        sh(self.up, "update-index", "--add", "--cacheinfo", f"160000,{self.dep_v1},third_party/dep")
        self.v1 = commit_all(self.up, "release 1.0.0")
        sh(self.up, "tag", "rea-agents-1.0.0")
        # 1.1.0: upstream edits a.ts far from EVO's fix, takes EVO's b.ts fix, and moves the submodule.
        write(self.up, {"package.json": '{\n  "version": "1.1.0"\n}\n',
                        "src/a.ts": base_src.replace("line7", "line7 upstream"), "src/b.ts": "new b\n"})
        sh(self.up, "update-index", "--add", "--cacheinfo", f"160000,{self.dep_v2},third_party/dep")
        self.v2 = commit_all(self.up, "release 1.1.0")
        sh(self.up, "tag", "rea-agents-1.1.0")
        # 2.0.0: also rewrites the line EVO changed in c.ts.
        write(self.up, {"package.json": '{\n  "version": "2.0.0"\n}\n', "src/c.ts": "conflicted\nupstream\n"})
        self.v3 = commit_all(self.up, "release 2.0.0")
        sh(self.up, "tag", "rea-agents-2.0.0")
        sh(self.up, "tag", "rea-agents-2.1.0-rc.1")

        # EVO: rea/ is upstream 1.0.0 with the submodule vendored, recorded, then locally changed.
        self.evo = self.root / "evo"
        init_repo(self.evo)
        self.rea = self.evo / "rea"
        checkout = self.root / "co-v1"
        rw.shallow_fetch(self.up.as_uri(), "rea-agents-1.0.0", checkout)
        dep_checkout = self.root / "co-dep-v1"
        rw.shallow_fetch(self.dep.as_uri(), self.dep_v1, dep_checkout)
        files, _ = ru.upstream_files(checkout)
        for rel in files:
            write(self.rea, {rel: (checkout / rel).read_text()})
        for rel in ru.upstream_files(dep_checkout)[0]:
            write(self.rea, {f"third_party/dep/{rel}": (dep_checkout / rel).read_text()})
        write(self.rea, {"LOCAL-CHANGES.md": LOCAL.replace("| 4444444          | `src/b.ts`, src/c.ts",
                                                           "| 4444444          | `src/b.ts`")
                         .replace("| 2222222, 3333333 | third_party/dep/pkg/package.json, package-lock.json",
                                  "| 2222222, 3333333 | third_party/dep/pkg/package.json")})
        sh(self.evo, "add", "-A")
        ru.record(checkout, self.up.as_uri(), self.rea, NOW, {"third_party/dep": dep_checkout})
        # Local changes: a.ts fix (re-applies), b.ts fix (upstream takes it), a dep manifest bump
        # (dep moved but did not touch it), and the divergence removes tests/old/x.cfg.
        write(self.rea, {"src/a.ts": base_src.replace("line2", "line2 evo fix"), "src/b.ts": "new b\n",
                         "third_party/dep/pkg/package.json": '{\n  "x": "2"\n}\n'})
        (self.rea / "tests/old/x.cfg").unlink()
        sh(self.evo, "add", "-A")
        commit_all(self.evo, "evo")

    def run_main(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = rw.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_w7_reingest_applies_and_retires(self) -> None:
        report = self.root / "report.json"
        code, _, err = self.run_main("reingest", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                     "--repository", "https://example.invalid/rea", "--tag", "rea-agents-1.1.0",
                                     "--work", str(self.root / "work"), "--apply", "--report-json", str(report))
        self.assertEqual(code, 0, err)
        data = json.loads(report.read_text())
        rows = {r["key"]: r["status"] for r in data["rows"]}
        self.assertEqual(rows, {"1111111": "applies", "2222222, 3333333": "applies", "4444444": "retired",
                                "tests/old/x.cfg": "kept"})
        self.assertEqual(data["outcome"], "clean")
        moves = {s["path"]: s["status"] for s in data["submodules"]}
        self.assertEqual(moves, {"third_party/dep": "changed"})
        # The tree: upstream 1.1.0 + EVO's fixes; the divergence stays removed.
        self.assertIn("line2 evo fix", (self.rea / "src/a.ts").read_text())
        self.assertIn("line7 upstream", (self.rea / "src/a.ts").read_text())
        self.assertEqual((self.rea / "third_party/dep/lib.c").read_text(), "int a;\nint b;\n")
        self.assertEqual((self.rea / "third_party/dep/pkg/package.json").read_text(), '{\n  "x": "2"\n}\n')
        self.assertFalse((self.rea / "tests/old/x.cfg").exists())
        record = json.loads((self.rea / "UPSTREAM.json").read_text())
        self.assertEqual(record["commit"], self.v2)
        self.assertEqual(record["vendored_submodules"][0]["commit"], self.dep_v2)
        local = (self.rea / "LOCAL-CHANGES.md").read_text()
        self.assertNotIn("4444444", local)
        self.assertIn("1111111", local)
        sh(self.evo, "add", "-A")
        ok, message = ru.check(self.rea)
        self.assertTrue(ok, message)

    def test_w8_conflict_blocks(self) -> None:
        local = self.rea / "LOCAL-CHANGES.md"
        local.write_text(local.read_text().replace("| 4444444          | `src/b.ts`", "| 4444444          | `src/b.ts`, src/c.ts"))
        write(self.rea, {"src/c.ts": "conflicted\nevo\n"})
        before = {p: p.read_bytes() for p in self.rea.rglob("*") if p.is_file()}
        md = self.root / "report.md"
        code, _, err = self.run_main("reingest", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                     "--work", str(self.root / "work"), "--apply", "--report-md", str(md))
        self.assertEqual(code, 3, err)
        after = {p: p.read_bytes() for p in self.rea.rglob("*") if p.is_file()}
        self.assertEqual(before, after)
        text = md.read_text()
        self.assertIn("MAJOR release", text)
        self.assertIn("| 4444444 | src/b.ts, src/c.ts | **conflict** | src/c.ts: EVO's edit overlaps", text)
        self.assertIn("rea-agents-2.0.0/CHANGELOG.md", text)
        self.assertIn(rw.ISSUE_MARKER, text)

    def test_w8_unrecorded_change_blocks(self) -> None:
        write(self.rea, {"src/new-local.ts": "x\n"})
        sh(self.evo, "add", "-A")
        code, out, err = self.run_main("reingest", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                       "--tag", "rea-agents-1.1.0", "--work", str(self.root / "work"))
        self.assertEqual(code, 3, err)
        self.assertIn("`src/new-local.ts`: changed in rea/ but listed in no LOCAL-CHANGES row", out)

    def test_w11_engines_are_carried(self) -> None:
        record = json.loads((self.rea / "UPSTREAM.json").read_text())
        record["vendored_engines"] = [{"path": "third_party/eng/eng", "repository": "https://example.invalid/eng",
                                       "release": "1.0", "commit": A, "pin_source": "third_party/eng/README.md"}]
        (self.rea / "UPSTREAM.json").write_text(ru.dumps(record) + "\n")
        write(self.rea, {"third_party/eng/eng/main.c": "int main;\n", "third_party/eng/eng/Cargo.lock": "x\n",
                         "third_party/eng/README.md": "pins eng 1.0\n"})
        local = self.rea / "LOCAL-CHANGES.md"
        local.write_text(local.read_text().replace(
            "| 4444444          | `src/b.ts`",
            "| 5555555          | third_party/eng/eng/Cargo.lock | engine lock | EVO only |\n"
            "| 6666666          | third_party/eng/README.md | engine pin | EVO only |\n"
            "| 4444444          | `src/b.ts`"))
        sh(self.evo, "add", "-A")
        report = self.root / "report.json"
        code, _, err = self.run_main("reingest", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                     "--tag", "rea-agents-1.1.0", "--work", str(self.root / "work"), "--apply",
                                     "--report-json", str(report))
        self.assertEqual(code, 0, err)
        data = json.loads(report.read_text())
        rows = {r["key"]: r["status"] for r in data["rows"]}
        self.assertEqual((rows["5555555"], rows["6666666"]), ("carried", "applies"))
        self.assertEqual(data["engines"][0]["path"], "third_party/eng/eng")
        self.assertEqual((self.rea / "third_party/eng/eng/main.c").read_text(), "int main;\n")
        self.assertEqual((self.rea / "third_party/eng/README.md").read_text(), "pins eng 1.0\n")
        after = json.loads((self.rea / "UPSTREAM.json").read_text())
        self.assertEqual((after["commit"], after["vendored_engines"]), (self.v2, record["vendored_engines"]))

    def test_w9_status(self) -> None:
        code, out, err = self.run_main("status", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                       "--gitlinks", "--json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual((data["action"], data["major"], data["latest_tag"], data["pinned_tag"]),
                         ("update", True, "rea-agents-2.0.0", "rea-agents-1.0.0"))
        self.assertEqual({s["path"]: s["status"] for s in data["submodules"]}, {"third_party/dep": "changed"})
        code, out, _ = self.run_main("status", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                     "--tag", "rea-agents-1.0.0", "--json")
        self.assertEqual(json.loads(out)["action"], "none")
        code, _, err = self.run_main("status", "--rea", str(self.rea), "--remote", self.up.as_uri(),
                                     "--tag", "rea-agents-2.1.0-rc.1")
        self.assertEqual(code, 2)
        self.assertIn("not a stable", err)


class PayloadTests(unittest.TestCase):
    def test_w10_refusals(self) -> None:
        raw = "\0".join([
            ":000000 100644 " + "0" * 40 + " " + A + " A", "rea/new.txt",
            ":100644 100644 " + A + " " + B + " M", "rea/changed.txt",
            ":100644 000000 " + A + " " + "0" * 40 + " D", "rea/gone.txt",
        ]) + "\0"
        sizes = {"rea/new.txt": 10, "rea/changed.txt": 10}
        self.assertEqual(rw.payload_refusals(raw, sizes, 1024), [])
        self.assertIn("over the", rw.payload_refusals(raw, {"rea/new.txt": 2**20}, 2**20)[0])
        bad = "\0".join([":000000 100755 " + "0" * 40 + " " + A + " A", "rea/run.sh",
                          ":100644 100755 " + A + " " + A + " M", "rea/tool.sh",
                          ":100644 100644 " + A + " " + B + " M", "README.md"]) + "\0"
        reasons = rw.payload_refusals(bad, {}, 2**20)
        self.assertEqual(len(reasons), 3)
        self.assertIn("rea/run.sh is a new executable file", reasons)
        self.assertIn("rea/tool.sh changes mode 100644 to 100755", reasons)
        self.assertIn("README.md is outside rea/", reasons)


if __name__ == "__main__":
    unittest.main()
