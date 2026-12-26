#!/usr/bin/env python3
"""Tests for EVO's security fixes inside vendored Python engines.

The engines need GDB, paramiko and other packages that this job does not
install, so each test loads only the changed functions from the vendored file.
"""

from __future__ import annotations

import ast
import errno
import io
import os
import shutil
import stat
import tarfile
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

THIRD_PARTY = Path(__file__).resolve().parents[2] / "rea" / "third_party"
SSH = THIRD_PARTY / "pwntools/pwntools/pwnlib/tubes/ssh.py"
FILE = THIRD_PARTY / "pwndbg/pwndbg/pwndbg/aglib/file.py"


def load(path: Path, names: set[str], namespace: dict) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    tree.body = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    found = {node.name for node in tree.body}
    if found != names:
        raise AssertionError(f"{path} no longer defines {sorted(names - found)}")
    exec(compile(tree, str(path), "exec"), namespace)
    return namespace


def archive(*members: tuple[str, bytes, str]) -> io.BytesIO:
    """A tar of (name, type, content or link target)."""
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name, kind, value in members:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.REGTYPE:
                body = value.encode()
                info.size = len(body)
                tar.addfile(info, io.BytesIO(body))
            else:
                info.linkname = value
                tar.addfile(info)
    data.seek(0)
    return data


class RemoteTarTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.local = self.root / "local"
        self.local.mkdir()
        # The second module stands for a Python without extraction filters.
        old = types.SimpleNamespace(ExtractError=tarfile.ExtractError)
        self.variants = [
            load(SSH, {"_extract_remote_tar"}, {"tarfile": module})["_extract_remote_tar"]
            for module in (tarfile, old)
        ]

    def extract(self, extractor, *members) -> None:
        with tarfile.open(fileobj=archive(*members)) as tar:
            # Newer Pythons filter by default. Only an explicit filter counts here.
            tar.extraction_filter = tarfile.fully_trusted_filter
            extractor(tar, str(self.local))

    def test_extracts_an_ordinary_directory(self) -> None:
        for extractor in self.variants:
            self.extract(
                extractor,
                ("./dir/file", tarfile.REGTYPE, "body"),
                ("./dir/hard", tarfile.LNKTYPE, "./dir/file"),
                ("./flag", tarfile.SYMTYPE, "/srv/flag"),
            )
            self.assertEqual((self.local / "dir/file").read_text(), "body")
            self.assertEqual((self.local / "dir/hard").read_text(), "body")
            self.assertEqual(os.readlink(self.local / "flag"), "/srv/flag")
            shutil.rmtree(self.local)
            self.local.mkdir()

    def test_refuses_members_outside_the_directory(self) -> None:
        outside = str(self.root)
        cases = {
            "parent": [("../escaped", tarfile.REGTYPE, "x")],
            "through a link": [
                ("link", tarfile.SYMTYPE, outside),
                ("link/escaped", tarfile.REGTYPE, "x"),
            ],
        }
        for extractor in self.variants:
            for name, members in cases.items():
                with self.subTest(name), self.assertRaises(tarfile.TarError):
                    self.extract(extractor, *members)
                self.assertFalse((self.root / "escaped").exists())
                shutil.rmtree(self.local)
                self.local.mkdir()

    def test_never_writes_an_absolute_member(self) -> None:
        target = self.root / "absolute"
        for extractor in self.variants:
            try:
                self.extract(extractor, (str(target), tarfile.REGTYPE, "x"))
            except tarfile.TarError:
                pass  # Extraction filters drop the leading slash instead.
            self.assertFalse(target.exists())


class RemoteFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.debugger_error = type("DebuggerError", (Exception,), {})
        self.inferior = mock.Mock()
        pwndbg = mock.Mock()
        pwndbg.aglib.remote.is_remote.return_value = True
        pwndbg.aglib.qemu.is_qemu_kernel.return_value = False
        pwndbg.dbg.selected_inferior.return_value = self.inferior
        pwndbg.dbg_mod.DebuggerError = self.debugger_error
        self.get_file = load(
            FILE,
            {"get_file"},
            {
                "pwndbg": pwndbg,
                "os": os,
                "errno": errno,
                "tempfile": tempfile,
                "remote_files_dir": lambda: self.root,
                "can_download_remote_file": lambda: True,
            },
        )["get_file"]

    def test_downloads_into_a_file_that_already_belongs_to_the_user(self) -> None:
        def download(remote: str, local: str) -> None:
            self.assertEqual(remote, "/bin/target")
            self.assertEqual(stat.S_IMODE(os.stat(local).st_mode), 0o600)
            Path(local).write_text("remote")

        self.inferior.download_remote_file.side_effect = download
        self.assertEqual(Path(self.get_file("target:/bin/target")).read_text(), "remote")

    def test_a_failed_download_leaves_no_file(self) -> None:
        self.inferior.download_remote_file.side_effect = self.debugger_error("gone")
        with self.assertRaises(OSError):
            self.get_file("target:/bin/target")
        self.assertEqual(os.listdir(self.root), [])


if __name__ == "__main__":
    unittest.main()
