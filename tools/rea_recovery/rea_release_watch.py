#!/usr/bin/env python3
"""Track upstream REA's stable releases and re-ingest ``rea/`` at the latest one (EVO ADR-0046 Amendment 1).

The owner keeps ``rea/`` pinned to upstream's latest *stable* release. Upstream
(morluto/rea) releases with release-please: each published release is a tag
``rea-agents-MAJOR.MINOR.PATCH`` on the qualified commit, created only after the
npm package is published and verified. A SemVer pre-release
(``rea-agents-7.1.0-rc.1``) would be published to npm's ``next`` dist-tag and is
not stable; ``rea-release-attempt/<sha>`` refs and other tags are ignored.

``status`` resolves the latest stable tag with ``git ls-remote --tags`` and
compares it with ``rea/UPSTREAM.json`` (pinned commit) and ``rea/package.json``
(pinned version). With ``--gitlinks`` it also reads the tag's submodule
gitlinks (a blobless, depth-1 fetch) and reports which vendored submodules
would move.

``reingest`` rebuilds ``rea/`` at a tag the way ``rea_upstream.py record``
documents: upstream's tree plus every submodule at the tag's gitlinks, copied
as plain files without Git LFS objects or symbolic links. It then re-applies
EVO's local changes. A local change is the difference between ``rea/`` and the
recorded upstream tree (old pin and old submodule commits), file by file; each
changed file is three-way merged (base: old upstream, ours: ``rea/``, theirs:
new upstream) and attributed to the ``rea/LOCAL-CHANGES.md`` rows that list it:

- ``retired``: upstream now has exactly EVO's content (the row is dropped);
- ``applies``: upstream did not touch the file, or the merge is clean;
- ``conflict``: overlapping edits, a file one side removed, a binary file, or a
  lockfile that changed upstream (lockfiles are never text-merged: the pin must
  be re-resolved and re-audited against the new lockfile);
- ``kept``: a Divergences row; EVO keeps its state whatever upstream did;
- ``stale``: the row lists no path that differs from the old upstream.

A changed file no row lists is ``unrecorded`` and blocks, like a conflict.
With ``--apply`` and no blocking result, ``rea/`` is rewritten, re-recorded
(``UPSTREAM.json``) and retired rows are removed from ``LOCAL-CHANGES.md``.

Attribution is per file: rows that share a file (``package.json``) share its
result. ``tools/rea_recovery/README.md`` proposes per-row patches to lift that.

Standard library only; needs ``git`` on PATH. Network access only to the
upstream remote (and, for ``issue``/``verify-published``, the GitHub API via ``gh``).
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rea_upstream as ru  # noqa: E402

DEFAULT_REMOTE = "https://github.com/morluto/rea"
TAG_PREFIX = "rea-agents-"
_IDENT = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
TAG_RE = re.compile(rf"^rea-agents-(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-({_IDENT}))?(?:\+({_IDENT}))?$")
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
LOCKFILES = frozenset({"package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock",
                       "Cargo.lock", "uv.lock", "poetry.lock", "Pipfile.lock", "Gemfile.lock", "go.sum"})
ISSUE_MARKER = "<!-- evo:rea-release-watch -->"
BRANCH = "automation/rea-release"
# Blocking results: the job opens an issue instead of a pull request.
BLOCKING = frozenset({"conflict", "unrecorded"})


class WatchError(RuntimeError):
    pass


# --------------------------------------------------------------------------
# Tags and versions (pure)
# --------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Release:
    tag: str
    version: tuple[int, int, int]
    prerelease: str | None
    build: str | None
    commit: str

    @property
    def stable(self) -> bool:
        return self.prerelease is None and self.build is None

    @property
    def name(self) -> str:
        return self.tag[len(TAG_PREFIX):]


def parse_ls_remote(text: str) -> dict[str, str]:
    """``git ls-remote --tags`` output to {tag: commit}; a peeled ``^{}`` line wins (annotated tags)."""
    direct: dict[str, str] = {}
    peeled: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        sha, _, ref = line.partition("\t")
        if not ref.startswith("refs/tags/") or not re.fullmatch(r"[0-9a-f]{40}", sha.strip()):
            continue
        name = ref[len("refs/tags/"):].strip()
        if name.endswith("^{}"):
            peeled[name[:-3]] = sha.strip()
        else:
            direct[name] = sha.strip()
    direct.update(peeled)
    return direct


def parse_release(tag: str, commit: str) -> Release | None:
    match = TAG_RE.match(tag)
    if not match:
        return None
    major, minor, patch, pre, build = match.groups()
    return Release(tag, (int(major), int(minor), int(patch)), pre, build, commit)


def releases(tags: dict[str, str]) -> list[Release]:
    """Every ``rea-agents-*`` SemVer tag, oldest first; other tags are ignored."""
    found = [r for r in (parse_release(t, c) for t, c in tags.items()) if r]
    return sorted(found, key=lambda r: (r.version, r.prerelease is None, r.prerelease or "", r.tag))


def latest_stable(found: list[Release]) -> Release | None:
    stable = [r for r in found if r.stable]
    return max(stable, key=lambda r: r.version) if stable else None


def parse_version(text: str) -> tuple[int, int, int]:
    match = VERSION_RE.match(text.strip())
    if not match:
        raise WatchError(f"not a stable MAJOR.MINOR.PATCH version: {text!r}")
    return tuple(int(x) for x in match.groups())  # type: ignore[return-value]


def decide(pinned_commit: str, pinned_version: tuple[int, int, int], found: list[Release]) -> dict:
    """What the watch should do, given the pin and upstream's tags."""
    latest = latest_stable(found)
    pinned_tag = next((r.tag for r in found if r.commit == pinned_commit and r.stable), None)
    result = {
        "pinned_commit": pinned_commit,
        "pinned_version": ".".join(map(str, pinned_version)),
        "pinned_tag": pinned_tag,
        "latest_tag": latest.tag if latest else None,
        "latest_version": latest.name if latest else None,
        "latest_commit": latest.commit if latest else None,
        "major": False,
        "action": "none",
        "reason": "",
    }
    if latest is None:
        result["reason"] = "upstream has no stable rea-agents-* release tag"
    elif latest.commit == pinned_commit:
        result["reason"] = f"rea/ is pinned to {latest.tag}, the latest stable release"
    elif latest.version > pinned_version:
        result["action"] = "update"
        result["major"] = latest.version[0] > pinned_version[0]
        result["reason"] = f"{latest.tag} is newer than the pinned {result['pinned_version']}"
    elif latest.version == pinned_version:
        result["action"] = "repin"
        result["reason"] = (f"the pin {pinned_commit[:12]} carries version {result['pinned_version']} but is not "
                            f"its release tag {latest.tag} ({latest.commit[:12]}); re-pin to the tag")
    else:
        result["action"] = "ahead"
        result["reason"] = (f"the pinned version {result['pinned_version']} is newer than the latest stable "
                            f"release {latest.tag}; nothing to do until upstream releases it")
    return result


def submodule_changes(record: dict, gitlinks: list[dict]) -> list[dict]:
    """Submodules at a tag compared with UPSTREAM.json (vendored and not ingested)."""
    vendored = {v["path"]: v for v in record.get("vendored_submodules") or []}
    skipped = {s["path"]: s for s in record.get("submodules_not_ingested") or []}
    at_tag = {g["path"]: g for g in gitlinks}
    out = []
    for path in sorted(set(vendored) | set(skipped) | set(at_tag)):
        old = vendored.get(path) or skipped.get(path)
        new = at_tag.get(path)
        entry = {"path": path, "vendored": path in vendored or (path not in skipped),
                 "from": old["commit"] if old else None, "to": new["commit"] if new else None,
                 "repository": (new or {}).get("url") or (old or {}).get("repository") or (old or {}).get("url")}
        if old is None:
            entry["status"] = "added"
        elif new is None:
            entry["status"] = "removed"
        elif old["commit"] == new["commit"]:
            entry["status"] = "unchanged"
        else:
            entry["status"] = "changed"
        out.append(entry)
    return out


# --------------------------------------------------------------------------
# LOCAL-CHANGES.md rows (pure)
# --------------------------------------------------------------------------


@dataclasses.dataclass
class Row:
    kind: str  # "fix" (Local fixes) or "divergence"
    key: str  # commit(s) or path cell
    paths: list[str]
    reason: str
    line: str


def expand_paths(cell: str) -> list[str]:
    """``a/b/x.json, y.json`` lists ``a/b/x.json`` and ``a/b/y.json``: a bare name shares the first path's folder."""
    items = [p.strip().strip("`") for p in cell.split(",") if p.strip().strip("`")]
    if not items:
        return []
    folder = items[0].rsplit("/", 1)[0] + "/" if "/" in items[0] else ""
    return [p if "/" in p else folder + p for p in items]


def parse_local_changes(text: str) -> list[Row]:
    rows: list[Row] = []
    kind = None
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
            continue
        head = cells[0].lower()
        if head == "commit":
            kind = "fix"
            continue
        if head == "path":
            kind = "divergence"
            continue
        if kind == "fix" and len(cells) >= 3:
            rows.append(Row("fix", cells[0], expand_paths(cells[1]), cells[2], line))
        elif kind == "divergence" and len(cells) >= 3:
            rows.append(Row("divergence", cells[0], expand_paths(cells[0]), cells[2], line))
    return rows


def covers(row_path: str, path: str) -> bool:
    """A row path names one file, or with a trailing ``/`` every file under a folder."""
    return path == row_path or (row_path.endswith("/") and path.startswith(row_path))


def drop_rows(text: str, retired: list[Row]) -> str:
    gone = {r.line for r in retired}
    return "\n".join(line for line in text.split("\n") if line not in gone)


# --------------------------------------------------------------------------
# Three-way merge of one file (pure apart from git merge-file)
# --------------------------------------------------------------------------


@dataclasses.dataclass
class Side:
    data: bytes | None  # None: the file is absent
    executable: bool = False

    def same(self, other: "Side") -> bool:
        return self.data == other.data and (self.data is None or self.executable == other.executable)


@dataclasses.dataclass
class FileResult:
    path: str
    outcome: str  # retired | applies | conflict | kept | unrecorded
    reason: str
    result: Side | None = None  # what rea/<path> becomes (None: unchanged from new upstream)


def _merge_mode(base: Side, ours: Side, theirs: Side) -> bool | None:
    b, o, t = base.executable, ours.executable, theirs.executable
    if o == t:
        return o
    if b == t:
        return o
    if b == o:
        return t
    return None


def merge_text(base: bytes, ours: bytes, theirs: bytes) -> tuple[bytes, bool]:
    """``git merge-file``: (merged bytes, clean?)."""
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for name, data in (("ours", ours), ("base", base), ("theirs", theirs)):
            path = Path(tmp) / name
            path.write_bytes(data)
            paths.append(str(path))
        done = subprocess.run(["git", "merge-file", "-p", "--quiet", *paths], capture_output=True)
    if done.returncode < 0 or done.returncode > 127:
        raise WatchError(f"git merge-file failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout, done.returncode == 0


def merge_file(path: str, base: Side, ours: Side, theirs: Side, divergence: bool = False) -> FileResult:
    """Re-apply EVO's version of ``path`` (ours, relative to base) on top of new upstream (theirs)."""
    if ours.same(theirs):
        return FileResult(path, "retired", "upstream now has EVO's version", theirs)
    if divergence:
        note = "upstream did not change it" if base.same(theirs) else "upstream changed it; EVO keeps its state"
        return FileResult(path, "kept", f"divergence: {note}", ours)
    if base.same(theirs):
        return FileResult(path, "applies", "upstream did not change it", ours)
    if base.data is None:
        return FileResult(path, "conflict", "EVO added this file and upstream now adds a different one")
    if ours.data is None:
        return FileResult(path, "conflict", "EVO removed this file and upstream changed it")
    if theirs.data is None:
        return FileResult(path, "conflict", "EVO changed this file and upstream removed it")
    mode = _merge_mode(base, ours, theirs)
    if mode is None:
        return FileResult(path, "conflict", "EVO and upstream both changed the executable bit")
    if base.data == theirs.data:  # only the mode moved upstream
        return FileResult(path, "applies", "upstream changed only the mode", Side(ours.data, mode))
    if path.rsplit("/", 1)[-1] in LOCKFILES:
        return FileResult(path, "conflict", "lockfile changed upstream; re-resolve EVO's pin against the new "
                                            "lockfile and re-audit it")
    if any(b"\0" in d for d in (base.data, ours.data, theirs.data)):
        return FileResult(path, "conflict", "binary file changed on both sides")
    if base.data == ours.data:  # only the mode moved in EVO
        merged = Side(theirs.data, mode)
        return FileResult(path, "applies", "EVO changed only the mode", merged)
    data, clean = merge_text(base.data, ours.data, theirs.data)
    if not clean:
        return FileResult(path, "conflict", "EVO's edit overlaps upstream's changes")
    merged = Side(data, mode)
    if merged.same(theirs):
        return FileResult(path, "retired", "upstream already contains EVO's edit", theirs)
    return FileResult(path, "applies", "merged cleanly with upstream's changes", merged)


def classify_rows(rows: list[Row], files: dict[str, FileResult]) -> list[dict]:
    """Each row's status from the results of the files it lists."""
    out = []
    for row in rows:
        results = [r for p, r in sorted(files.items()) if any(covers(rp, p) for rp in row.paths)]
        if not results:
            status, detail = "stale", "no listed path differs from the old upstream"
        elif any(r.outcome == "conflict" for r in results):
            status = "conflict"
            detail = "; ".join(f"{r.path}: {r.reason}" for r in results if r.outcome == "conflict")
        elif row.kind == "divergence" and not all(r.outcome == "retired" for r in results):
            status, detail = "kept", "; ".join(f"{r.path}: {r.reason}" for r in results)
        elif all(r.outcome == "retired" for r in results):
            status, detail = "retired", "; ".join(f"{r.path}: {r.reason}" for r in results)
        else:
            status = "applies"
            detail = "; ".join(f"{r.path}: {r.reason}" for r in results)
        missing = [rp for rp in row.paths if not any(covers(rp, p) for p in files)]
        if missing and results:
            detail += f" (no local difference in {', '.join(missing)})"
        out.append({"kind": row.kind, "key": row.key, "paths": row.paths, "reason": row.reason,
                    "status": status, "detail": detail})
    return out


# --------------------------------------------------------------------------
# Git and trees (side effects)
# --------------------------------------------------------------------------


def git(repo: Path, *args: str, env_extra: dict | None = None) -> str:
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1", GIT_TERMINAL_PROMPT="0")
    env.update(env_extra or {})
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)
    if done.returncode != 0:
        raise WatchError(f"git {' '.join(args[:3])}: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def ls_remote_tags(remote: str) -> dict[str, str]:
    done = subprocess.run(["git", "ls-remote", "--tags", remote, f"refs/tags/{TAG_PREFIX}*"],
                          capture_output=True, text=True, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    if done.returncode != 0:
        raise WatchError(f"git ls-remote {remote}: {done.stderr.strip()}")
    return parse_ls_remote(done.stdout)


def shallow_fetch(remote: str, ref: str, dest: Path, checkout: bool = True) -> str:
    """Fetch one commit (a tag name or a full SHA) at depth 1 into ``dest``; returns the commit.

    Without ``checkout`` the fetch is blobless (trees only), enough to read gitlinks."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    git(dest, "init", "--quiet")
    git(dest, "remote", "add", "origin", remote)
    spec = ref if re.fullmatch(r"[0-9a-f]{40}", ref) else f"refs/tags/{ref}"
    args = ["fetch", "--quiet", "--depth", "1", "--no-tags"]
    if not checkout:
        args.append("--filter=blob:none")
    git(dest, *args, "origin", spec)
    if checkout:
        git(dest, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", "FETCH_HEAD")
    return git(dest, "rev-parse", "FETCH_HEAD^{commit}").strip()


def gitlinks(repo: Path, rev: str = "FETCH_HEAD") -> list[dict]:
    """Submodule pointers at ``rev`` with their .gitmodules URLs."""
    links = []
    for record in git(repo, "ls-tree", "-r", "-z", rev).split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, kind, sha = meta.split()
        if mode == "160000":
            links.append({"path": path, "commit": sha})
    if links:
        urls: dict[str, dict] = {}
        try:
            text = git(repo, "config", "--blob", f"{rev}:.gitmodules", "--get-regexp", r"^submodule\..*\.(path|url)$")
        except WatchError:
            text = ""
        for line in text.splitlines():
            key, value = line.split(" ", 1)
            name, field = key[len("submodule."):].rsplit(".", 1)
            urls.setdefault(name, {})[field] = value
        by_path = {e.get("path"): e.get("url") for e in urls.values()}
        for link in links:
            link["url"] = by_path.get(link["path"])
    return links


def _executable(path: Path) -> bool:
    return bool(path.stat().st_mode & stat.S_IXUSR)


def read_side(path: Path | None) -> Side:
    if path is None or not path.is_file() or path.is_symlink():
        return Side(None)
    return Side(path.read_bytes(), _executable(path))


@dataclasses.dataclass
class Composite:
    """An upstream REA tree with its vendored submodules, as plain files relative to rea/."""
    files: dict[str, Path]
    root: Path
    submodules: dict[str, Path]  # path -> checkout
    symlinks: list[str]
    clashes: list[str]  # upstream files in EVO-owned paths


def composite(checkout: Path, subs: dict[str, Path]) -> Composite:
    links: list[str] = []
    files, _ = ru.upstream_files(checkout, links)
    out = {f: checkout / f for f in files if not ru.evo_owned(f)}
    clashes = sorted(f for f in files if ru.evo_owned(f))
    for prefix, sub in subs.items():
        sub_links: list[str] = []
        tracked, _ = ru.upstream_files(sub, sub_links)
        lfs = set(ru.lfs_files(sub, tracked))
        for f in tracked:
            if f not in lfs:
                out[f"{prefix}/{f}"] = sub / f
    return Composite(out, checkout, subs, sorted(links), clashes)


def evo_tree(rea: Path) -> dict[str, Path]:
    return {f: rea / f for f in ru.evo_files(rea) if not ru.evo_owned(f) and (rea / f).is_file()}


def fetch_composite(remote: str, ref: str, work: Path, label: str, exclude: set[str],
                    cache: dict[tuple[str, str], Path],
                    only: set[str] | None = None) -> tuple[Composite, str, list[dict]]:
    """Check out REA at ``ref`` and its submodules at their gitlinks: all but ``exclude``, or ``only`` these."""
    main = work / label / "rea"
    commit = shallow_fetch(remote, ref, main)
    links = gitlinks(main, "HEAD")
    subs = {}
    for link in links:
        if link["path"] in exclude or (only is not None and link["path"] not in only):
            continue
        if not link.get("url"):
            raise WatchError(f"{link['path']}: no URL in .gitmodules at {ref}")
        key = (link["url"], link["commit"])
        if key not in cache:
            dest = work / "submodules" / f"{link['path'].replace('/', '_')}-{link['commit'][:12]}"
            shallow_fetch(link["url"], link["commit"], dest)
            cache[key] = dest
        subs[link["path"]] = cache[key]
    return composite(main, subs), commit, links


# --------------------------------------------------------------------------
# Re-ingest
# --------------------------------------------------------------------------


def under(path: str, folders: list[str]) -> bool:
    return any(path == f or path.startswith(f.rstrip("/") + "/") for f in folders)


def plan_reingest(rea: Path, base: Composite, new: Composite, local_text: str,
                  engines: list[str] | None = None) -> dict:
    """Merge every locally changed file and classify LOCAL-CHANGES rows. Writes nothing.

    ``engines`` are folders EVO vendors itself (UPSTREAM.json ``vendored_engines``): they are
    not part of REA's tree, so they are carried over unchanged and their rows are not merged."""
    engines = list(engines or [])
    rows = parse_local_changes(local_text)
    divergent = [p for r in rows if r.kind == "divergence" for p in r.paths]
    listed = [p for r in rows for p in r.paths]
    ours = {p: f for p, f in evo_tree(rea).items() if not under(p, engines)}
    changed = sorted(p for p in set(ours) | set(base.files)
                     if not read_side(ours.get(p)).same(read_side(base.files.get(p))))
    files: dict[str, FileResult] = {}
    for path in changed:
        result = merge_file(path, read_side(base.files.get(path)), read_side(ours.get(path)),
                            read_side(new.files.get(path)), divergence=any(covers(d, path) for d in divergent))
        if not any(covers(p, path) for p in listed) and result.outcome != "retired":
            result = FileResult(path, "unrecorded", "changed in rea/ but listed in no LOCAL-CHANGES row "
                                                    f"(would have been: {result.outcome})", result.result)
        files[path] = result
    row_results = classify_rows(rows, files)
    for row, result in zip(rows, row_results):
        if row.paths and all(under(p, engines) for p in row.paths):
            result["status"] = "carried"
            result["detail"] = ("inside an engine EVO vendors itself; carried over unchanged. Re-check the "
                                "engine's pin at the new release")
    structural = []
    upstream_in_engines = sorted(p for p in new.files if under(p, engines))
    if upstream_in_engines:
        structural.append(f"upstream now has files inside a vendored engine's folder: "
                          f"{', '.join(upstream_in_engines[:5])}")
    if new.symlinks:
        structural.append(f"upstream has symbolic links outside submodules, which are not ingested: "
                          f"{', '.join(new.symlinks[:5])}")
    if new.clashes:
        structural.append(f"upstream now has files in EVO-owned paths: {', '.join(new.clashes[:5])}")
    blocking = (any(f.outcome in BLOCKING for f in files.values())
                or any(r["status"] == "conflict" for r in row_results) or bool(structural))
    return {"files": files, "rows": row_results, "structural": structural, "blocking": blocking,
            "rows_parsed": rows, "engines": engines}


def _write(path: Path, side: Side) -> None:
    if side.data is None:
        if path.exists() or path.is_symlink():
            path.unlink()
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        path.unlink()
    path.write_bytes(side.data)
    path.chmod(0o755 if side.executable else 0o644)


def apply_reingest(rea: Path, new: Composite, plan: dict, repository: str, now: dt.datetime) -> dict:
    """Rewrite rea/ as the new upstream tree, record it, then re-apply the local changes."""
    if plan["blocking"]:
        raise WatchError("refusing to apply a re-ingest with conflicts")
    engines = plan.get("engines") or []
    previous = ru.load(rea)
    for rel in ru.evo_files(rea):
        if ru.evo_owned(rel) or under(rel, engines):
            continue
        target = rea / rel
        if target.is_file() or target.is_symlink():
            target.unlink()
    for directory in sorted((d for d in rea.rglob("*") if d.is_dir()), key=lambda d: len(d.parts), reverse=True):
        rel = directory.relative_to(rea).as_posix() + "/"
        if not ru.evo_owned(rel) and not under(rel.rstrip("/"), engines) and not any(directory.iterdir()):
            directory.rmdir()
    for rel, src in new.files.items():
        _write(rea / rel, read_side(src))
    data = ru.record(new.root, repository, rea, now, dict(new.submodules))
    if previous.get("vendored_engines") and not data.get("vendored_engines"):
        data["vendored_engines"] = previous["vendored_engines"]  # EVO's own engines are not REA's to re-record
        (rea / "UPSTREAM.json").write_text(ru.dumps(data) + "\n", encoding="utf-8")
    for result in plan["files"].values():
        if result.outcome in ("applies", "kept") and result.result is not None:
            _write(rea / result.path, result.result)
    retired = [r for r, res in zip(plan["rows_parsed"], plan["rows"]) if res["status"] == "retired"]
    local = rea / "LOCAL-CHANGES.md"
    if retired and local.is_file():
        local.write_text(drop_rows(local.read_text(encoding="utf-8"), retired), encoding="utf-8")
    return data


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------


def changelog_url(remote: str, tag: str) -> str:
    base = remote[:-4] if remote.endswith(".git") else remote
    return f"{base}/blob/{tag}/CHANGELOG.md"


def title(report: dict, kind: str) -> str:
    major = "MAJOR: " if report.get("major") else ""
    version = report.get("latest_version") or "?"
    if kind == "pr":
        return f"{major}REA {version}: re-ingest rea/ from {report.get('latest_tag')}"
    return f"{major}REA {version}: re-ingest needs attention"


def render_markdown(report: dict) -> str:
    lines = [ISSUE_MARKER, ""]
    major = report.get("major")
    lines.append(f"**{'MAJOR release. ' if major else ''}Upstream REA {report.get('latest_tag')}** "
                 f"(`{(report.get('latest_commit') or '')[:12]}`) against the pin "
                 f"`{report.get('pinned_commit', '')[:12]}` (version {report.get('pinned_version')}"
                 f"{', tag ' + report['pinned_tag'] if report.get('pinned_tag') else ', not a release tag'}).")
    lines.append("")
    lines.append(f"- Action: `{report.get('action')}`: {report.get('reason')}")
    if report.get("latest_tag"):
        lines.append(f"- Changelog: {changelog_url(report.get('remote', DEFAULT_REMOTE), report['latest_tag'])}")
    if major:
        lines.append("- A major version: read the changelog's BREAKING CHANGES before merging. Upstream's "
                     "`always-bump-minor` policy can also break things in a minor release.")
    if report.get("outcome"):
        lines.append(f"- Re-ingest outcome: **{report['outcome']}**")
    subs = report.get("submodules") or []
    if subs:
        lines += ["", "### Submodules at the tag", "", "| Path | Status | From | To | Vendored |",
                  "| --- | --- | --- | --- | --- |"]
        for s in subs:
            lines.append(f"| {s['path']} | {s['status']} | {(s.get('from') or '-')[:12]} | "
                         f"{(s.get('to') or '-')[:12]} | {'yes' if s.get('vendored') else 'no'} |")
    engines = report.get("engines") or []
    if engines:
        lines += ["", "### Engines EVO vendors (carried over; re-check each pin at the release)", "",
                  "| Path | Release | Commit | Pinned by |", "| --- | --- | --- | --- |"]
        for e in engines:
            lines.append(f"| {e['path']} | {e.get('release') or '-'} | {(e.get('commit') or '-')[:12]} | "
                         f"{e.get('pin_source') or '-'} |")
    for problem in report.get("structural") or []:
        lines += ["", f"- **Blocking:** {problem}"]
    rows = report.get("rows") or []
    if rows:
        lines += ["", "### LOCAL-CHANGES rows", "", "| Row | Paths | Status | Detail |", "| --- | --- | --- | --- |"]
        for r in rows:
            detail = r["detail"].replace("|", "\\|")
            lines.append(f"| {r['key']} | {', '.join(r['paths'])} | **{r['status']}** | {detail} |")
    unrecorded = [f for f in report.get("files") or [] if f["outcome"] == "unrecorded"]
    if unrecorded:
        lines += ["", "### Changed in rea/ but not recorded", ""]
        lines += [f"- `{f['path']}`: {f['reason']}" for f in unrecorded[:50]]
    checks = report.get("checks") or {}
    if checks:
        lines += ["", "### Checks", ""]
        lines += [f"- {check}: {outcome}" for check, outcome in checks.items()]
    steps = NEXT_STEPS.get(report.get("outcome") or "")
    if steps:
        lines += ["", "### Next steps", "", steps]
    lines.append("")
    return "\n".join(lines)


NEXT_STEPS = {
    "clean": "The re-ingest is clean. The workflow publishes it as one verified commit on "
             f"`{BRANCH}`; ring-0 opens the pull request into dev-daily. The owner reviews and merges it.",
    "conflict": "Re-ingest by hand: run `python3 tools/rea_recovery/rea_release_watch.py reingest --tag <tag>` "
                "for this report, port each **conflict** row onto the new upstream file (or retire it with "
                "evidence), record the tree with `rea_upstream.py record`, and open a signed pull request "
                "into dev-daily. See `tools/rea_recovery/README.md`.",
    "too-large": "Nothing conflicts, but the change cannot be one GitHub-verified commit (size or a new "
                 "executable file). The run's `rea-release-reingest` artifact holds the hashed patch "
                 "`rea-release.patch`: apply it on dev-daily at the recorded base with `git apply --index "
                 "--binary`, run `bash rea/ci/check-upstream.sh`, and open a signed pull request.",
    "check-upstream-failed": "The rebuilt tree failed `rea/ci/check-upstream.sh`; see the run log.",
    "error": "The re-ingest stopped with an error; see the run log.",
}


def report_json(status_report: dict, plan: dict | None) -> dict:
    out = dict(status_report)
    if plan is not None:
        out["rows"] = plan["rows"]
        out["structural"] = plan["structural"]
        out["files"] = [{"path": f.path, "outcome": f.outcome, "reason": f.reason}
                        for f in sorted(plan["files"].values(), key=lambda f: f.path)]
        out["outcome"] = "conflict" if plan["blocking"] else "clean"
    return out


# --------------------------------------------------------------------------
# GitHub (thin wrappers over gh; only in the workflow's write jobs)
# --------------------------------------------------------------------------


def gh(*args: str, stdin: str | None = None) -> str:
    done = subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True)
    if done.returncode != 0:
        raise WatchError(f"gh {' '.join(args[:3])}: {done.stderr.strip()}")
    return done.stdout


def upsert_issue(repo: str, report: dict) -> str:
    """Open the one release-watch issue, or update it if one is open."""
    body = render_markdown(report)
    found = json.loads(gh("api", "-X", "GET", f"repos/{repo}/issues", "-f", "state=open", "-f", "per_page=100",
                          "-f", "creator=github-actions[bot]") or "[]")
    mine = [i for i in found if ISSUE_MARKER in (i.get("body") or "") and "pull_request" not in i
            and (i.get("user") or {}).get("login") == "github-actions[bot]"]
    payload = json.dumps({"title": title(report, "issue"), "body": body})
    if mine:
        number = mine[0]["number"]
        gh("api", "-X", "PATCH", f"repos/{repo}/issues/{number}", "--input", "-", stdin=payload)
        return f"updated issue #{number}"
    created = json.loads(gh("api", "-X", "POST", f"repos/{repo}/issues", "--input", "-", stdin=payload))
    return f"opened issue #{created.get('number')}"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _pinned(rea: Path) -> tuple[dict, tuple[int, int, int]]:
    record = ru.load(rea)
    try:
        version = json.loads((rea / "package.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError) as exc:
        raise WatchError(f"cannot read rea/package.json version: {exc}") from exc
    return record, parse_version(version)


def status_report(rea: Path, remote: str, tags: dict[str, str] | None = None, tag: str | None = None) -> dict:
    record, version = _pinned(rea)
    found = releases(tags if tags is not None else ls_remote_tags(remote))
    if tag:
        chosen = [r for r in found if r.tag == tag]
        if not chosen or not chosen[0].stable:
            raise WatchError(f"{tag} is not a stable {TAG_PREFIX}MAJOR.MINOR.PATCH tag upstream")
        found = [r for r in found if r.version <= chosen[0].version]
    report = decide(record["commit"], version, found)
    report["remote"] = remote
    return report


def write_github_output(values: dict) -> None:
    target = os.environ.get("GITHUB_OUTPUT")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            for key, value in values.items():
                handle.write(f"{key}={value}\n")


def cmd_status(args) -> int:
    report = status_report(args.rea, args.remote, tag=args.tag)
    if args.gitlinks and report["latest_tag"]:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "tag"
            shallow_fetch(args.remote, report["latest_tag"], repo, checkout=False)
            report["submodules"] = submodule_changes(ru.load(args.rea), gitlinks(repo))
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(render_markdown(report))
    write_github_output({"action": report["action"], "tag": report["latest_tag"] or "",
                         "version": report["latest_version"] or "", "major": str(report["major"]).lower()})
    return 0


def cmd_reingest(args) -> int:
    report = status_report(args.rea, args.remote, tag=args.tag)
    tag = args.tag or report["latest_tag"]
    if not tag:
        raise WatchError("no stable release to re-ingest")
    record = ru.load(args.rea)
    skipped = {s["path"] for s in record.get("submodules_not_ingested") or []}
    vendored = {v["path"] for v in record.get("vendored_submodules") or []}
    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="rea-reingest-"))
    cache: dict[tuple[str, str], Path] = {}
    base, base_commit, _ = fetch_composite(args.remote, record["commit"], work, "base", set(), cache,
                                           only=vendored)
    # The base must be exactly what UPSTREAM.json recorded, or the local delta is meaningless.
    main_files = [p for p in ru.upstream_files(base.root)[0] if not ru.evo_owned(p)]
    if ru.tree_digest(base.root, main_files) != record["tree_sha256"]:
        raise WatchError(f"upstream at {base_commit[:12]} does not match UPSTREAM.json's tree digest")
    for entry in record.get("vendored_submodules") or []:
        sub = base.submodules.get(entry["path"])
        if sub is None:
            raise WatchError(f"{entry['path']} is vendored but is not a submodule at {base_commit[:12]}")
        tracked, _ = ru.upstream_files(sub, [])
        kept = sorted(set(tracked) - set(ru.lfs_files(sub, tracked)))
        if ru.tree_digest(sub, kept, skip_evo_owned=False) != entry["tree_sha256"]:
            raise WatchError(f"{entry['path']} at {entry['commit'][:12]} does not match its recorded digest")
    new, new_commit, links = fetch_composite(args.remote, tag, work, "new", skipped, cache)
    report["latest_tag"], report["latest_commit"] = tag, new_commit
    report["submodules"] = submodule_changes(record, links)
    engines = [e["path"] for e in record.get("vendored_engines") or []]
    plan = plan_reingest(args.rea, base, new, (args.rea / "LOCAL-CHANGES.md").read_text(encoding="utf-8")
                         if (args.rea / "LOCAL-CHANGES.md").is_file() else "", engines)
    report["engines"] = [{"path": e["path"], "release": e.get("release"), "commit": e.get("commit"),
                          "pin_source": e.get("pin_source")} for e in record.get("vendored_engines") or []]
    out = report_json(report, plan)
    if args.apply and not plan["blocking"]:
        ru_data = apply_reingest(args.rea, new, plan, args.repository, dt.datetime.now(dt.timezone.utc))
        out["recorded"] = {"commit": ru_data["commit"], "tree_sha256": ru_data["tree_sha256"],
                           "file_count": ru_data["file_count"]}
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    if args.report_md:
        Path(args.report_md).write_text(render_markdown(out), encoding="utf-8")
    if not args.report_json and not args.report_md:
        print(render_markdown(out))
    write_github_output({"outcome": out["outcome"], "tag": tag, "version": report["latest_version"] or "",
                         "major": str(report["major"]).lower(),
                         "title": title(out, "pr" if out["outcome"] == "clean" else "issue")})
    return 3 if plan["blocking"] else 0


def cmd_issue(args) -> int:
    report = json.loads(Path(args.report_json).read_text(encoding="utf-8"))
    if args.outcome:
        report["outcome"] = args.outcome
    for item in args.check:
        name, _, outcome = item.partition("=")
        report.setdefault("checks", {})[name] = outcome
    print(upsert_issue(args.repo, report))
    return 0


def payload_refusals(raw: str, sizes: dict[str, int], limit_bytes: float) -> list[str]:
    """Why one createCommitOnBranch mutation cannot carry a staged change (``git diff --raw -z`` output).

    The mutation sends every added or changed file base64-encoded in one request and cannot set
    the executable bit, so a large change or a new executable file needs a person's signed commit."""
    fields = raw.split("\0")
    reasons, total, paths = [], 0, []
    i = 0
    while i + 1 < len(fields):
        meta, path = fields[i], fields[i + 1]
        i += 2
        if not meta.startswith(":"):
            continue
        old_mode, new_mode, _, _, status = meta[1:].split()[:5]
        paths.append(path)
        if not path.startswith("rea/"):
            reasons.append(f"{path} is outside rea/")
        if status != "D":
            total += sizes.get(path, 0)
        if status.startswith("A") and new_mode == "100755":
            reasons.append(f"{path} is a new executable file")
        elif status.startswith(("M", "T")) and old_mode != new_mode:
            reasons.append(f"{path} changes mode {old_mode} to {new_mode}")
    encoded = total * 4 // 3
    if encoded > limit_bytes:
        reasons.insert(0, f"{len(paths)} files, {encoded / 2**20:.1f} MiB base64, over the "
                          f"{limit_bytes / 2**20:.0f} MiB limit for one verified commit")
    return reasons


def cmd_payload(args) -> int:
    """Refuse a staged change one createCommitOnBranch mutation cannot publish faithfully."""
    raw = git(Path("."), "diff", "--cached", "--raw", "-z", "--no-renames", "--no-abbrev", args.base_sha)
    sizes = {}
    for p in raw.split("\0"):
        if p and not p.startswith(":") and Path(p).is_file():
            sizes[p] = Path(p).stat().st_size
    reasons = payload_refusals(raw, sizes, args.limit_mib * 2**20)
    if reasons:
        raise WatchError("not publishable as one verified commit: " + "; ".join(reasons[:10]))
    print("publishable as one verified commit")
    return 0


def cmd_verify(args) -> int:
    """Check the published branch head has exactly the tree built here; else reset the branch to its base."""
    expected = git(Path("."), "write-tree").strip()
    head = json.loads(gh("api", f"repos/{args.repo}/commits/{args.branch}"))
    observed = head.get("commit", {}).get("tree", {}).get("sha")
    if observed == expected:
        print(f"{args.branch} {head.get('sha', '')[:12]} has the expected tree {expected[:12]}")
        return 0
    gh("api", "-X", "PATCH", f"repos/{args.repo}/git/refs/heads/{args.branch}", "-f", f"sha={args.base_sha}",
       "-F", "force=true")
    raise WatchError(f"published tree {str(observed)[:12]} differs from the built tree {expected[:12]} "
                     f"(e.g. an executable bit the GraphQL commit API cannot set); {args.branch} reset to "
                     f"{args.base_sha[:12]} so ring-0 opens nothing")


def main(argv: list[str] | None = None) -> int:
    default_rea = Path(__file__).resolve().parents[2] / "rea"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    st = sub.add_parser("status", help="compare the pin with upstream's latest stable release")
    st.add_argument("--rea", type=Path, default=default_rea)
    st.add_argument("--remote", default=DEFAULT_REMOTE)
    st.add_argument("--tag", help="treat this stable tag as the latest (e.g. a 6.x before 7.0.0)")
    st.add_argument("--gitlinks", action="store_true", help="also read the tag's submodule gitlinks")
    st.add_argument("--json", action="store_true")
    re_ = sub.add_parser("reingest", help="rebuild rea/ at a release and re-apply LOCAL-CHANGES")
    re_.add_argument("--rea", type=Path, default=default_rea)
    re_.add_argument("--remote", default=DEFAULT_REMOTE)
    re_.add_argument("--repository", default=DEFAULT_REMOTE, help="repository URL recorded in UPSTREAM.json")
    re_.add_argument("--tag", help="stable tag to re-ingest (default: the latest)")
    re_.add_argument("--work", help="scratch directory for upstream checkouts")
    re_.add_argument("--apply", action="store_true", help="rewrite rea/ when nothing conflicts")
    re_.add_argument("--report-json")
    re_.add_argument("--report-md")
    iss = sub.add_parser("issue", help="open or update the release-watch issue from a report")
    iss.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    iss.add_argument("--report-json", required=True)
    iss.add_argument("--outcome")
    iss.add_argument("--check", action="append", default=[], metavar="NAME=OUTCOME")
    pay = sub.add_parser("payload-check", help="refuse a staged change too large for one verified commit")
    pay.add_argument("--base-sha", required=True)
    pay.add_argument("--limit-mib", type=float, default=40.0)
    ver = sub.add_parser("verify-published", help="compare the published branch tree with the built tree")
    ver.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    ver.add_argument("--branch", default=BRANCH)
    ver.add_argument("--base-sha", required=True)
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_EVENT_NAME") == "pull_request_target":
        print("error: refusing to run for pull_request_target", file=sys.stderr)
        return 2
    try:
        return {"status": cmd_status, "reingest": cmd_reingest, "issue": cmd_issue,
                "payload-check": cmd_payload, "verify-published": cmd_verify}[args.command](args)
    except (WatchError, ru.UpstreamError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
