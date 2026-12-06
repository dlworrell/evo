"""Pinned SecLists corpus (tools/ci_security/seclists.py; AES-SEC-003, AEMS-ADR-003).

S1 the checked-in manifest pins a full commit, the allowed raw base, and lowercase SHA-256 digests;
S2 fetch writes only verified files and refuses a digest mismatch without writing it (indeterminate);
S3 a download failure is indeterminate, never a pass;
S4 verify reports a missing file as indeterminate and a tampered file as a violation;
S5 the manifest refuses branch names, other hosts and paths that escape the cache.

Offline: downloads are faked.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seclists  # noqa: E402

COMMIT = "c4a05c45d5d2120bad53a2e9decdb860b0b516d3"


def _manifest(directory: Path, lists: dict[str, bytes], **source: str) -> Path:
    path = directory / "seclists.json"
    path.write_text(json.dumps({
        "source": {"commit": COMMIT, "raw_base": seclists.ALLOWED_RAW_BASE, **source},
        "lists": [
            {"use": name, "path": f"Fuzzing/{name}.txt", "sha256": hashlib.sha256(body).hexdigest(), "checks": ["t"]}
            for name, body in lists.items()
        ],
    }), encoding="utf-8")
    return path


class ManifestTests(unittest.TestCase):
    def test_s1_checked_in_manifest(self) -> None:
        manifest = seclists.load_manifest()
        self.assertEqual(manifest.commit, COMMIT)
        self.assertEqual(manifest.raw_base, seclists.ALLOWED_RAW_BASE)
        self.assertTrue(all(len(e.sha256) == 64 and e.checks for e in manifest.lists))

    def test_s5_refuses_untrusted_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            for source in ({"commit": "master"}, {"raw_base": "https://example.com/SecLists"}):
                with self.subTest(source=source), self.assertRaises(seclists.CorpusError):
                    seclists.load_manifest(_manifest(directory, {"a": b"x"}, **source))
            for bad in ("../escape.txt", "/etc/passwd", "a/../../b", "a\\b"):
                path = directory / "bad.json"
                path.write_text(json.dumps({
                    "source": {"commit": COMMIT, "raw_base": seclists.ALLOWED_RAW_BASE},
                    "lists": [{"use": "x", "path": bad, "sha256": "0" * 64}],
                }), encoding="utf-8")
                with self.subTest(path=bad), self.assertRaises(seclists.CorpusError):
                    seclists.load_manifest(path)


class FetchTests(unittest.TestCase):
    def test_s2_s4_fetch_and_verify(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            manifest = seclists.load_manifest(_manifest(directory, {"a": b"one\n", "b": b"two\n"}))
            dest = directory / "corpus"
            missing, _ = seclists.verify(manifest, dest)
            self.assertEqual(len(missing), 2)
            urls: list[str] = []

            def download(url: str) -> bytes:
                urls.append(url)
                return b"one\n" if url.endswith("a.txt") else b"two\n"

            self.assertEqual(len(seclists.fetch(manifest, dest, download)), 2)
            self.assertTrue(all(f"/{COMMIT}/Fuzzing/" in url for url in urls))
            self.assertEqual(seclists.verify(manifest, dest), ([], []))
            (dest / "Fuzzing/a.txt").write_bytes(b"tampered\n")
            self.assertEqual(seclists.verify(manifest, dest), ([], ["Fuzzing/a.txt"]))

    def test_s2_refuses_mismatched_download(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            manifest = seclists.load_manifest(_manifest(directory, {"a": b"one\n"}))
            with self.assertRaises(seclists.CorpusError):
                seclists.fetch(manifest, directory / "corpus", lambda _url: b"evil\n")
            self.assertFalse((directory / "corpus/Fuzzing/a.txt").exists())

    def test_s3_download_failure_is_indeterminate(self) -> None:
        def offline(_url: str) -> bytes:
            raise urllib.error.URLError("offline")

        with tempfile.TemporaryDirectory() as raw:
            directory = Path(raw)
            manifest = seclists.load_manifest(_manifest(directory, {"a": b"one\n"}))
            with self.assertRaises(seclists.CorpusError):
                seclists.fetch(manifest, directory / "corpus", offline)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                status = seclists.main(["verify", "--dest", str(directory / "missing")])
            self.assertEqual(status, seclists.INDETERMINATE)
            self.assertIn("indeterminate", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
