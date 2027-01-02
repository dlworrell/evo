"""Recorded dispositions of code scanning alerts (tools/ci_security, EVO ADR-0049 Amendment 3).

D1 the repository's own list is valid;
D2 a wrong reason, a long or empty comment, a missing file, a missing or needless waiver and a duplicate are refused;
D3 a result without an entry, or beyond its entry's count, is reported; --strict makes that exit 1;
D4 only alerts within an entry's count are dismissed, and dismissed alerts use up that count unless listed as gone;
D5 nothing changes without --apply; with it, the reason and comment of the entry are sent;
D6 --approved handles only the named alerts on the named scanned branch, counts one that is already dismissed as done,
   and stops before any change when one of them has no disposition, is not found or exceeds its count.
"""
from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dispositions as dp  # noqa: E402

dp.WRITE_PAUSE = 0

GOOD = {"path": "a.js", "rule": "js/x", "count": 2, "reason": "used in tests", "comment": "A test."}


def write(root: Path, *entries: dict) -> Path:
    path = root / "list.toml"
    text = [f'schema = "{dp.SCHEMA}"']
    for entry in entries:
        text += ["[[alert]]", *(f"{key} = {json.dumps(value)}" for key, value in entry.items())]
    path.write_text("\n".join(text), encoding="utf-8")
    return path


def alert(number: int, state: str = "open", path: str = "a.js", rule: str = "js/x") -> dict:
    return {"number": number, "state": state, "rule": {"id": rule},
            "most_recent_instance": {"location": {"path": path}}}


class DispositionsTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "a.js").touch()
        self.waivers = self.root / "waivers.md"
        self.waivers.write_text("## CSW-001: one\n", encoding="utf-8")

    def load(self, *entries: dict) -> dict:
        return dp.load(write(self.root, *entries), self.waivers, self.root)

    def test_d1_repository_list(self) -> None:
        entries = dp.load()
        self.assertTrue(entries)
        used = {entry["waiver"] for entry in entries.values() if "waiver" in entry}
        for waiver in used:
            self.assertIn(f"## {waiver}:", dp.WAIVERS.read_text(encoding="utf-8"))

    def test_d2_refusals(self) -> None:
        self.assertEqual(len(self.load(GOOD)), 1)
        self.assertEqual(len(self.load({**GOOD, "reason": dp.WONT_FIX, "waiver": "CSW-001"})), 1)
        for change in ({"reason": "because"}, {"comment": ""}, {"comment": "x" * 281}, {"path": "b.js"},
                       {"count": 0}, {"count": True}, {"waiver": "CSW-001"}, {"reason": dp.WONT_FIX},
                       {"reason": dp.WONT_FIX, "waiver": "CSW-002"}, {"rule": ""}):
            with self.subTest(change), self.assertRaises(ValueError):
                self.load({**GOOD, **change})
        with self.assertRaises(ValueError):
            self.load(GOOD, GOOD)

    def test_d3_compare(self) -> None:
        entries = self.load(GOOD, {**GOOD, "rule": "py/y"})
        found = [{"path": "a.js", "rule": "js/x", "line": 1}] * 2
        self.assertEqual(dp.compare(entries, found), ([], []))
        missing, _ = dp.compare(entries, found + found[:1])
        self.assertEqual(len(missing), 3)
        missing, stale = dp.compare(entries, [{"path": "b.js", "rule": "js/x", "line": 1}])
        self.assertEqual((len(missing), stale), (1, [(("a.js", "js/x"), 2, 0)]))

    def test_d3_exit_codes(self) -> None:
        sarif = self.root / "x.sarif"
        sarif.write_text(json.dumps({"version": "2.1.0", "runs": [{"tool": {"driver": {}}, "results": [
            {"ruleId": "js/new", "message": {"text": "m"}, "locations": [
                {"physicalLocation": {"artifactLocation": {"uri": "new.js"}}}]}]}]}), encoding="utf-8")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(dp.main(["check", str(sarif)]), 0)
            self.assertEqual(dp.main(["check", str(sarif), "--strict"]), 1)
        self.assertIn("::warning file=new.js,line=1::js/new has no disposition", output.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(dp.main(["check", str(self.root / "missing.sarif")]), 2)

    def test_d4_plan(self) -> None:
        entries = self.load(GOOD)
        dismissals, skipped = dp.plan(entries, [alert(1), alert(2, "dismissed"), alert(3, rule="js/other")])
        self.assertEqual([number for number, _ in dismissals], [1])
        one = {**GOOD, "count": 1}
        for gone, state, expected in (([], "dismissed", []), ([2], "dismissed", [1]), ([2], "open", [])):
            with self.subTest(gone=gone, state=state):
                dismissals, _ = dp.plan(self.load({**one, "gone": gone}), [alert(1), alert(2, state)])
                self.assertEqual([number for number, _ in dismissals], expected)
        self.assertEqual(skipped, [(("a.js", "js/other"), [3])])
        dismissals, skipped = dp.plan(entries, [alert(1, "dismissed"), alert(2, "dismissed"), alert(3)])
        self.assertEqual((dismissals, skipped), ([], [(("a.js", "js/x"), [3])]))

    def test_d5_apply(self) -> None:
        entries = self.load(GOOD)
        calls = []

        def request(method, path, token, body=None):
            calls.append((method, path, body))
            return [alert(7)] if "state=open" in path else []

        for options, patches in ([], 0), (["--apply"], 1):
            calls.clear()
            with mock.patch.object(dp, "load", return_value=entries), mock.patch.object(dp, "request", request), \
                    mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}), redirect_stdout(io.StringIO()):
                self.assertEqual(dp.main(["dismiss", "--repository", "o/r", *options]), 0)
            changed = [call for call in calls if call[0] == "PATCH"]
            self.assertEqual(len(changed), patches)
        self.assertEqual(changed[0], ("PATCH", "/repos/o/r/code-scanning/alerts/7", {
            "state": "dismissed", "dismissed_reason": "used in tests", "dismissed_comment": "A test."}))

    def approvals(self, text: str) -> Path:
        path = self.root / "approvals.toml"
        path.write_text(f'schema = "{dp.APPROVALS_SCHEMA}"\n{text}', encoding="utf-8")
        return path

    def test_d6_approvals_file(self) -> None:
        ref, approved = dp.load_approvals(dp.load())
        self.assertIn(ref, dp.SCANNED_REFS)
        self.assertTrue(approved)
        entries = self.load(GOOD)
        named = '[[alert]]\npath = "a.js"\nrule = "js/x"\n'
        good = 'ref = "refs/heads/main"\n' + named
        self.assertEqual(dp.load_approvals(entries, self.approvals(good)), ("refs/heads/main", {("a.js", "js/x")}))
        for text in (named, 'ref = "refs/pull/1/merge"\n' + named, 'ref = "refs/heads/main"\n', good + named,
                     good.replace("js/x", "js/other")):
            with self.subTest(text), self.assertRaises(ValueError):
                dp.load_approvals(entries, self.approvals(text))

    def test_d6_apply(self) -> None:
        entries = self.load(GOOD, {**GOOD, "rule": "js/other"})
        path = self.approvals('ref = "refs/heads/main"\n[[alert]]\npath = "a.js"\nrule = "js/x"\n')
        other, done = alert(9, rule="js/other"), alert(6, state="dismissed")
        for found, code, numbers, message in (
                ([alert(7), other], 0, [7], ""), ([alert(7), done], 0, [7], ""), ([done, other], 0, [], ""),
                ([alert(7, state=None)], 0, [7], ""),
                ([], 2, [], "lists no CodeQL alerts for refs/heads/main"), ([other], 2, [], "a.js js/x: not found"),
                ([alert(7), alert(8), done], 2, [], "more than the recorded count")):
            calls = []

            def request(method, url, token, body=None):
                calls.append((method, url))
                return [item for item in found if f"state={item['state'] or 'open'}" in url]

            with self.subTest(numbers=numbers, message=message), mock.patch.object(dp, "load", return_value=entries), \
                    mock.patch.object(dp, "load_approvals", return_value=dp.load_approvals(entries, path)), \
                    mock.patch.object(dp, "request", request), mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}), \
                    redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(dp.main(["dismiss", "--repository", "o/r", "--approved", "--apply"]), code)
                self.assertEqual([url for method, url in calls if method == "PATCH"],
                                 [f"/repos/o/r/code-scanning/alerts/{number}" for number in numbers])
                self.assertIn("ref=refs/heads/main", calls[0][1])
                self.assertIn(message, errors.getvalue())


if __name__ == "__main__":
    unittest.main()
