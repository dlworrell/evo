#!/usr/bin/env python3
"""Build, test and security-check REA's vendored third-party engines.

EVO ADR-0049 Amendment 1; docs/engineering/REA-ENGINES-CI.md. Everything is
driven by ``tools/rea_engines/engines.toml``: one entry per engine under
``rea/third_party/``. The workflow ``.github/workflows/rea-engines.yml`` only
calls the commands below, so an engine is added by adding a manifest entry.

Commands:

    validate                     check the manifest; print problems (exit 0 unless it cannot be read)
    plan                         print GitHub Actions outputs: whether to run, and the matrices
    setup ENGINE [--no-system]   toolchains and system packages the manifest pins for ENGINE;
                                 --no-system skips system_setup (system packages)
    check ENGINE CHECK           run one check and write its result JSON
                                 (CHECK: build, test, audit, hostile, fuzz:<target>)
    codeql-config ENGINE LANG    print the CodeQL configuration for one analysis
    codeql-build ENGINE LANG     run the manual build command for one CodeQL analysis
    codeql-report ENGINE LANG    turn CodeQL SARIF into a result JSON
    expected                     print every (engine, check) the manifest expects
    issues --report R --out DIR [--run-url URL]
                                 write one Markdown issue body per engine with findings
                                 (the first line is the title)
    aggregate                    combine result JSONs into report.json, report.md and the exit status

Every result is ``pass``, ``finding`` or ``indeterminate`` (Catylist ADR-0007
§2.3). A check that cannot run, or whose evidence is missing, is
indeterminate, never a pass. Known skips and known failures stay in the report
with their reasons.

``aggregate`` exits 0 in ``report-only`` mode whatever the results are, and in
``enforce`` mode exits 1 unless every expected check passed. It exits 2 when
the manifest itself cannot be read. Standard library only (Python 3.11+).
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import resource
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EVO / "tools" / "ci_security"))

import osv  # noqa: E402
import seclists  # noqa: E402

MANIFEST = HERE / "engines.toml"
UPSTREAM = EVO / "rea" / "UPSTREAM.json"
PASS, FINDING, INDETERMINATE = "pass", "finding", "indeterminate"
STATUSES = (PASS, FINDING, INDETERMINATE)
MODES = ("report-only", "enforce")
CHECK_ORDER = ("manifest", "build", "test", "audit", "codeql", "hostile", "fuzz")
LOCKFILE_NAMES = {
    "Cargo.lock", "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock",
    "bun.lockb", "uv.lock", "poetry.lock", "Pipfile.lock", "pdm.lock", "gradle.lockfile", "flake.lock",
    "go.sum", "Gemfile.lock", "composer.lock", "build.gradle", "build.gradle.kts", "pom.xml",
}
REQUIREMENTS = re.compile(r"requirements[^/]*\.txt$")
AUDITORS = ("cargo-audit", "npm", "pnpm", "osv-uv", "osv-requirements", "osv-gradle", "none")
SEVERE = {"high", "critical"}
RELEVANT = ("rea/third_party/", "rea/UPSTREAM.json", "tools/rea_engines/", "tools/ci_security/seclists.json",
            ".github/workflows/rea-engines.yml")
TAIL = 4000


class ManifestError(Exception):
    """engines.toml cannot be read or is structurally wrong."""


# --------------------------------------------------------------------------- manifest


def load_manifest(path: Path = MANIFEST) -> dict:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ManifestError(f"cannot read {path}: {exc}") from exc
    if data.get("schema") != "evo.rea-engines.v1":
        raise ManifestError("schema must be evo.rea-engines.v1")
    if data.get("mode") not in MODES:
        raise ManifestError(f"mode must be one of {', '.join(MODES)}")
    engines = data.get("engines")
    if not isinstance(engines, list) or not engines:
        raise ManifestError("the manifest lists no engines")
    names = set()
    for engine in engines:
        name = engine.get("name")
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in names:
            raise ManifestError(f"engine names must be unique lowercase slugs: {name!r}")
        names.add(name)
        path = str(engine.get("path", ""))
        if not path.startswith("rea/third_party/") or ".." in path.split("/"):
            raise ManifestError(f"{name}: path must be under rea/third_party/")
        for item in engine.get("fuzz", []):
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(item.get("name", ""))):
                raise ManifestError(f"{name}: fuzz target names must be lowercase slugs")
        for item in engine.get("lockfiles", []):
            if item.get("audit") not in AUDITORS:
                raise ManifestError(f"{name}: {item.get('path')}: audit must be one of {', '.join(AUDITORS)}")
    data.setdefault("defaults", {})
    return data


def engine_by_name(manifest: dict, name: str) -> dict:
    for engine in manifest["engines"]:
        if engine["name"] == name:
            return engine
    raise ManifestError(f"no engine named {name!r} in the manifest")


def default(manifest: dict, key: str, fallback):
    return manifest.get("defaults", {}).get(key, fallback)


def engine_dir(engine: dict) -> Path:
    return EVO / engine["path"]


def upstream_record(engine: dict) -> dict | None:
    try:
        record = json.loads(UPSTREAM.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    for item in record.get("vendored_submodules", []):
        if item.get("path") == engine.get("upstream_record"):
            return item
    return None


def vendored(engine: dict) -> bool:
    """True when the engine's source is in the tree, not only a README or licence."""
    root = engine_dir(engine)
    if not root.is_dir():
        return False
    names = {p.name for p in root.iterdir()}
    return bool(names - {"README.md", "LICENSE", "LICENSE.md", "NOTICE"})


def tracked_files(root: Path) -> list[str]:
    """Files under root, relative to it: git's list when available, else a walk."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", "."], capture_output=True,
                             check=True, timeout=120).stdout
        files = [f for f in out.decode("utf-8", "surrogateescape").split("\0") if f]
        if files:
            return sorted(files)
    except (OSError, subprocess.SubprocessError):
        pass
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def discovered_lockfiles(engine: dict) -> list[str]:
    root = engine_dir(engine)
    return [f for f in tracked_files(root)
            if (Path(f).name in LOCKFILE_NAMES or REQUIREMENTS.search(f))
            and "/node_modules/" not in f"/{f}"]


def problems(manifest: dict, engine: dict) -> list[str]:
    """Configuration problems that make the engine's results indeterminate."""
    found: list[str] = []
    root = engine_dir(engine)
    if not vendored(engine):
        found.append(f"source is not vendored at {engine['path']} (only a README or licence is present)")
        return found
    if upstream_record(engine) is None:
        found.append(f"rea/UPSTREAM.json has no vendored_submodules entry for {engine.get('upstream_record')!r}")
    toolchain = engine.get("toolchain", {})
    pin = root / "rust-toolchain.toml"
    if pin.is_file():
        try:
            channel = tomllib.loads(pin.read_text(encoding="utf-8")).get("toolchain", {}).get("channel")
        except tomllib.TOMLDecodeError:
            channel = None
        if channel != toolchain.get("rust"):
            found.append(f"toolchain.rust {toolchain.get('rust')!r} differs from rust-toolchain.toml ({channel!r})")
    declared = {item["path"] for item in engine.get("lockfiles", [])}
    for path in discovered_lockfiles(engine):
        if path not in declared:
            found.append(f"lockfile or build file {path} is not listed in engines.toml, so it is not audited")
    for path in sorted(declared):
        if not (root / path).is_file():
            found.append(f"listed lockfile {path} does not exist")
    for key in ("build", "tests"):
        if not engine.get(key):
            found.append(f"no {key} declared")
    return found


def expected_checks(engine: dict) -> list[str]:
    checks = ["manifest", "build", "test", "audit"]
    checks += [f"codeql:{item['language']}" for item in engine.get("codeql", [])]
    if engine.get("hostile"):
        checks.append("hostile")
    checks += [f"fuzz:{item['name']}" for item in engine.get("fuzz", [])]
    return checks


# --------------------------------------------------------------------------- results


@dataclass
class Result:
    engine: str
    check: str
    status: str = INDETERMINATE
    summary: str = ""
    items: list[dict] = field(default_factory=list)
    known: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    duration_seconds: float = 0.0
    log: str = ""

    def as_dict(self) -> dict:
        return {"schema": "evo.rea-engines.result.v1", "engine": self.engine, "check": self.check,
                "status": self.status, "summary": self.summary, "items": self.items, "known": self.known,
                "notes": self.notes, "duration_seconds": round(self.duration_seconds, 1), "log": self.log}


def result_file(results: Path, engine: str, check: str) -> Path:
    return results / engine / (check.replace(":", "__") + ".json")


def write_result(results: Path, result: Result) -> Path:
    target = result_file(results, result.engine, result.check)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result.as_dict(), indent=2) + "\n", encoding="utf-8")
    print(f"{result.engine} {result.check}: {result.status} - {result.summary}")
    return target


def read_result(results: Path, engine: str, check: str) -> dict | None:
    try:
        data = json.loads(result_file(results, engine, check).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if data.get("status") in STATUSES else None


def combine(statuses: list[str]) -> str:
    if FINDING in statuses:
        return FINDING
    if INDETERMINATE in statuses or not statuses:
        return INDETERMINATE
    return PASS


# --------------------------------------------------------------------------- commands


@dataclass
class Run:
    returncode: int | None
    timed_out: bool
    seconds: float
    output: str
    maxrss_kib: int = 0


def work_dir() -> Path:
    path = Path(os.environ.get("REA_ENGINES_WORK") or Path(tempfile.gettempdir()) / "rea-engines")
    path.mkdir(parents=True, exist_ok=True)
    return path


def placeholders(engine: dict, results: Path, **extra: str) -> dict[str, str]:
    work = work_dir()
    values = {
        "evo": str(EVO),
        "engine": str(engine_dir(engine)),
        "cargo_target": str(work / "target" / engine["name"]),
        "results": str(results / engine["name"]),
        "ghidra": str(work / "ghidra" / engine.get("toolchain", {}).get("ghidra", {}).get("directory", "ghidra")),
        "work": str(work),
    }
    values.update(extra)
    return values


def expand(text: str, values: dict[str, str]) -> str:
    return re.sub(r"\{([a-z_]+)\}", lambda m: values.get(m.group(1), m.group(0)), text)


def engine_env(engine: dict, results: Path) -> dict[str, str]:
    env = dict(os.environ)
    values = placeholders(engine, results)
    toolchain = engine.get("toolchain", {})
    env["CARGO_TARGET_DIR"] = values["cargo_target"]
    env["CARGO_TERM_COLOR"] = "never"
    env["CARGO_INCREMENTAL"] = "0"
    # Debug info off keeps the debug target small enough for a hosted runner;
    # overflow checks and debug assertions stay on.
    env.setdefault("CARGO_PROFILE_DEV_DEBUG", "0")
    env.setdefault("CARGO_PROFILE_TEST_DEBUG", "0")
    env["RUST_BACKTRACE"] = "1"
    env["INSTA_UPDATE"] = "no"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if toolchain.get("rust"):
        env["RUSTUP_TOOLCHAIN"] = toolchain["rust"]
    if toolchain.get("python"):
        env["UV_PYTHON"] = toolchain["python"]
        env["UV_PROJECT_ENVIRONMENT"] = str(work_dir() / "venv" / engine["name"])
    if toolchain.get("ghidra"):
        env["GHIDRA_INSTALL_DIR"] = values["ghidra"]
    env["REA_ENGINES_RESULTS"] = values["results"]
    return env


def run_command(command: str | list[str], *, cwd: Path, env: dict[str, str], timeout: float,
                log: Path | None = None, limit_as_bytes: int | None = None, split_stderr: bool = False,
                capture_limit: int = 4_000_000) -> Run:
    """Run a command in its own process group with a hard timeout, recording peak RSS.

    ``output`` is stdout and stderr together, unless ``split_stderr`` is set:
    then it is stdout alone, and stderr only goes to the log.
    """
    argv = ["bash", "-o", "pipefail", "-c", command] if isinstance(command, str) else list(command)

    def preexec() -> None:
        os.setsid()
        if limit_as_bytes:
            resource.setrlimit(resource.RLIMIT_AS, (limit_as_bytes, limit_as_bytes))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    start = time.monotonic()
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=out,
                                    stderr=err if split_stderr else subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, preexec_fn=preexec)
        except OSError as exc:
            return Run(None, False, 0.0, f"cannot start {argv[0]}: {exc}")
        timed_out = False
        while True:
            pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
            if pid:
                break
            if time.monotonic() - start > timeout:
                timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                _, status, usage = os.wait4(proc.pid, 0)
                break
            time.sleep(0.01)
        proc.returncode = os.waitstatus_to_exitcode(status)
        try:  # reap anything the command left in its process group
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
    if log:
        with log.open("ab") as sink:
            sink.write(stdout)
            sink.write(stderr)
    text = stdout[-capture_limit:].decode("utf-8", "replace")
    return Run(proc.returncode, timed_out, time.monotonic() - start, text, int(usage.ru_maxrss or 0))


def json_document(text: str) -> dict | None:
    """The first JSON object in a tool's stdout."""
    start = text.find("{")
    while start >= 0:
        try:
            data, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            start = text.find("{", start + 1)
            continue
        if isinstance(data, dict):
            return data
        start = text.find("{", start + 1)
    return None


def tail(text: str, size: int = TAIL) -> str:
    return text[-size:]


# --------------------------------------------------------------------------- setup


def setup(manifest: dict, engine: dict, system: bool = True) -> int:
    """Install what engines.toml pins for this engine; actions provide node, python, java and gradle."""
    toolchain = engine.get("toolchain", {})
    env = dict(os.environ)
    steps: list[str] = []
    for key in ("rust", "rust_nightly"):
        if toolchain.get(key):
            steps.append(f"rustup toolchain install {shlex.quote(toolchain[key])} --profile minimal --no-self-update")
    if system and toolchain.get("system_setup"):
        steps.append(toolchain["system_setup"])
    for step in steps:
        print(f"$ {step}", flush=True)
        done = subprocess.run(["bash", "-o", "pipefail", "-c", step], cwd=engine_dir(engine), env=env)
        if done.returncode:
            print(f"setup step failed ({done.returncode}): {step}", file=sys.stderr)
            return 1
    if toolchain.get("ghidra"):
        try:
            install_archive(toolchain["ghidra"], work_dir() / "ghidra")
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            print(f"Ghidra setup failed: {exc}", file=sys.stderr)
            return 1
    return 0


def install_archive(spec: dict, dest: Path) -> Path:
    """Download a pinned zip, refuse a digest mismatch, and unpack it once."""
    target = dest / spec["directory"]
    if (target / ".rea-engines-sha256").is_file() and \
            (target / ".rea-engines-sha256").read_text().strip() == spec["sha256"]:
        return target
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / (spec["sha256"] + ".zip")
    if not archive.is_file() or sha256_file(archive) != spec["sha256"]:
        partial = archive.with_suffix(".partial")
        request = urllib.request.Request(spec["url"], headers={"User-Agent": "evo-rea-engines/1"})
        with urllib.request.urlopen(request, timeout=600) as reply, partial.open("wb") as out:  # pinned url
            shutil.copyfileobj(reply, out, 1 << 20)
        actual = sha256_file(partial)
        if actual != spec["sha256"]:
            partial.unlink()
            raise ValueError(f"{spec['url']}: SHA-256 {actual} does not match the pinned {spec['sha256']}")
        partial.replace(archive)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            name = member.filename
            if name.startswith("/") or ".." in Path(name).parts:
                raise ValueError(f"unsafe path in archive: {name}")
        bundle.extractall(dest)
    for path in target.rglob("*"):
        if path.is_file() and (path.suffix in {".sh", ""} and path.parent.name in {"support", "gradle", "bin"}):
            path.chmod(path.stat().st_mode | 0o111)
    (target / ".rea-engines-sha256").write_text(spec["sha256"] + "\n")
    return target


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# --------------------------------------------------------------------------- build


def check_build(manifest: dict, engine: dict, results: Path) -> Result:
    result = Result(engine["name"], "build")
    values = placeholders(engine, results)
    log = results / engine["name"] / "build.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    command = expand(engine["build"]["command"], values)
    timeout = 60 * engine["build"].get("timeout_minutes", default(manifest, "build_timeout_minutes", 45))
    run = run_command(command, cwd=engine_dir(engine), env=engine_env(engine, results), timeout=timeout, log=log)
    result.duration_seconds, result.log = run.seconds, log.name
    result.items.append({"command": command, "exit": run.returncode, "seconds": round(run.seconds, 1)})
    if run.timed_out:
        result.summary = f"build timed out after {timeout // 60} min"
    elif run.returncode == 0:
        result.status, result.summary = PASS, f"built from source in {run.seconds:.0f} s"
    else:
        result.summary = f"build failed (exit {run.returncode}); see {log.name}"
        result.notes.append(tail(run.output))
    return result


# --------------------------------------------------------------------------- tests


_CARGO_RESULT = re.compile(r"test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored")
_CARGO_FAILED = re.compile(r"^test (.+) \.\.\. FAILED$", re.M)


def parse_cargo(output: str) -> dict:
    passed = failed = ignored = 0
    failures: list[str] = []
    for m in _CARGO_RESULT.finditer(output):
        passed += int(m.group(2))
        failed += int(m.group(3))
        ignored += int(m.group(4))
    failures = _CARGO_FAILED.findall(output)
    return {"passed": passed, "failed": failed, "ignored": ignored, "failures": sorted(set(failures)),
            "runs": len(_CARGO_RESULT.findall(output))}


def parse_junit(paths: list[Path]) -> dict:
    passed = failed = skipped = 0
    failures: list[str] = []
    for path in paths:
        root = ET.parse(path).getroot()  # noqa: S314 - produced by the test run just executed
        for case in root.iter("testcase"):
            ident = f"{case.get('classname', '')}::{case.get('name', '')}"
            if case.find("failure") is not None or case.find("error") is not None:
                failed += 1
                failures.append(ident)
            elif case.find("skipped") is not None:
                skipped += 1
            else:
                passed += 1
    return {"passed": passed, "failed": failed, "ignored": skipped, "failures": sorted(failures),
            "runs": len(paths)}


def known_reason(engine: dict, test_id: str) -> str | None:
    for item in engine.get("known_failures", []):
        if fnmatch.fnmatchcase(test_id, item["pattern"]):
            return item["reason"]
    return None


def check_test(manifest: dict, engine: dict, results: Path) -> Result:
    result = Result(engine["name"], "test")
    build = read_result(results, engine["name"], "build")
    if not build or build["status"] != PASS:
        result.summary = "not run: the build did not pass"
        return result
    statuses: list[str] = []
    summaries: list[str] = []
    for suite in engine.get("tests", []):
        status, summary = run_suite(manifest, engine, results, suite, result)
        statuses.append(status)
        summaries.append(f"{suite['name']}: {summary}")
    result.status = combine(statuses)
    result.summary = "; ".join(summaries)
    return result


def run_suite(manifest: dict, engine: dict, results: Path, suite: dict, result: Result) -> tuple[str, str]:
    name = suite["name"]
    values = placeholders(engine, results)
    log = results / engine["name"] / f"test-{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    command = expand(suite["command"], values)
    timeout = 60 * suite.get("timeout_minutes", default(manifest, "test_timeout_minutes", 60))
    run = run_command(command, cwd=engine_dir(engine), env=engine_env(engine, results), timeout=timeout, log=log)
    result.duration_seconds += run.seconds
    result.log = log.name
    item = {"suite": name, "command": command, "exit": run.returncode, "seconds": round(run.seconds, 1)}
    result.items.append(item)
    if run.timed_out:
        return INDETERMINATE, f"timed out after {timeout // 60} min"
    fmt = suite.get("format", "cargo")
    if fmt == "none":
        expected = suite.get("expected_tests")
        if expected == 0 and run.returncode == 0:
            result.known.append({"suite": name, "kind": "no tests", "reason": suite.get("expected_tests_reason", "")})
            return PASS, f"no upstream tests ({suite.get('expected_tests_reason', '')})"
        return INDETERMINATE, f"exit {run.returncode}"
    try:
        if fmt == "cargo":
            counts = parse_cargo(run.output if run.output else log.read_text("utf-8", "replace"))
        elif fmt == "junit":
            pattern = expand(suite.get("junit", "{results}/junit-*.xml"), values)
            files = sorted(Path("/").glob(pattern.lstrip("/"))) if pattern.startswith("/") else \
                sorted(engine_dir(engine).glob(pattern))
            if not files:
                return INDETERMINATE, f"no JUnit results at {pattern} (exit {run.returncode}); see {log.name}"
            counts = parse_junit(files)
        else:
            return INDETERMINATE, f"unknown test format {fmt!r}"
    except (OSError, ET.ParseError) as exc:
        return INDETERMINATE, f"cannot read test results: {exc}"
    item.update({k: counts[k] for k in ("passed", "failed", "ignored")})
    total = counts["passed"] + counts["failed"]
    known = []
    unknown = []
    for test_id in counts["failures"]:
        reason = known_reason(engine, test_id)
        (known if reason else unknown).append((test_id, reason))
    for test_id, reason in known:
        result.known.append({"suite": name, "kind": "known failure", "test": test_id, "reason": reason})
    for test_id in unknown:
        result.items.append({"suite": name, "failed_test": test_id[0]})
    described = f"{counts['passed']} passed, {counts['failed']} failed ({len(known)} known), {counts['ignored']} ignored"
    if counts["failed"] and not counts["failures"]:
        return FINDING, described + f"; failing test names not parsed, see {log.name}"
    if unknown:
        return FINDING, described
    if total == 0:
        if suite.get("expected_tests") == 0 and run.returncode == 0:
            result.known.append({"suite": name, "kind": "no tests", "reason": suite.get("expected_tests_reason", "")})
            return PASS, f"0 tests, as expected ({suite.get('expected_tests_reason', '')})"
        return INDETERMINATE, f"no tests ran (exit {run.returncode}); see {log.name}"
    if run.returncode != 0 and not known:
        result.notes.append(tail(run.output))
        return INDETERMINATE, described + f"; but the command exited {run.returncode}, see {log.name}"
    return PASS, described


# --------------------------------------------------------------------------- audits


def check_audit(manifest: dict, engine: dict, results: Path) -> Result:
    result = Result(engine["name"], "audit")
    start = time.monotonic()
    statuses: list[str] = []
    root = engine_dir(engine)
    declared = {item["path"] for item in engine.get("lockfiles", [])}
    for path in discovered_lockfiles(engine):
        if path not in declared:
            statuses.append(INDETERMINATE)
            result.items.append({"lockfile": path, "status": INDETERMINATE,
                                 "summary": "not listed in engines.toml, so not audited"})
    for spec in engine.get("lockfiles", []):
        status, summary, details = audit_one(manifest, engine, results, spec)
        statuses.append(status)
        entry = {"lockfile": spec["path"], "tool": spec["audit"], "status": status, "summary": summary,
                 "advisories": details}
        if spec.get("known"):
            entry["known"] = spec["known"]
            result.known.append({"kind": "known audit findings", "lockfile": spec["path"], "reason": spec["known"]})
        if spec["audit"] == "none":
            result.known.append({"kind": "not audited", "lockfile": spec["path"], "reason": spec.get("reason", "")})
        result.items.append(entry)
    status, summary, details = audit_commits(engine)
    statuses.append(status)
    result.items.append({"lockfile": "(upstream commit)", "tool": "osv-commit", "status": status,
                         "summary": summary, "advisories": details})
    result.status = combine(statuses)
    counts = {s: sum(1 for i in result.items if i.get("status") == s) for s in STATUSES}
    result.summary = (f"{len(result.items)} audited: {counts[FINDING]} with findings, "
                      f"{counts[INDETERMINATE]} indeterminate, {counts[PASS]} clean")
    result.duration_seconds = time.monotonic() - start
    return result


def audit_one(manifest: dict, engine: dict, results: Path, spec: dict) -> tuple[str, str, list[dict]]:
    tool = spec["audit"]
    lock = engine_dir(engine) / spec["path"]
    timeout = 60 * default(manifest, "audit_timeout_minutes", 20)
    env = engine_env(engine, results)
    try:
        if tool == "none":
            return PASS, f"not audited: {spec.get('reason', 'no auditor')}", []
        if tool == "cargo-audit":
            return audit_cargo(lock, env, timeout)
        if tool == "npm":
            return audit_npm(lock, env, timeout)
        if tool == "pnpm":
            return audit_pnpm(lock, env, timeout)
        if tool == "osv-uv":
            return audit_osv(uv_packages(lock), "PyPI")
        if tool == "osv-requirements":
            return audit_osv(requirement_pins(lock), "PyPI")
        if tool == "osv-gradle":
            return audit_gradle(engine, results, spec, env, timeout)
    except osv.OsvError as exc:
        return INDETERMINATE, str(exc), []
    except (OSError, ValueError, KeyError, json.JSONDecodeError, tomllib.TOMLDecodeError) as exc:
        return INDETERMINATE, f"{tool} could not be read: {exc}", []
    return INDETERMINATE, f"unknown auditor {tool}", []


def audit_cargo(lock: Path, env: dict, timeout: float) -> tuple[str, str, list[dict]]:
    run = run_command(["cargo", "audit", "--json", "--file", str(lock)], cwd=lock.parent, env=env,
                      timeout=timeout, split_stderr=True)
    data = json_document(run.output)
    if run.timed_out or not data or "vulnerabilities" not in data:
        return INDETERMINATE, f"cargo audit gave no report (exit {run.returncode}): {tail(run.output, 400)}", []
    vulns = (data.get("vulnerabilities") or {}).get("list") or []
    details = [{"id": v["advisory"]["id"], "package": v["package"]["name"], "version": v["package"]["version"],
                "severity": (v["advisory"].get("cvss") and "cvss " + str(v["advisory"]["cvss"])) or "unrated",
                "title": v["advisory"].get("title", "")} for v in vulns]
    warnings = data.get("warnings") or {}
    notes = {kind: len(items) for kind, items in warnings.items() if items}
    extra = f"; warnings {notes}" if notes else ""
    if vulns:
        return FINDING, f"{len(vulns)} vulnerable crate version(s){extra}", details
    return PASS, f"no vulnerabilities{extra}", details


def audit_npm(lock: Path, env: dict, timeout: float) -> tuple[str, str, list[dict]]:
    run = run_command(["npm", "audit", "--package-lock-only", "--audit-level=high", "--json"],
                      cwd=lock.parent, env=env, timeout=timeout, split_stderr=True)
    return npm_style(run, "npm")


def audit_pnpm(lock: Path, env: dict, timeout: float) -> tuple[str, str, list[dict]]:
    version = "8.15.2"
    package = lock.parent / "package.json"
    if package.is_file():
        declared = json.loads(package.read_text(encoding="utf-8")).get("packageManager", "")
        if declared.startswith("pnpm@"):
            version = declared.split("@", 1)[1].split("+", 1)[0]
    run = run_command(["npx", "--yes", f"pnpm@{version}", "audit", "--audit-level=high", "--json"],
                      cwd=lock.parent, env=env, timeout=timeout, split_stderr=True)
    status, summary, details = npm_style(run, f"pnpm {version}")
    return status, summary, details


def npm_style(run: Run, tool: str) -> tuple[str, str, list[dict]]:
    if run.timed_out:
        return INDETERMINATE, f"{tool} audit timed out", []
    data = json_document(run.output)
    if not data or "metadata" not in data:
        return INDETERMINATE, f"{tool} audit gave no report (exit {run.returncode}): {tail(run.output, 400)}", []
    counts = (data["metadata"].get("vulnerabilities") or {})
    details: list[dict] = []
    for name, item in (data.get("vulnerabilities") or {}).items():  # npm 7+
        if item.get("severity") in SEVERE:
            details.append({"package": name, "severity": item["severity"], "range": item.get("range", "")})
    for item in (data.get("advisories") or {}).values():  # pnpm and npm 6
        if item.get("severity") in SEVERE:
            details.append({"package": item.get("module_name"), "severity": item["severity"],
                            "id": item.get("github_advisory_id") or item.get("url"), "title": item.get("title", "")})
    severe = int(counts.get("high", 0)) + int(counts.get("critical", 0))
    described = ", ".join(f"{counts.get(k, 0)} {k}" for k in ("critical", "high", "moderate", "low"))
    if severe:
        return FINDING, f"{tool}: {described}", details
    return PASS, f"{tool}: {described}", details


def uv_packages(lock: Path) -> list[tuple[str, str]]:
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    out = []
    for package in data.get("package", []):
        source = package.get("source") or {}
        if "registry" in source and package.get("version"):
            out.append((package["name"], package["version"]))
    return sorted(set(out))


def requirement_pins(path: Path) -> list[tuple[str, str]]:
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].split(";", 1)[0].strip()
        m = re.fullmatch(r"([A-Za-z0-9_.\-]+)(\[[^\]]*\])?\s*==\s*([A-Za-z0-9_.+!\-]+)", line)
        if m:
            out.append((m.group(1), m.group(3)))
    return sorted(set(out))


def audit_osv(packages: list[tuple[str, str]], ecosystem: str) -> tuple[str, str, list[dict]]:
    if not packages:
        return INDETERMINATE, "no pinned packages found to query", []
    queries = [{"package": {"name": n, "ecosystem": ecosystem}, "version": v} for n, v in packages]
    records = osv.query(queries)
    details: list[dict] = []
    for (name, version), vulns in zip(packages, records):
        for record in vulns:
            details.append({"package": name, "version": version, "id": record.get("id"),
                            "aliases": record.get("aliases", [])[:3], "severity": osv.rate(record),
                            "summary": (record.get("summary") or "")[:160]})
    severe = [d for d in details if d["severity"] in SEVERE]
    others = len(details) - len(severe)
    described = f"OSV ({ecosystem}): {len(packages)} packages, {len(severe)} high/critical, {others} other advisories"
    return (FINDING if severe else PASS), described, details


_GRADLE_DEP = re.compile(r"[-\\+]--- ([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+):([^\s()]+)(?: -> ([^\s()]+))?")


def parse_gradle_dependencies(text: str) -> list[tuple[str, str]]:
    out = set()
    for m in _GRADLE_DEP.finditer(text):
        version = m.group(4) or m.group(3)
        if version and not version.startswith("{"):
            out.add((f"{m.group(1)}:{m.group(2)}", version))
    return sorted(out)


def audit_gradle(engine: dict, results: Path, spec: dict, env: dict, timeout: float) -> tuple[str, str, list[dict]]:
    values = placeholders(engine, results)
    base = expand(spec.get("gradle_command", "./gradlew --no-daemon -q"), values)
    text = ""
    for configuration in spec.get("configurations", ["runtimeClasspath"]):
        run = run_command(f"{base} dependencies --configuration {shlex.quote(configuration)}",
                          cwd=engine_dir(engine), env=env, timeout=timeout, split_stderr=True)
        if run.returncode != 0:
            return INDETERMINATE, f"gradle dependencies --configuration {configuration} failed: {tail(run.output, 600)}", []
        text += run.output
    packages = parse_gradle_dependencies(text)
    if not packages:
        if "No dependencies" in text:
            return PASS, "Gradle resolves no external dependencies", []
        return INDETERMINATE, "Gradle printed no resolvable dependencies", []
    return audit_osv(packages, "Maven")


def audit_commits(engine: dict) -> tuple[str, str, list[dict]]:
    """Ask OSV about the vendored upstream commit (and pinned platform commits)."""
    queries = []
    record = upstream_record(engine)
    if record:
        queries.append(("upstream", record["commit"]))
    ghidra = engine.get("toolchain", {}).get("ghidra")
    if ghidra and ghidra.get("commit"):
        queries.append(("ghidra", ghidra["commit"]))
    if not queries:
        return INDETERMINATE, "no upstream commit recorded in rea/UPSTREAM.json", []
    try:
        found = osv.query([{"commit": commit} for _, commit in queries])
    except osv.OsvError as exc:
        return INDETERMINATE, str(exc), []
    details = [{"source": label, "commit": commit, "id": v.get("id"), "severity": osv.rate(v),
                "summary": (v.get("summary") or "")[:160]}
               for (label, commit), vulns in zip(queries, found) for v in vulns]
    severe = [d for d in details if d["severity"] in SEVERE]
    described = f"OSV by commit ({', '.join(f'{l} {c[:12]}' for l, c in queries)}): {len(details)} advisories, {len(severe)} high/critical"
    return (FINDING if severe else PASS), described, details


# --------------------------------------------------------------------------- hostile input


def corpus_inputs(manifest: dict, lines_per_list: int) -> list[tuple[str, bytes, bool]]:
    """(name, bytes, whole_list) for every pinned list and an even sample of its lines.

    The lists are those tools/ci_security/seclists.json tags with the manifest's
    ``seclists_check``. Each is read from the fetched corpus (``SECLISTS_DIR`` or
    the default cache) and checked against its SHA-256. Raises
    seclists.CorpusError when any is missing or differs: the caller reports
    indeterminate, never a pass.
    """
    pinned = seclists.load_manifest(EVO / manifest.get("seclists", "tools/ci_security/seclists.json"))
    check = manifest.get("seclists_check", "rea-engines")
    entries = [entry for entry in pinned.lists if check in entry.checks]
    if not entries:
        raise seclists.CorpusError(f"no SecLists list is tagged for the {check!r} check")
    root = seclists.corpus_dir(pinned)
    data: dict[str, bytes] = {}
    for entry in entries:
        try:
            body = (root / entry.path).read_bytes()
        except OSError as exc:
            raise seclists.CorpusError(
                f"{entry.path} is not fetched ({exc}); run python3 tools/ci_security/seclists.py fetch") from exc
        if hashlib.sha256(body).hexdigest() != entry.sha256:
            raise seclists.CorpusError(f"{entry.path} does not match its pinned SHA-256")
        data[entry.use] = body
    inputs: list[tuple[str, bytes, bool]] = []
    for use in sorted(data):
        body = data[use]
        inputs.append((f"{use}.whole", body, True))
        lines = [line for line in body.split(b"\n") if line.strip()]
        if not lines:
            continue
        count = min(lines_per_list, len(lines))
        step = len(lines) / count
        for k in range(count):
            index = int(k * step)
            inputs.append((f"{use}.{index:05d}", lines[index].rstrip(b"\r"), False))
    return inputs


_PANIC = re.compile(r"panicked at|thread '.*' panicked|RUST_BACKTRACE=")
_ALLOC = re.compile(r"memory allocation of \d+ bytes failed|MemoryError|OutOfMemoryError|Cannot allocate memory")
_SANITIZER = re.compile(r"(Address|Memory|Undefined|Thread)Sanitizer|stack overflow|Segmentation fault")


def classify(returncode: int | None, timed_out: bool, output: str, maxrss_kib: int, limit_mib: int) -> str | None:
    """The finding kind for one hostile-input run, or None when the engine handled it."""
    if timed_out:
        return "hang"
    if maxrss_kib > limit_mib * 1024 or _ALLOC.search(output):
        return "unbounded memory"
    if _PANIC.search(output):
        return "panic"
    if _SANITIZER.search(output):
        return "crash"
    if returncode is not None and returncode < 0:
        return f"crash (signal {-returncode})"
    if returncode not in (None, 0) and "Traceback (most recent call last)" in output:
        return "unhandled exception"
    return None


def signature(kind: str, output: str) -> str:
    for pattern in (r"panicked at [^\n]+", r"thread '[^']*' panicked[^\n]*", r"\n(\w+(?:Error|Exception)[^\n]*)\n?$",
                    r"memory allocation of \d+ bytes failed"):
        m = re.search(pattern, output)
        if m:
            text = re.sub(r"0x[0-9a-f]+|\d{4,}", "#", m.group(m.lastindex or 0).strip())
            return f"{kind}: {text[:200]}"
    return kind


def check_hostile(manifest: dict, engine: dict, results: Path) -> Result:
    result = Result(engine["name"], "hostile")
    build = read_result(results, engine["name"], "build")
    if not build or build["status"] != PASS:
        result.summary = "not run: the build did not pass"
        return result
    lines = default(manifest, "hostile_lines_per_list", 200)
    try:
        inputs = corpus_inputs(manifest, lines)
    except (seclists.CorpusError, OSError) as exc:
        result.summary = f"SecLists corpus unavailable: {exc}"
        return result
    start = time.monotonic()
    statuses = []
    summaries = []
    for target in engine.get("hostile", []):
        status, summary = run_hostile_target(manifest, engine, results, target, inputs, result)
        statuses.append(status)
        summaries.append(f"{target['name']}: {summary}")
    result.status = combine(statuses)
    result.summary = "; ".join(summaries)
    result.duration_seconds = time.monotonic() - start
    return result


def run_hostile_target(manifest: dict, engine: dict, results: Path, target: dict,
                       inputs: list[tuple[str, bytes, bool]], result: Result) -> tuple[str, str]:
    per_input = target.get("input_timeout_seconds", default(manifest, "hostile_input_timeout_seconds", 20))
    limit = target.get("memory_limit_mib", default(manifest, "hostile_memory_limit_mib", 1024))
    budget = 60 * target.get("timeout_minutes", default(manifest, "hostile_timeout_minutes", 40))
    selected = [i for i in inputs if i[2]] if target.get("whole_lists_only") else inputs
    env = engine_env(engine, results)
    crash_dir = results / engine["name"] / "hostile" / target["name"]
    started = time.monotonic()
    findings: dict[str, dict] = {}
    ran = accepted = 0
    with tempfile.TemporaryDirectory(prefix=f"rea-hostile-{target['name']}-") as tmp:
        tmpdir = Path(tmp)
        if target.get("batch"):
            batch = tmpdir / "inputs"
            batch.mkdir()
            for name, data, _ in selected:
                (batch / (name + target.get("suffix", ""))).write_bytes(data)
            values = placeholders(engine, results, inputs_dir=str(batch), scratch=str(tmpdir / "scratch"),
                                  input_timeout=str(per_input))
            argv = [expand(a, values) for a in target["command"]]
            run = run_command(argv, cwd=engine_dir(engine), env=env, timeout=budget,
                              limit_as_bytes=4 * limit * 1024 * 1024)
            ran, outcome = batch_outcomes(run, limit, findings, crash_dir, batch)
            if outcome:
                return INDETERMINATE, outcome
            accepted = ran
        else:
            for name, data, _ in selected:
                if time.monotonic() - started > budget:
                    return INDETERMINATE, f"budget of {budget // 60} min ran out after {ran} of {len(selected)} inputs"
                path = tmpdir / (name + target.get("suffix", ""))
                path.write_bytes(data)
                scratch = tmpdir / "scratch"
                values = placeholders(engine, results, input=str(path), scratch=str(scratch))
                argv = [expand(a, values) for a in target["command"]]
                run = run_command(argv, cwd=engine_dir(engine), env=env, timeout=per_input,
                                  limit_as_bytes=4 * limit * 1024 * 1024)
                ran += 1
                accepted += run.returncode == 0
                if run.returncode is None:
                    return INDETERMINATE, f"cannot start the target: {run.output}"
                kind = classify(run.returncode, run.timed_out, run.output, run.maxrss_kib, limit)
                if kind:
                    record_finding(findings, kind, run.output, name, data, crash_dir, run)
                path.unlink(missing_ok=True)
                shutil.rmtree(scratch, ignore_errors=True)
    for item in findings.values():
        result.items.append({"target": target["name"], **item})
    total = sum(f["count"] for f in findings.values())
    summary = (f"{ran} inputs from {len({n.split('.')[0] for n, _, _ in selected})} SecLists lists; "
               f"{total} failing input(s) in {len(findings)} distinct signature(s)")
    if ran == 0:
        return INDETERMINATE, "no input was run"
    if accepted == 0:
        # Failing every input the same way is how a broken command line or a
        # broken build looks, not evidence about the parser. Any signatures are
        # kept in the items for triage.
        return INDETERMINATE, (f"the target exited non-zero on all {ran} inputs"
                               f"{f' ({len(findings)} signature(s), first: {next(iter(findings))})' if findings else ''}; "
                               "the command or the build is likely broken")
    summary += f"; {accepted} exited 0"
    return (FINDING if findings else PASS), summary


def record_finding(findings: dict, kind: str, output: str, name: str, data: bytes, crash_dir: Path,
                   run: Run | None) -> None:
    key = signature(kind, output)
    entry = findings.setdefault(key, {"signature": key, "kind": kind, "count": 0, "inputs": [], "excerpt": ""})
    entry["count"] += 1
    if len(entry["inputs"]) < 5:
        entry["inputs"].append(name)
        crash_dir.mkdir(parents=True, exist_ok=True)
        (crash_dir / name).write_bytes(data)
    if not entry["excerpt"]:
        entry["excerpt"] = tail(output, 1500)
        if run is not None:
            entry["exit"] = run.returncode
            entry["maxrss_mib"] = run.maxrss_kib // 1024


def batch_outcomes(run: Run, limit: int, findings: dict, crash_dir: Path, batch: Path) -> tuple[int, str]:
    """Read the JSON lines an in-process harness prints, one per input."""
    ran = 0
    last_started = None
    last_finished = True  # whether the most recent `start` got its `done`
    for line in run.output.splitlines():
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("event") == "start":
            last_started = event.get("input")
            last_finished = False
            continue
        if event.get("event") != "done":
            continue
        ran += 1
        name = str(event.get("input"))
        if last_started is not None and name == str(last_started):
            last_finished = True
        kind = event.get("finding")
        if not kind and int(event.get("rss_growth_kib", 0)) > limit * 1024:
            kind = "unbounded memory"
        if kind:
            data = (batch / name).read_bytes() if (batch / name).is_file() else b""
            record_finding(findings, kind, str(event.get("detail", "")), name, data, crash_dir, None)
    if run.timed_out or run.returncode != 0:
        if last_started and not last_finished:
            # A `start` with no matching `done`: the input the harness was on.
            name = str(last_started)
            data = (batch / name).read_bytes() if (batch / name).is_file() else b""
            kind = "hang" if run.timed_out else classify(run.returncode, False, run.output, 0, limit) or \
                f"harness exit {run.returncode}"
            record_finding(findings, kind, run.output, name, data, crash_dir, run)
            return ran, ""
        if ran:
            # Every started input finished; the harness failed in teardown or
            # the budget ran out between inputs. No input is to blame.
            how = "timed out" if run.timed_out else f"exited {run.returncode}"
            return ran, f"harness {how} after its last input finished: {tail(run.output, 600)}"
        return ran, f"harness failed before any input (exit {run.returncode}): {tail(run.output, 600)}"
    return ran, ""


# --------------------------------------------------------------------------- fuzzing


def check_fuzz(manifest: dict, engine: dict, results: Path, target_name: str) -> Result:
    result = Result(engine["name"], f"fuzz:{target_name}")
    spec = next((f for f in engine.get("fuzz", []) if f["name"] == target_name), None)
    if spec is None:
        result.summary = f"no fuzz target {target_name!r} in engines.toml"
        return result
    out = results / engine["name"] / "fuzz" / target_name
    out.mkdir(parents=True, exist_ok=True)
    try:
        seeds = fuzz_seeds(manifest, out / "seeds")
    except (seclists.CorpusError, OSError) as exc:
        result.summary = f"SecLists seed corpus unavailable: {exc}"
        return result
    if spec["kind"] == "cargo-afl":
        return fuzz_afl(engine, results, spec, seeds, out, result)
    if spec["kind"] == "atheris":
        return fuzz_atheris(engine, results, spec, seeds, out, result)
    result.summary = f"unknown fuzz kind {spec['kind']!r}"
    return result


def fuzz_seeds(manifest: dict, dest: Path) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    for name, data, whole in corpus_inputs(manifest, 8):
        (dest / name).write_bytes(data[:64 * 1024] if whole else data)
    return dest


def fuzz_afl(engine: dict, results: Path, spec: dict, seeds: Path, out: Path, result: Result) -> Result:
    env = engine_env(engine, results)
    nightly = engine.get("toolchain", {}).get("rust_nightly")
    if not nightly:
        result.summary = "toolchain.rust_nightly is not pinned"
        return result
    env["RUSTUP_TOOLCHAIN"] = nightly
    tools = work_dir() / "tools"
    env["PATH"] = f"{tools / 'bin'}{os.pathsep}{env['PATH']}"
    env["CARGO_TARGET_DIR"] = str(work_dir() / "target" / f"{engine['name']}-fuzz-{spec['name']}")
    env.update({"AFL_NO_UI": "1", "AFL_SKIP_CPUFREQ": "1", "AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES": "1",
                "AFL_NO_AFFINITY": "1", "AFL_SKIP_CRASHES": "1", "AFL_BENCH_UNTIL_CRASH": "0"})
    log = out / "fuzz.log"
    cwd = engine_dir(engine) / spec.get("directory", ".")
    steps = [
        f"command -v cargo-afl >/dev/null && cargo afl --version | grep -q {shlex.quote(spec['tool_version'])} || "
        f"cargo install cargo-afl --version {shlex.quote(spec['tool_version'])} --locked --root {shlex.quote(str(tools))}",
        "cargo afl config --build --force",
        "cargo afl build --release --locked",
    ]
    start = time.monotonic()
    for step in steps:
        run = run_command(step, cwd=cwd, env=env, timeout=40 * 60, log=log)
        if run.returncode != 0:
            result.summary = f"fuzz setup failed: {step.split('||')[-1].strip()} (exit {run.returncode})"
            result.notes.append(tail(run.output))
            result.duration_seconds = time.monotonic() - start
            return result
    findings = out / "afl"
    shutil.rmtree(findings, ignore_errors=True)
    binary = Path(env["CARGO_TARGET_DIR"]) / "release" / spec.get("binary", "fuzz")
    seconds = int(spec.get("seconds", 600))
    run = run_command(["cargo", "afl", "fuzz", "-V", str(seconds), "-i", str(seeds), "-o", str(findings),
                       "--", str(binary)], cwd=cwd, env=env, timeout=seconds + 600, log=log)
    result.duration_seconds = time.monotonic() - start
    stats = parse_afl_stats(findings / "default" / "fuzzer_stats")
    crashes = sorted(p for p in (findings / "default" / "crashes").glob("id:*")) if findings.exists() else []
    hangs = sorted(p for p in (findings / "default" / "hangs").glob("id:*")) if findings.exists() else []
    result.items.append({"stats": {k: stats.get(k) for k in ("execs_done", "execs_per_sec", "corpus_count",
                                                            "saved_crashes", "saved_hangs", "run_time",
                                                            "bitmap_cvg")}})
    for path in crashes + hangs:
        result.items.append({"kind": "crash" if path in crashes else "hang",
                             "input": str(path.relative_to(results / engine["name"]))})
    for bulky in (findings / "default" / "queue", findings / "default" / ".synced", seeds):
        shutil.rmtree(bulky, ignore_errors=True)
    execs = int(stats.get("execs_done", "0") or 0)
    if execs == 0:
        result.summary = f"AFL++ ran no executions (exit {run.returncode}); see fuzz/{spec['name']}/fuzz.log"
        result.notes.append(tail(run.output))
        return result
    result.summary = (f"AFL++ {seconds} s: {execs} executions, {len(crashes)} crash(es), {len(hangs)} hang(s), "
                      f"coverage {stats.get('bitmap_cvg', '?')}")
    result.status = FINDING if crashes or hangs else PASS
    return result


def parse_afl_stats(path: Path) -> dict:
    stats: dict[str, str] = {}
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                stats[key.strip()] = value.strip()
    except OSError:
        pass
    return stats


def fuzz_atheris(engine: dict, results: Path, spec: dict, seeds: Path, out: Path, result: Result) -> Result:
    env = engine_env(engine, results)
    seconds = int(spec.get("seconds", 600))
    artifacts = out / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    corpus = out / "corpus"
    shutil.rmtree(corpus, ignore_errors=True)
    shutil.copytree(seeds, corpus)
    log = out / "fuzz.log"
    command = ["uv", "run", "--no-sync", "python", spec["script"], f"-max_total_time={seconds}",
               "-timeout=20", "-rss_limit_mb=2048", f"-artifact_prefix={artifacts}/", "-print_final_stats=1",
               str(corpus)]
    run = run_command(command, cwd=engine_dir(engine), env=env, timeout=seconds + 600, log=log)
    result.duration_seconds = run.seconds
    shutil.rmtree(corpus, ignore_errors=True)
    shutil.rmtree(seeds, ignore_errors=True)
    produced = sorted(p for p in artifacts.iterdir() if p.is_file())
    execs = re.findall(r"stat::number_of_executed_units:\s*(\d+)", run.output)
    done = re.findall(r"#(\d+)\s+DONE", run.output)
    count = int(execs[-1]) if execs else (int(done[-1]) if done else 0)
    for path in produced:
        result.items.append({"kind": path.name.split("-", 1)[0], "input": str(path.relative_to(results / engine["name"]))})
    if produced:
        excerpt = re.search(r"(=== Uncaught Python exception: ===.*?)(?:\n\n|$)", run.output, re.S)
        result.notes.append(tail(excerpt.group(1) if excerpt else run.output, 3000))
        result.status = FINDING
        result.summary = f"atheris: {len(produced)} failing input(s) after {count} executions"
        return result
    if run.timed_out or run.returncode != 0 or count == 0:
        result.summary = f"atheris did not complete (exit {run.returncode}, {count} executions); see fuzz/{spec['name']}/fuzz.log"
        result.notes.append(tail(run.output))
        return result
    result.status = PASS
    result.summary = f"atheris {seconds} s: {count} executions, no failing input"
    return result


# --------------------------------------------------------------------------- CodeQL


def codeql_spec(engine: dict, language: str) -> dict:
    for item in engine.get("codeql", []):
        if item["language"] == language:
            return item
    raise ManifestError(f"{engine['name']} has no CodeQL entry for {language}")


def codeql_config(engine: dict, language: str) -> str:
    spec = codeql_spec(engine, language)
    lines = [f"name: rea-engines {engine['name']} {language}", "queries:", "  - uses: security-extended"]
    if spec.get("paths_ignore"):
        lines.append("paths-ignore:")
        lines += [f"  - {json.dumps(p)}" for p in spec["paths_ignore"]]
    return "\n".join(lines) + "\n"


def codeql_report(engine: dict, language: str, sarif_dir: Path, outcome: str, results: Path) -> Result:
    import sarif_gate  # tools/ci_security, EVO ADR-0049

    result = Result(engine["name"], f"codeql:{language}")
    files = sorted(sarif_dir.glob("*.sarif")) if sarif_dir.is_dir() else []
    if outcome != "success" or not files:
        result.summary = f"CodeQL analysis did not complete (outcome {outcome}, {len(files)} SARIF file(s))"
        return result
    try:
        found = []
        for path in files:
            found += sarif_gate.results(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        result.summary = f"CodeQL SARIF unusable: {exc}"
        return result
    severe = [r for r in found if r["severity"] is not None and r["severity"] >= sarif_gate.THRESHOLD]
    for r in sorted(severe, key=lambda r: (-(r["severity"] or 0), r["path"], r["line"] or 0))[:200]:
        result.items.append({"path": f"{engine['path']}/{r['path']}", "line": r["line"], "rule": r["rule"],
                             "severity": r["severity"], "message": r["message"]})
    rules: dict[str, int] = {}
    for r in found:
        rules[r["rule"]] = rules.get(r["rule"], 0) + 1
    result.notes.append("results by rule: " + ", ".join(f"{k} {v}" for k, v in sorted(rules.items())))
    result.status = FINDING if severe else PASS
    result.summary = (f"{len(found)} result(s), {len(severe)} at security severity "
                      f"{sarif_gate.THRESHOLD} or higher")
    return result


# --------------------------------------------------------------------------- plan and aggregate


def changed_files(base: str, head: str) -> list[str] | None:
    try:
        out = subprocess.run(["git", "diff", "--name-only", f"{base}...{head}"], cwd=EVO, capture_output=True,
                             text=True, check=True, timeout=120).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return [line for line in out.splitlines() if line]


def plan(manifest: dict, event: str, base_ref: str, base: str, head: str) -> dict:
    run, reason = True, f"{event} event"
    if event == "pull_request" and base_ref not in ("main", "fitment"):
        changed = changed_files(base, head) if base and head else None
        if changed is None:
            reason = "pull request: the change could not be computed, so every check runs"
        elif any(path.startswith(RELEVANT) for path in changed):
            reason = f"pull request into {base_ref} changes engine sources, the manifest or this workflow"
        else:
            run, reason = False, (f"pull request into {base_ref} changes nothing under rea/third_party/, "
                                  "rea/UPSTREAM.json, tools/rea_engines/, the SecLists pins or this workflow")
    engines, codeql, fuzz = [], [], []
    for engine in manifest["engines"]:
        if not vendored(engine):
            continue
        toolchain = engine.get("toolchain", {})
        lockfiles = sorted({str(Path(engine["path"]) / item["path"]) for item in engine.get("lockfiles", [])
                            if item["path"].endswith("Cargo.lock")})
        common = {
            "engine": engine["name"], "path": engine["path"],
            "rust": toolchain.get("rust", ""), "node": str(toolchain.get("node", "")),
            "python": str(toolchain.get("python", "")), "uv": str(toolchain.get("uv", "")),
            "java": str(toolchain.get("java", "")), "gradle": str(toolchain.get("gradle", "")),
            "ghidra": "true" if toolchain.get("ghidra") else "",
            "cargo_locks": "\n".join(lockfiles),
        }
        engines.append(common)
        for item in engine.get("codeql", []):
            codeql.append({**common, "language": item["language"], "build_mode": item.get("build_mode", "none")})
        for item in engine.get("fuzz", []):
            fuzz.append({**common, "target": item["name"], "kind": item["kind"],
                         "rust_nightly": toolchain.get("rust_nightly", "")})
    return {"run": "true" if run else "false", "reason": reason, "mode": manifest["mode"],
            "engines": json.dumps(engines), "codeql": json.dumps(codeql), "fuzz": json.dumps(fuzz),
            "has_engines": "true" if engines else "false", "has_codeql": "true" if codeql else "false",
            "has_fuzz": "true" if fuzz else "false"}


def aggregate(manifest: dict, results: Path, out: Path, skipped_reason: str | None = None) -> dict:
    report = {"schema": "evo.rea-engines.report.v1", "mode": manifest["mode"], "engines": [],
              "skipped": skipped_reason}
    for engine in manifest["engines"]:
        record = upstream_record(engine) or {}
        entry = {"engine": engine["name"], "path": engine["path"], "commit": record.get("commit"),
                 "repository": record.get("repository"), "checks": []}
        issues = problems(manifest, engine)
        for check in expected_checks(engine):
            if skipped_reason:
                data = {"check": check, "status": "skipped", "summary": skipped_reason}
            elif check == "manifest":
                data = {"check": check, "status": INDETERMINATE if issues else PASS,
                        "summary": "; ".join(issues) if issues else "manifest entry matches the vendored tree",
                        "items": [{"problem": p} for p in issues]}
            elif not vendored(engine):
                data = {"check": check, "status": INDETERMINATE, "summary": "source is not vendored yet"}
            else:
                data = read_result(results, engine["name"], check) or {
                    "check": check, "status": INDETERMINATE,
                    "summary": "no result: the job did not run, failed before reporting, or was cancelled"}
            data.setdefault("check", check)
            entry["checks"].append(data)
        entry["status"] = "skipped" if skipped_reason else combine([c["status"] for c in entry["checks"]])
        report["engines"].append(entry)
    statuses = [c["status"] for e in report["engines"] for c in e["checks"]]
    report["counts"] = {s: statuses.count(s) for s in (*STATUSES, "skipped")}
    report["status"] = "skipped" if skipped_reason else combine(statuses)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / "report.md").write_text(markdown(report), encoding="utf-8")
    return report


ICON = {PASS: "pass", FINDING: "**finding**", INDETERMINATE: "*indeterminate*", "skipped": "skipped"}


def cell(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")[:300]


def markdown(report: dict) -> str:
    lines = ["## REA third-party engines", ""]
    if report.get("skipped"):
        lines += [f"Skipped: {report['skipped']}. The aggregate reports success.", ""]
        return "\n".join(lines) + "\n"
    counts = report["counts"]
    enforce = report["mode"] == "enforce"
    lines += [f"Mode **{report['mode']}**: " + (
        "this job fails unless every check passes." if enforce else
        "findings and indeterminate results are reported; they do not fail the run "
        "(ADR-0049 Amendment 1). See docs/engineering/REA-ENGINES-CI.md."), "",
        f"Overall: {ICON[report['status']]} ({counts[PASS]} pass, {counts[FINDING]} finding, "
        f"{counts[INDETERMINATE]} indeterminate)", ""]
    checks = sorted({c["check"] for e in report["engines"] for c in e["checks"]},
                    key=lambda c: (CHECK_ORDER.index(c.split(":")[0]) if c.split(":")[0] in CHECK_ORDER else 99, c))
    lines += ["| Engine | Commit | " + " | ".join(checks) + " |", "| --- | --- | " + " | ".join("---" for _ in checks) + " |"]
    for e in report["engines"]:
        by = {c["check"]: c["status"] for c in e["checks"]}
        lines.append(f"| {e['engine']} | `{(e.get('commit') or '?')[:12]}` | " +
                     " | ".join(ICON.get(by[c], by[c]) if c in by else "n/a" for c in checks) + " |")
    lines.append("")
    for e in report["engines"]:
        lines += [f"### {e['engine']} ({ICON[e['status']]})", "", "| Check | Result | Summary | Time |",
                  "| --- | --- | --- | --- |"]
        for c in e["checks"]:
            seconds = c.get("duration_seconds")
            lines.append(f"| {c['check']} | {ICON.get(c['status'], c['status'])} | {cell(c.get('summary', ''))} | "
                         f"{'' if seconds is None else f'{seconds:.0f} s'} |")
        known = [k for c in e["checks"] for k in c.get("known", [])]
        if known:
            lines += ["", "Known skips and known failures (kept visible, never dropped):", ""]
            seen = set()
            for k in known:
                text = f"- {k.get('kind')}: {k.get('test') or k.get('lockfile') or k.get('suite') or ''} — {k.get('reason', '')}"
                if text not in seen:
                    seen.add(text)
                    lines.append(cell(text) if len(text) < 300 else text[:300])
            if len(seen) > 40:
                lines = lines[:len(lines) - len(seen) + 40] + [f"- … {len(seen) - 40} more in report.json"]
        lines.append("")
    lines.append("Full details: the `rea-engines-report` artifact (report.json, per-check logs and failing inputs).")
    return "\n".join(lines) + "\n"


def issue_bodies(report: dict, out: Path, run_url: str) -> int:
    """One Markdown issue body per engine with findings; the first line is the title."""
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for engine in report.get("engines", []):
        findings = [c for c in engine.get("checks", []) if c.get("status") == FINDING]
        if not findings:
            continue
        commit = (engine.get("commit") or "unknown")[:12]
        lines = [f"# REA engine findings: {engine['engine']} at {commit}", "",
                 f"The REA engines workflow (docs/engineering/REA-ENGINES-CI.md) found issues in "
                 f"`{engine['path']}` (upstream {engine.get('repository')}, commit `{engine.get('commit')}`).",
                 "", f"Run: {run_url}" if run_url else "", ""]
        for check in findings:
            lines += [f"## {check['check']}", "", check.get("summary", ""), ""]
            for item in check.get("items", [])[:30]:
                lines.append("- " + cell(json.dumps(item, sort_keys=True)))
            lines.append("")
        lines.append("Fixes to vendored engines are REA-Local changes recorded in rea/LOCAL-CHANGES.md (ADR-0046 Amendment 1).")
        (out / f"{engine['engine']}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written += 1
    return written


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--results", type=Path, default=Path(os.environ.get("REA_ENGINES_RESULTS_ROOT", "rea-engines-results")))
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    p = sub.add_parser("plan")
    p.add_argument("--event", default=os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch"))
    p.add_argument("--base-ref", default="")
    p.add_argument("--base", default="")
    p.add_argument("--head", default="")
    p = sub.add_parser("setup")
    p.add_argument("engine")
    p.add_argument("--no-system", action="store_true", help="skip system_setup (system packages)")
    p = sub.add_parser("check")
    p.add_argument("engine")
    p.add_argument("check")
    for name in ("codeql-config", "codeql-build", "codeql-report"):
        p = sub.add_parser(name)
        p.add_argument("engine")
        p.add_argument("language")
        if name == "codeql-report":
            p.add_argument("--sarif", type=Path, required=True)
            p.add_argument("--outcome", required=True)
    sub.add_parser("expected")
    p = sub.add_parser("issues")
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--run-url", default="")
    p = sub.add_parser("aggregate")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--summary", type=Path)
    p.add_argument("--skipped", help="the run was skipped; report this reason as success")
    args = parser.parse_args(argv)
    try:
        manifest = load_manifest(args.manifest)
    except ManifestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.command == "validate":
        bad = 0
        for engine in manifest["engines"]:
            issues = problems(manifest, engine)
            for issue in issues:
                print(f"{engine['name']}: {issue}")
            bad += bool(issues)
        print(f"{len(manifest['engines'])} engine(s), {bad} with problems; mode {manifest['mode']}")
        return 0
    if args.command == "plan":
        for key, value in plan(manifest, args.event, args.base_ref, args.base, args.head).items():
            print(f"{key}={value}")
        return 0
    if args.command == "issues":
        written = issue_bodies(json.loads(args.report.read_text(encoding="utf-8")), args.out, args.run_url)
        print(f"{written} issue bod{'y' if written == 1 else 'ies'} written to {args.out}")
        return 0
    if args.command == "expected":
        for engine in manifest["engines"]:
            for check in expected_checks(engine):
                print(engine["name"], check)
        return 0
    if args.command == "aggregate":
        report = aggregate(manifest, args.results, args.out, args.skipped)
        text = markdown(report)
        if args.summary:
            with args.summary.open("a", encoding="utf-8") as stream:
                stream.write(text)
        print(text)
        if report["status"] in (PASS, "skipped"):
            return 0
        if manifest["mode"] == "enforce":
            print(f"::error::REA engine checks: {report['status']} (mode enforce)")
            return 1
        print(f"::warning::REA engine checks: {report['status']} (mode report-only; not failing the run)")
        return 0
    try:
        engine = engine_by_name(manifest, args.engine)
    except ManifestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.command == "setup":
        return setup(manifest, engine, system=not args.no_system)
    if args.command == "codeql-config":
        print(codeql_config(engine, args.language), end="")
        return 0
    if args.command == "codeql-build":
        spec = codeql_spec(engine, args.language)
        command = expand(spec.get("build_command", "true"), placeholders(engine, args.results))
        print(f"$ {command}", flush=True)
        return subprocess.run(["bash", "-o", "pipefail", "-c", command], cwd=engine_dir(engine),
                              env=engine_env(engine, args.results)).returncode
    if args.command == "codeql-report":
        write_result(args.results, codeql_report(engine, args.language, args.sarif, args.outcome, args.results))
        return 0
    check = args.check
    try:
        if check == "build":
            result = check_build(manifest, engine, args.results)
        elif check == "test":
            result = check_test(manifest, engine, args.results)
        elif check == "audit":
            result = check_audit(manifest, engine, args.results)
        elif check == "hostile":
            result = check_hostile(manifest, engine, args.results)
        elif check.startswith("fuzz:"):
            result = check_fuzz(manifest, engine, args.results, check.split(":", 1)[1])
        else:
            print(f"error: unknown check {check!r}", file=sys.stderr)
            return 2
    except Exception as exc:  # noqa: BLE001 - any failure of the runner is indeterminate, never a pass
        result = Result(engine["name"], check, INDETERMINATE, f"runner error: {type(exc).__name__}: {exc}")
    write_result(args.results, result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
