#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
# SPDX-License-Identifier: Apache-2.0
"""Record and check the interfaces that EVO's compatibility contract covers (EVO-005).

record   write docs/engineering/stability-baseline.json and tests/core_abi_test.c
check    fail when the source tree, or an installed evo, differs from the baseline
compare  class the change between two baselines and require the version step for it

The baseline is exact authority: ordered plain JSON, compared entry by entry.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HEADER = "include/catalyst/evo/evo.h"
COMMAND_HEADER = "src/internal/project_command.h"
BASELINE = "docs/engineering/stability-baseline.json"
ABI_TEST = "tests/core_abi_test.c"
SCHEMA_VERSION = "catalyst.evo.stability-baseline.v1"
COMMANDS = ("analyze", "evolve", "replay", "report")
ARCHIVED = ("docs/adr", "docs/schemas", "docs/specs")
ARCHIVED_FILES = (BASELINE, "LICENSE", "LICENSES/Apache-2.0.txt", "NOTICE", "SECURITY.md")
# Schema annotations carry no constraint, so rewording them is not a format change.
ANNOTATIONS = ("$comment", "description", "title")
LEVELS = ("none", "additive", "breaking")


class BaselineError(ValueError):
    pass


def run(command: list[str], **options) -> str:
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, **options)
    if done.returncode != 0:
        raise BaselineError(f"{command[0]} failed: {done.stderr.strip()[:2000]}")
    return done.stdout


def ast(root: Path, header: str, clang: str) -> list[dict]:
    text = run([clang, "-std=c17", "-I", str(root / "include"), "-I", str(root / "src"),
                "-x", "c", "-fsyntax-only", "-Xclang", "-ast-dump=json", str(root / header)])
    return json.loads(text)["inner"]


def enum_values(node: dict) -> dict[str, int]:
    values: dict[str, int] = {}
    following = 0
    for item in node.get("inner", []):
        if item["kind"] != "EnumConstantDecl":
            continue
        explicit = next((child["value"] for child in item.get("inner", []) if "value" in child), None)
        following = int(explicit) if explicit is not None else following
        values[item["name"]] = following
        following += 1
    return values


def public(node: dict) -> bool:
    return node.get("name", "").startswith("evo_") and not node.get("isImplicit")


def core_surface(root: Path, clang: str, compiler: str) -> dict:
    source = (root / HEADER).read_text(encoding="utf-8")
    macros = {name: value.strip() for name, value in
              re.findall(r"^#define[ \t]+(EVO_\w+)[ \t]+(\S.*)$", source, re.MULTILINE)}
    version = ".".join(macros.pop(f"EVO_VERSION_{part}") for part in ("MAJOR", "MINOR", "PATCH"))
    enums, structs, callbacks, functions = {}, {}, {}, {}
    for node in ast(root, HEADER, clang):
        if not public(node):
            continue
        if node["kind"] == "EnumDecl":
            enums[node["name"]] = enum_values(node)
        elif node["kind"] == "RecordDecl" and node.get("completeDefinition"):
            structs[node["name"]] = {"fields": [
                {"name": field["name"], "type": field["type"]["qualType"]}
                for field in node["inner"] if field["kind"] == "FieldDecl"]}
        elif node["kind"] == "FunctionDecl":
            functions[node["name"]] = node["type"]["qualType"]
        elif node["kind"] == "TypedefDecl" and "(*)" in node["type"]["qualType"]:
            callbacks[node["name"]] = node["type"]["qualType"]
    if not (enums and structs and callbacks and functions):
        raise BaselineError("the public header gave no enums, structures, callbacks or functions")
    add_layout(root, structs, compiler)
    return {"version": version, "macros": macros, "enums": enums, "structs": structs,
            "callbacks": callbacks, "functions": functions}


def add_layout(root: Path, structs: dict, compiler: str) -> None:
    lines = ["#include <catalyst/evo/evo.h>", "#include <stddef.h>", "#include <stdio.h>",
             "int main(void) {", 'printf("%zu\\n", sizeof(void *) * 100 + sizeof(long));']
    for name, struct in structs.items():
        lines.append(f'printf("%zu %zu\\n", sizeof({name}_t), _Alignof({name}_t));')
        lines += [f'printf("%zu\\n", offsetof({name}_t, {field["name"]}));'
                  for field in struct["fields"]]
    lines += ["return 0;", "}"]
    with tempfile.TemporaryDirectory(prefix="evo-abi-") as folder:
        probe = Path(folder) / "probe.c"
        probe.write_text("\n".join(lines) + "\n", encoding="utf-8")
        run([compiler, "-std=c17", "-I", str(root / "include"), str(probe),
             "-o", str(Path(folder) / "probe")])
        output = iter(run([str(Path(folder) / "probe")]).split("\n"))
    if next(output) != "808":
        raise BaselineError("the recorded layout is LP64; run this on a 64-bit Unix host")
    for struct in structs.values():
        struct["size"], struct["alignment"] = map(int, next(output).split())
        for field in struct["fields"]:
            field["offset"] = int(next(output))


def constraints(value):
    """A schema without its annotations. Names inside `properties` are data, not annotations."""
    if isinstance(value, list):
        return [constraints(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key in ANNOTATIONS:
            continue
        named = key in ("properties", "$defs", "definitions", "patternProperties")
        result[key] = ({name: constraints(child) for name, child in item.items()}
                       if named and isinstance(item, dict) else
                       item if key in ("const", "enum", "default", "examples") else constraints(item))
    return result


def schema_surface(root: Path) -> dict[str, str]:
    result = {}
    for path in sorted((root / "docs/schemas").glob("*.schema.json")):
        if not re.search(r"-v[1-9][0-9]*\.schema\.json$", path.name):
            raise BaselineError(f"{path.name} does not name its schema version")
        text = json.dumps(constraints(json.loads(path.read_text(encoding="utf-8"))),
                          sort_keys=True, separators=(",", ":"))
        result[path.name] = hashlib.sha256(text.encode()).hexdigest()
    return result


def options(usage: str) -> dict[str, list[str]]:
    required = usage
    while re.search(r"\[[^\[\]]*\]", required):
        required = re.sub(r"\[[^\[\]]*\]", "", required)
    every = re.findall(r"--[a-z][a-z-]*", usage)
    needed = re.findall(r"--[a-z][a-z-]*", required)
    return {"required": sorted(set(needed)), "optional": sorted(set(every) - set(needed))}


def command_surface(evo: Path) -> dict:
    environment = {"PATH": os.defpath, "LC_ALL": "C"}
    version = run([str(evo), "--version"], env=environment).split()
    if version[:1] != ["evo"] or len(version) < 2:
        raise BaselineError("evo --version does not start with 'evo <version>'")
    text = run([str(evo), "--help"], env=environment)
    listed = tuple(re.findall(r"^  ([a-z]+) --", text, re.MULTILINE))
    if listed != COMMANDS:
        raise BaselineError(f"evo --help lists the commands {listed}")
    commands = {}
    for name in COMMANDS:
        first = run([str(evo), name, "--help"], env=environment).split("\n", 1)[0]
        if not first.startswith(f"Usage: evo {name} "):
            raise BaselineError(f"evo {name} --help does not start with its usage line")
        commands[name] = options(first)
    providers = re.findall(r"^  (catalyst\.evo\.provider\.\S+) \(implementation (\d+);",
                           text, re.MULTILINE)
    return {"version": version[1], "commands": commands,
            "providers": {name: int(number) for name, number in providers}}


def product_surface(root: Path, clang: str, evo: Path) -> dict:
    build = (root / "CMakeLists.txt").read_text(encoding="utf-8")
    version = re.search(r"^project\(catalyst_evo VERSION (\S+)", build, re.MULTILINE)
    statuses = [enum_values(node) for node in ast(root, COMMAND_HEADER, clang)
                if node["kind"] == "EnumDecl"
                and node.get("name") == "evo_project_command_exit_status"]
    if version is None or len(statuses) != 1:
        raise BaselineError("the product version or the exit-status registry was not found")
    surface = command_surface(evo)
    if surface["version"] != version.group(1):
        raise BaselineError(f"evo --version is {surface['version']}, the build names {version.group(1)}")
    prefix = "EVO_PROJECT_COMMAND_EXIT_"
    surface["exit_statuses"] = {name.removeprefix(prefix).lower(): value
                                for name, value in statuses[0].items()}
    surface["schemas"] = schema_surface(root)
    return surface


def measure(root: Path, clang: str, compiler: str, evo: Path) -> dict:
    return {"schema": SCHEMA_VERSION, "core": core_surface(root, clang, compiler),
            "product": product_surface(root, clang, evo)}


def abi_test(core: dict) -> str:
    """A test that both build frontends compile, so GCC and Clang agree on the baseline."""
    lines = ["/* Generated by scripts/stability_baseline.py record; do not edit.",
             " * SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC",
             " * SPDX-License-Identifier: Apache-2.0 */",
             "/* clang-format off */", "#include <catalyst/evo/evo.h>", "", "#include <stddef.h>", ""]

    def require(condition: str, message: str) -> None:
        lines.append(f'_Static_assert({condition},\n               "{message}");')

    for name, value in core["macros"].items():
        require(f"{name} == {value}", f"{name} changed")
    for values in core["enums"].values():
        for name, value in values.items():
            require(f"(int){name} == {value}", f"{name} changed")
    lines += ["", "#if defined(__LP64__)"]
    for name, struct in core["structs"].items():
        require(f"sizeof({name}_t) == {struct['size']}", f"{name}_t size changed")
        require(f"_Alignof({name}_t) == {struct['alignment']}", f"{name}_t alignment changed")
        for field in struct["fields"]:
            require(f"offsetof({name}_t, {field['name']}) == {field['offset']}",
                    f"{name}_t.{field['name']} moved")
    lines += ["#endif", "", "int main(void)", "{",
              "    /* Each signature must match exactly, and each symbol must link. */"]
    for name, kind in core["functions"].items():
        result, arguments = kind.split("(", 1)
        lines.append(f"    {result.strip()} (*volatile check_{name})({arguments} = {name};")
    lines.append("")
    joined = " ||\n           ".join(f"check_{name} == NULL" for name in core["functions"])
    lines += [f"    return {joined};", "}", ""]
    return "\n".join(lines)


def table_changes(label: str, old: dict, new: dict) -> list[tuple[str, str]]:
    changes = [("breaking", f"{label} {name} was removed") for name in old if name not in new]
    changes += [("breaking", f"{label} {name} changed from {old[name]} to {new[name]}")
                for name in old if name in new and old[name] != new[name]]
    return changes + [("additive", f"{label} {name} was added") for name in new if name not in old]


def core_changes(old: dict, new: dict) -> list[tuple[str, str]]:
    changes = table_changes("macro", old["macros"], new["macros"])
    changes += table_changes("callback", old["callbacks"], new["callbacks"])
    changes += table_changes("function", old["functions"], new["functions"])
    for name, values in old["enums"].items():
        if name not in new["enums"]:
            changes.append(("breaking", f"enum {name} was removed"))
        else:
            changes += table_changes(f"{name} value", values, new["enums"][name])
    for name, struct in old["structs"].items():
        if name not in new["structs"]:
            changes.append(("breaking", f"struct {name} was removed"))
            continue
        before = [(field["name"], field["type"]) for field in struct["fields"]]
        after = [(field["name"], field["type"]) for field in new["structs"][name]["fields"]]
        if after[:len(before)] != before:
            changes.append(("breaking", f"struct {name} no longer starts with its recorded fields"))
        elif after != before:
            changes.append(("additive", f"struct {name} gained fields at its end"))
        elif struct != new["structs"][name]:
            changes.append(("additive", f"struct {name} has a new layout; consumers must rebuild"))
    for kind in ("enums", "structs"):
        changes += [("additive", f"{kind[:-1]} {name} was added")
                    for name in new[kind] if name not in old[kind]]
    return changes


def product_changes(old: dict, new: dict) -> list[tuple[str, str]]:
    changes = table_changes("exit status", old["exit_statuses"], new["exit_statuses"])
    changes += table_changes("schema", old["schemas"], new["schemas"])
    changes += table_changes("provider", old["providers"], new["providers"])
    for name, before in old["commands"].items():
        after = new["commands"].get(name)
        if after is None:
            changes.append(("breaking", f"command {name} was removed"))
            continue
        known = {*before["required"], *before["optional"]}
        accepted = {*after["required"], *after["optional"]}
        changes += [("breaking", f"{name} no longer accepts {item}") for item in sorted(known - accepted)]
        changes += [("breaking", f"{name} now requires {item}")
                    for item in after["required"] if item not in before["required"]]
        changes += [("additive", f"{name} accepts {item}")
                    for item in sorted(accepted - known) if item not in after["required"]]
        changes += [("additive", f"{name} no longer requires {item}")
                    for item in before["required"] if item in after["optional"]]
    return changes + [("additive", f"command {name} was added")
                      for name in new["commands"] if name not in old["commands"]]


def semantic(version: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version)
    if match is None:
        raise BaselineError(f"{version!r} is not a MAJOR.MINOR.PATCH version")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def version_allows(level: str, old: str, new: str) -> bool:
    before, after = semantic(old), semantic(new)
    if level == "none":
        return after >= before
    # Before 1.0 a minor step may break; from 1.0 only a major step may.
    if level == "breaking" and before[0] >= 1:
        return after[0] > before[0]
    return after[:2] > before[:2]


def compare(old: dict, new: dict) -> tuple[list[str], list[str]]:
    report, failures = [], []
    for surface, changes in (("core", core_changes(old["core"], new["core"])),
                             ("product", product_changes(old["product"], new["product"]))):
        before, after = old[surface]["version"], new[surface]["version"]
        level = LEVELS[max((LEVELS.index(kind) for kind, _ in changes), default=0)]
        report.append(f"{surface} {before} to {after}: {level}")
        report += [f"  {kind}: {text}" for kind, text in changes]
        if not version_allows(level, before, after):
            failures.append(f"{surface}: a change classed {level} needs a larger version step "
                            f"than {before} to {after}")
    return report, failures


def load(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or value.get("schema") != SCHEMA_VERSION:
        raise BaselineError(f"{path} is not a {SCHEMA_VERSION} baseline")
    return value


def missing_from_archive(root: Path) -> list[str]:
    listed = set((root / "Makefile.am").read_text(encoding="utf-8").split())
    present = [path.relative_to(root).as_posix() for folder in ARCHIVED
               for path in sorted((root / folder).iterdir()) if path.is_file()]
    return [path for path in [*present, *ARCHIVED_FILES] if path not in listed]


def render(baseline: dict) -> str:
    return json.dumps(baseline, indent=2) + "\n"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("record", "check"):
        command = commands.add_parser(name)
        command.add_argument("--evo", type=Path, required=True, help="an installed evo executable")
        command.add_argument("--root", type=Path, default=ROOT)
        command.add_argument("--clang", default="clang")
        command.add_argument("--cc", default="cc")
    command = commands.add_parser("compare")
    command.add_argument("old", type=Path)
    command.add_argument("new", type=Path)
    given = parser.parse_args(arguments)
    try:
        if given.action == "compare":
            report, failures = compare(load(given.old), load(given.new))
            print("\n".join(report))
        else:
            root = given.root.resolve()
            baseline = measure(root, given.clang, given.cc, given.evo.resolve())
            written = {BASELINE: render(baseline), ABI_TEST: abi_test(baseline["core"])}
            if given.action == "record":
                for name, text in written.items():
                    (root / name).write_text(text, encoding="utf-8")
                return 0
            recorded = load(root / BASELINE)
            failures = [f"{name} does not match the source tree; run record and review the change"
                        for name, text in written.items()
                        if (root / name).read_text(encoding="utf-8") != text]
            if recorded != baseline:
                print("\n".join(compare(recorded, baseline)[0]))
            failures += [f"{path} is not in the release archive (EXTRA_DIST)"
                         for path in missing_from_archive(root)]
    except (BaselineError, OSError, KeyError, json.JSONDecodeError,
            subprocess.TimeoutExpired) as error:
        failures = [str(error)]
    for failure in failures:
        print(f"stability baseline: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
