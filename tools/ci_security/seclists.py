#!/usr/bin/env python3
"""Fetch, verify and locate the pinned SecLists corpus (AES-SEC-003, AEMS-ADR-003).

The corpus is the subset of SecLists named in ``tools/ci_security/seclists.json``
at one pinned commit, the same commit and digests AEMS uses
(``config/aes-sec-003-seclists.json``). Nothing is vendored: ``fetch``
downloads each listed file from raw.githubusercontent.com at that commit into a
cache directory and refuses any file whose SHA-256 differs from the manifest.
The hostile-input checks under ``tools/ci_security/seclists_rea/`` read the
corpus from ``SECLISTS_DIR`` and verify each file again before use.

Commands (exit codes are the three outcomes of Catylist ADR-0007 §2.3):

    seclists.py fetch  [--dest DIR]   0 pass; 2 indeterminate (download or digest failure)
    seclists.py verify [--dest DIR]   0 pass; 1 violation (digest mismatch); 2 indeterminate (missing)
    seclists.py path   [--dest DIR]   print the corpus directory for SECLISTS_DIR
    seclists.py pin    --from DIR     print digests of a local SecLists checkout (maintainer use)

The default cache is ``.cache/seclists/<commit>`` at the repository root.
A missing corpus is indeterminate, never a pass. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import posixpath
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

REPO = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("seclists.json")
PASS, VIOLATION, INDETERMINATE = 0, 1, 2
MAX_FILE_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 60
ALLOWED_RAW_BASE = "https://raw.githubusercontent.com/danielmiessler/SecLists"
_COMMIT = re.compile(r"[0-9a-f]{40}")
_DIGEST = re.compile(r"[0-9a-f]{64}")


class CorpusError(Exception):
    """The manifest or the corpus cannot be trusted; report indeterminate."""


@dataclass(frozen=True)
class ListEntry:
    use: str
    path: str
    sha256: str
    checks: tuple[str, ...]


@dataclass(frozen=True)
class Manifest:
    commit: str
    raw_base: str
    lists: tuple[ListEntry, ...]


def _safe_relative(path: str) -> str:
    """Reject manifest paths that could escape the cache directory."""
    if not path or path.startswith("/") or "\\" in path or "\x00" in path:
        raise CorpusError(f"unsafe SecLists path in manifest: {path!r}")
    normal = posixpath.normpath(path)
    if normal != path or normal == ".." or normal.startswith("../"):
        raise CorpusError(f"unsafe SecLists path in manifest: {path!r}")
    return path


def load_manifest(path: Path = MANIFEST) -> Manifest:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CorpusError(f"cannot read {path}: {exc}") from exc
    source = data.get("source", {}) if isinstance(data, dict) else {}
    commit = str(source.get("commit", ""))
    raw_base = str(source.get("raw_base", ""))
    if not _COMMIT.fullmatch(commit):
        raise CorpusError("source.commit must be a full 40-hex commit, never a branch or tag")
    if raw_base != ALLOWED_RAW_BASE:
        raise CorpusError(f"source.raw_base must be {ALLOWED_RAW_BASE}")
    entries: list[ListEntry] = []
    uses: set[str] = set()
    paths: set[str] = set()
    for raw in data.get("lists", []):
        entry = ListEntry(
            use=str(raw.get("use", "")),
            path=_safe_relative(str(raw.get("path", ""))),
            sha256=str(raw.get("sha256", "")),
            checks=tuple(str(c) for c in raw.get("checks", [])),
        )
        if not entry.use or entry.use in uses or entry.path in paths:
            raise CorpusError(f"duplicate or empty list entry: {entry.use!r} {entry.path!r}")
        if not _DIGEST.fullmatch(entry.sha256):
            raise CorpusError(f"{entry.path}: sha256 must be 64 lowercase hex digits")
        uses.add(entry.use)
        paths.add(entry.path)
        entries.append(entry)
    if not entries:
        raise CorpusError("the manifest pins no lists")
    return Manifest(commit=commit, raw_base=raw_base, lists=tuple(entries))


def default_dest(manifest: Manifest) -> Path:
    return REPO / ".cache" / "seclists" / manifest.commit


def corpus_dir(manifest: Manifest) -> Path:
    configured = os.environ.get("SECLISTS_DIR")
    return Path(configured) if configured else default_dest(manifest)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "evo-seclists/1"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as reply:  # noqa: S310 (fixed https base)
        body = reply.read(MAX_FILE_BYTES + 1)
    if len(body) > MAX_FILE_BYTES:
        raise CorpusError(f"{url} exceeds {MAX_FILE_BYTES} bytes")
    return body


def fetch(manifest: Manifest, dest: Path, download: Callable[[str], bytes] = _download) -> list[str]:
    """Download and verify every pinned list; return the paths in place."""
    written = []
    for entry in manifest.lists:
        target = dest / entry.path
        if target.is_file() and _digest(target.read_bytes()) == entry.sha256:
            written.append(entry.path)
            continue
        url = f"{manifest.raw_base}/{manifest.commit}/{urllib.parse.quote(entry.path)}"
        try:
            body = download(url)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise CorpusError(f"could not download {entry.path}: {exc}") from exc
        actual = _digest(body)
        if actual != entry.sha256:
            raise CorpusError(f"{entry.path}: SHA-256 {actual} does not match the pinned {entry.sha256}")
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".partial")
        partial.write_bytes(body)
        partial.replace(target)
        written.append(entry.path)
    return written


def verify(manifest: Manifest, dest: Path) -> tuple[list[str], list[str]]:
    """Return (missing, mismatched) list paths."""
    missing, mismatched = [], []
    for entry in manifest.lists:
        target = dest / entry.path
        if not target.is_file():
            missing.append(entry.path)
        elif _digest(target.read_bytes()) != entry.sha256:
            mismatched.append(entry.path)
    return missing, mismatched


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("fetch", "verify", "path", "pin"))
    parser.add_argument("--dest", type=Path)
    parser.add_argument("--from", dest="source", type=Path)
    args = parser.parse_args(argv)
    try:
        manifest = load_manifest()
        dest = args.dest or corpus_dir(manifest)
        if args.command == "path":
            print(dest)
            return PASS
        if args.command == "pin":
            if args.source is None:
                parser.error("pin needs --from <SecLists checkout at the pinned commit>")
            for entry in manifest.lists:
                print(f"{entry.use:26} {_digest((args.source / entry.path).read_bytes())}  {entry.path}")
            return PASS
        if args.command == "fetch":
            written = fetch(manifest, dest)
            print(f"pass: {len(written)} SecLists files at {manifest.commit[:12]} verified in {dest}")
            return PASS
        missing, mismatched = verify(manifest, dest)
    except CorpusError as exc:
        print(f"indeterminate: {exc}", file=sys.stderr)
        return INDETERMINATE
    for path in mismatched:
        print(f"violation: {path} does not match its pinned SHA-256", file=sys.stderr)
    for path in missing:
        print(f"indeterminate: {path} is not fetched", file=sys.stderr)
    if mismatched:
        return VIOLATION
    if missing:
        return INDETERMINATE
    print(f"pass: all {len(manifest.lists)} pinned SecLists files verified in {dest}")
    return PASS


if __name__ == "__main__":
    sys.exit(main())
