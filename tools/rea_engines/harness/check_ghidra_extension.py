#!/usr/bin/env python3
"""Check that a Ghidra extension build produced a usable extension zip.

Used after ghidra-nativeaot's ``gradle buildExtension`` (tools/rea_engines/engines.toml).
The zip in DIST must hold extension.properties, Module.manifest and a jar with
compiled classes. Exit 0 when it does, 1 with the reason otherwise.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path


def check(dist: Path) -> str | None:
    zips = sorted(dist.glob("*.zip"))
    if len(zips) != 1:
        return f"expected one extension zip in {dist}, found {len(zips)}"
    with zipfile.ZipFile(zips[0]) as bundle:
        names = bundle.namelist()
        for required in ("extension.properties", "Module.manifest"):
            if not any(name.endswith("/" + required) for name in names):
                return f"{zips[0].name} has no {required}"
        jars = [name for name in names if name.endswith(".jar") and "/lib/" in name]
        if not jars:
            return f"{zips[0].name} has no lib/*.jar"
        with zipfile.ZipFile(io.BytesIO(bundle.read(jars[0]))) as jar:
            classes = [name for name in jar.namelist() if name.endswith(".class")]
    if not classes:
        return f"{jars[0]} holds no classes"
    print(f"{zips[0].name}: {jars[0]} with {len(classes)} classes")
    return None


if __name__ == "__main__":
    problem = check(Path(sys.argv[1] if len(sys.argv) > 1 else "dist"))
    if problem:
        print(problem, file=sys.stderr)
    sys.exit(1 if problem else 0)
