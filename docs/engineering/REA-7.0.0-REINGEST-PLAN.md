# REA 7.0.0 re-ingest plan

Status: superseded. EVO went straight to `rea-agents-7.2.0` (EVO #277). The result is
in `rea/UPSTREAM.json` and `rea/LOCAL-CHANGES.md`. The plan is kept for its analysis.
Date: 2026-12-04.
Governing decisions: EVO ADR-0046 Amendment 1 (EVO maintains `rea/`), ADR-0049
(the `rea/` scope's own checks), and the owner's decision to keep `rea/`
pinned to upstream's latest stable release.

## Recommendation

**Take `rea-agents-7.0.0` directly, in one hand-made, signed pull request. Do
not stop at 6.10.1 first.**

- Going through 6.10.1 does not reduce the work. Of the 13 rows that conflict
  at 7.0.0, 9 already conflict at 6.10.1, and every one of them would have to
  be resolved again for 7.0.0. Both steps are about the same size: 6.8.0 to
  6.10.1 changes 7,702 files (96 MiB), and 6.10.1 to 7.0.0 changes 5,581
  (87 MiB).
- The breaking changes EVO would care about are mostly in 6.10.0 (Evidence
  format 2, Ghidra 12.2 or later with JDK 25, IDA protocol). 6.10.1 would not
  avoid them.
- 7.0.0 does fix one of EVO's local changes itself (the download check in
  `build-windows-native.mjs`), and it takes two of EVO's dependency bumps
  (`ws`, `isomorphic-git`). 6.10.1 does none of these.
- If the 7.0.0 checks fail and it is unclear why, use 6.10.1 as a bisection
  point. Run `rea_release_watch.py reingest --tag rea-agents-6.10.1` as a dry
  run; it writes nothing.

The weekly automation from phase 1a cannot publish this re-ingest by itself.
About 9,100 files change (151 MiB base64), and one new file is executable. One
`createCommitOnBranch` commit cannot carry either. Phase 2 is therefore a
person's (or an agent's) signed pull request, built with the same tool:

```sh
python3 tools/rea_recovery/rea_release_watch.py reingest --tag rea-agents-7.0.0 --work /tmp/rr \
    --report-md /tmp/rr/report.md          # dry run: the table below
```

## Where the pin is

- `rea/UPSTREAM.json` pins mainline `99db80a` (2026-11-07). Its `package.json`
  says 6.8.0, but it is not a release. It carries 149 commits that the
  `rea-agents-6.8.0` tag (`160d821`) does not, and it is an ancestor of
  `rea-agents-6.9.0` (655 commits behind it).
- Upstream's stable releases since then are 6.9.0 (2026-11-11), 6.10.0 and
  6.10.1 (2026-11-20), and 7.0.0 (2026-11-30, `fc6867c`). 7.0.0's own record
  counts 1,900 commits and 1,697 merged PRs after 6.10.1.
- **Stable tags.** Upstream releases with release-please
  (`versioning: always-bump-minor`). The `rea-agents-<version>` tag is created
  only after the npm package has been published and verified
  (`.github/workflows/release.yml`, job `tag-release`).
  `scripts/release-npm-tag.mjs` would publish a SemVer pre-release to npm
  `next`, so `rea-agents-X.Y.Z-<pre>` tags may appear later; none exist yet.
  The watch counts only the exact `rea-agents-MAJOR.MINOR.PATCH` form.
  `rea-release-attempt/<sha>` refs record release-attempt decisions and are
  ignored. Upstream's `always-bump-minor` policy puts breaking changes in minor
  releases too (6.10.0 has many), so a minor bump also needs its changelog read.

## Upstream changes, 99db80a to 7.0.0

**Size.** 3,125 files added, 727 deleted and 5,283 modified in REA's own tree
(113 MiB of new content). The tree grows from 7,519 to 9,917 files. One new
executable: `scripts/verify-real-ghidra-mips32-shared.mjs`.

**Breaking changes that touch EVO** (full lists: the CHANGELOG sections for
6.9.0, 6.10.0 and 7.0.0):

- **7.0.0.** Tools with a `detail` selector can return a retained summary
  instead of complete inline Evidence. Pass `detail: "complete"` (CLI
  `--detail complete`) to keep the old behaviour. On the CLI, a result over
  budget with no output path can be written to REA's private cache; turn this
  off with `--no-retain` or `REA_CLI_RETAINED_EVIDENCE_BYTES=0`. Target
  failures move from `details.format_failure` to `details.failure_kind`, and
  results gain `retry`. CLI options must be kebab-case. Several defaults
  change: per-call limits are reported in `details.limit`, and the 256 MiB and
  64 MiB input cutoffs must now be passed explicitly.
- **6.10.0.** Evidence and bundles require `evidence_format: 2`, and subject
  identity changes. Saved Evidence and snapshots must be recreated. Ghidra
  needs 12.2 or later, with JDK 25 or newer. IDA attached registrations need
  `"protocol": "native"`. MCP rejects `full` schema profiles, and an unset
  `REA_MCP_OUTPUT_SCHEMA_PROFILE` now means off. MCP calls need absolute paths.
- **6.9.0.** `rea mcp add --command` accepts only a local stdio launcher.

**Toolchain.**

- Node `engines` is unchanged: `^22.23.4 || ^24.22.1 || >=26.12.1`.
  `.nvmrc` is unchanged at 24.22.1.
- `packageManager` moves from npm 11.16.0 to 11.21.3.
- The Ghidra licence files move from 12.1.4 to 12.2.
- New runtime dependency: `@napi-rs/lzma` 1.5.3, which ships prebuilt native
  binaries (`licenses/napi-rs-MIT.txt`).
- `playwright-core` moves from 1.64.1 to 1.65.1.

**Engines, new and changed.**

- New: the official Hex-Rays IDA MCP, headless (`"protocol": "hexrays"`); Kuna
  for x86-64 PE; YARA scanning with an installed `yara`; and a `rea config`
  command that writes `~/.config/rea/rea.json`.
- Updated: mitmdump 12.3.1 for native capture decoding, and Kuna 1.1000
  (6.10).
- No engine or submodule was removed.

**Submodule pins** (gitlinks at the tag; `status --gitlinks` reads them):

| Engine | At 99db80a | At 7.0.0 | Note |
| --- | --- | --- | --- |
| wakaru | 8219bf5 | 8219bf5 | unchanged |
| unblob | 1fcc7a0 | 1fcc7a0 | unchanged (2,648 LFS files stay excluded) |
| binwalk | 4fdab3d | 4fdab3d | unchanged |
| jadx-headless-mcp | 5844800 | **2b2a560** | release 0.8.0; 26 files differ, LICENSE unchanged, 59 files |
| ghidra-nativeaot | effeb73 | effeb73 | unchanged |

**Engines REA pins outside submodules.** pwndbg, pwntools, wabt, evmole and
web-network-captures are not REA submodules at either commit. REA pins them in
its own sources, and they are being vendored on another branch:

| Engine | At 99db80a | At 7.0.0 | Pinned in |
| --- | --- | --- | --- |
| pwndbg | 2026.09.15 | 2026.09.15 | tool descriptions / `docs/guides/native/recorded-crashes.md` |
| pwntools | 4.15.0 | 4.15.0 | `src/config`, verify scripts |
| wabt | 1.0.42 | 1.0.42 | `src/domain/wasm/wasmArtifact.ts` (`WABT_VERSION`; 1.0.44 appears only in a mismatch test) |
| evmole | 0.9.3 | **0.10.1** | `package.json` dependency |
| web-network-captures | n/a | n/a | REA's own capture feature (Playwright/CDP, mitmproxy). The vendored mitmproxy is v12.2.3, but REA 7.0.0 names mitmdump **12.3.1** |

The engine-vendoring branch records these under a new
`UPSTREAM.json` field, `vendored_engines`. The watch carries those folders over
unchanged and lists them for a pin re-check. At 7.0.0 the **evmole** pin
(0.9.3 to 0.10.1) and the **mitmproxy** pin (12.2.3 to 12.3.1) must be
re-vendored, which is part of phase 2.

## LOCAL-CHANGES rows at 7.0.0

The status comes from the tool's dry run against live upstream. The evidence
column is from reading the three versions of each file.

| Row | Paths | Tool | Classification | Evidence |
| --- | --- | --- | --- | --- |
| 27f6294 | DesktopBuildBundle.ts | conflict | **applies with conflicts** | Upstream 7.0.0 still uses `stat()` then `readFile()` in `readAptKey`, so the race remains. Both conflicts are in imports (upstream added `readdir`, `relative`, and renamed `AgentEnvComputerHelper` to `AgentEnvProviderIdentity`). `readHostFile` still exists at 7.0.0 |
| 27f6294, b6f0095 | exportTree.ts | conflict | **applies with conflicts (re-port)** | Upstream rewrote `readJournal` as a chunked reader. It still does `lstat()` before `open(O_NOFOLLOW)`, without `O_NONBLOCK` or a descriptor check, so the FIFO/race fix is still needed on the new reader |
| 27f6294 | JavaScriptAnalysisWorker.ts | conflict | **applies with conflicts (re-port)** | `#readCheckpoint` still does `stat()` then `readFile(path)` at 7.0.0. There are 4 conflict hunks (imports, and the moved checkpoint code); `readStableFileBytes` still exists |
| 27f6294 | electron-active-hook-boundaries.cjs | applies | still applies | Clean three-way merge |
| 27f6294 | build-windows-native.mjs | conflict | **already fixed upstream (retire)** | 7.0.0 `verifiedDownload` checks the SHA-256 before writing and publishes through a staging rename (js/http-to-file-access fixed) |
| bc712dd | exportTreeJournal.test.ts | applies | still applies (textually) | The file is EVO's. It must pass against the re-ported journal reader |
| b989e54 | hopper_bridge.py | applies | still applies | Clean merge |
| 2342e53 | agentenv/computer.py, test_computer.py | conflict | **applies with conflicts** | `computer.py` merges cleanly, and upstream still has no usage check. Upstream added its own `test_computer.py`, so EVO's tests must be merged into it |
| de29ba2 | ReaGhidraApplySeeds.java | applies | still applies | Upstream left the file unchanged |
| a2210ed | mitmproxy/capture.py, test_capture.py | conflict | **already fixed upstream (retire)** | 7.0.0 `running()` reads the request inside `try: … finally: ctx.master.shutdown()`, and upstream tests that a failed setup still shuts down. EVO's `OfflineCaptureShutdownTests` expect the old early return, so drop them |
| 03e6ee0 | rea_lldb_tracer.py, test_rea_lldb_tracer.py | applies | still applies | Clean merge |
| cca59a5 | NativeAotExtension.java | applies | still applies | Clean merge |
| 3df3c31 | mitmproxy/test_capture.py | conflict | **applies with conflicts** | EVO's redaction, nesting and limit tests are still valid. They conflict only because they sit next to the shutdown tests that upstream's rework replaced. Re-port them into upstream's file |
| d39f746 | DesktopBuildBundle.ts, DesktopBuildBundle.test.ts | conflict | **applies with conflicts** | Upstream added `DesktopBuildBundle.test.ts`. Merge EVO's `readAptKey` tests into it, and keep the exports |
| 9d6517c | JavaScriptAnalysisWorker.ts, JavaScriptStaticCheckpointFile.test.ts | conflict | **applies with conflicts** | Moves with the 27f6294 worker re-port. The test file is EVO's |
| 129afdd | electronActiveHookDigest.test.ts | applies | still applies | Upstream left the file unchanged |
| 9429d61 | ProcessRunTokenReaderTests.swift | applies | still applies; **re-run macOS CI** | The test file is EVO's. Upstream changed `readProcessSnapshot` (the sysctl call is now a defaulted parameter) and returns the first snapshot's failure for every PID. The trailing-closure calls still compile, but the retry assertions must be re-checked on `rea-macos.yml` |
| a722ff6 | package.json, package-lock.json | conflict | **applies with conflicts** | 7.0.0 still locks cross-spawn **7.0.6**. npm audit: critical, GHSA-ghv9-86vm-4v8m. Re-apply 7.1.2 and regenerate the lock |
| 7caadfe | package.json, package-lock.json | conflict | **already fixed upstream (retire)** | 7.0.0 locks isomorphic-git **1.44.17**, above EVO's fixed 1.38.8 |
| 229f5d9 | package.json, package-lock.json | conflict | **already fixed upstream (retire)** | 7.0.0 locks ws **8.23.0**, the same as EVO's bump |
| 046070c | verify-tools/skills package.json, package-lock.json | conflict | **applies with conflicts** | skills moves to 1.9.0, but its lock still resolves tar **7.5.22**, and npm audit reports tar high. Re-add the `tar: 8.0.2` override and regenerate the lock |
| ad52bca, d984c6c, 4a777f3, a4d8063, b0533a1, 85293d2, 4a3e483, 21a6a53, 72e8e11 | wakaru lockfiles | applies | still applies | wakaru is unchanged at 7.0.0. A re-audit today shows 0 high/critical (npm audit ×6, pnpm audit ×2, cargo audit) |
| 23eaf30 | unblob Cargo.lock, rust/Cargo.toml | applies | still applies | unblob is unchanged. cargo audit shows 0 vulnerabilities. The row's own status is "In upstream", meaning unblob's upstream; it can retire when REA moves the unblob pin |
| 6aaed5f | unblob pyproject.toml, uv.lock | applies | still applies | OSV shows only moderate/low findings (mkdocs-material, setuptools) |
| Divergence | wakaru testcases/webpack4 package.json, pnpm-lock.yaml | kept | **kept** (no longer relevant to upstream changes) | wakaru is unchanged, so the removal stands |

Totals:

- **Retire, already fixed upstream (4):** build-windows-native.mjs (27f6294),
  a2210ed, 7caadfe and 229f5d9.
- **Applies with conflicts (9):** DesktopBuildBundle.ts, exportTree.ts and
  JavaScriptAnalysisWorker.ts (27f6294); 2342e53, 3df3c31, d39f746, 9d6517c,
  a722ff6 and 046070c.
- **Still applies (19).**
- **Divergence kept (1).**
- **No longer relevant: none.**

## New findings at 7.0.0

1. **New high advisory (dev only).** Upstream's 7.0.0 lock has
   `glob/node_modules/minimatch` 11.0.5 (glob 14.0.6, via `@electron/asar`).
   It is affected by GHSA-g3hv-75wg-m249, GHSA-cf2h-pxjq-68xw and
   GHSA-c859-jr93-m5j4 (high; fixed in 11.0.8, and 11.0.9 is already used
   elsewhere in the lock). EVO's dependency review fails on high, so phase 2
   needs a new REA-Local row: an `overrides` entry for minimatch 11.0.9 under
   glob, then the lock regenerated.
2. **Audit at 7.0.0 with EVO's rows applied.** npm audit `--package-lock-only`:
   - root lock: critical cross-spawn (a722ff6 fixes it) and high minimatch
     (new row);
   - skills lock: high tar and skills (046070c fixes them);
   - wakaru: npm and pnpm locks clean.

   `cargo audit` on wakaru and unblob: 0 vulnerabilities (1 unsound and 1
   yanked warning each). OSV on PyPI (`website/requirements.txt`, the new
   `scripts/verify/advertised-schemas/requirements.txt`, the http3-lab fixture
   and unblob's `uv.lock`): no high or critical.
3. **jadx-headless-mcp 0.8.0** is Gradle-only (no lockfile). Its wrapper jar
   stays vendored, as before.

## EVO's integration with REA

- **`tools/rea_recovery/evo_rea_build.py`.** The build steps still exist at
  7.0.0: `npm ci`, `npm run build:cached`, and `node scripts/rea.mjs doctor
  --json`. `bin` still points at `scripts/rea.mjs`. The `engines` check reads
  `package.json`, so it follows the new range. Two changes are needed:
  - **Refuse `rea config --set` and `--unset`** in `ui rea`. That command is
    new in 7.0.0 and writes `~/.config/rea/rea.json`. Also refuse `rea mcp
    add` and `rea mcp remove`, which already write client configuration and
    are not caught today, because `FORBIDDEN_REA_COMMANDS` checks only the
    first argument.
  - Consider exporting `REA_CLI_RETAINED_EVIDENCE_BYTES=0` for `ui rea`, so
    7.0.0 does not write over-budget Evidence to REA's private cache in the
    user's home.

  Also confirm that `doctor --json` keeps a non-zero exit status for a failing
  check: 7.0.0 changes its JSON (`checks`, the `healthy` classification).
- **`tools/rea_recovery/companion_manifest.py`** checks manifests against the
  EVO-004 contract pin `9e22da8`, not against the vendored tree. The re-ingest
  does not change it. Moving the contract pin to 7.0.0 is a separate EVO-004
  decision: 6.10's `evidence_format: 2` changes Evidence identities.
- **Workflows.**
  - `rea.yml` (check-upstream; npm ci + `check:ci:fast` + `test:fast` + bridge
    tests) runs unchanged; the fast-check scripts have the same names at 7.0.0.
  - `rea-macos.yml` must run, because the Swift reader changed (row 9429d61).
  - `security.yml`: dependency review (`fail-on-severity: high`) will fail
    unless a722ff6, 046070c and the new minimatch row are applied. CodeQL will
    re-scan about 9,000 changed files; expect the four js/file-system-race
    findings to come back unless the re-ports land in the same PR.
  - EVO's other workflows skip `rea/`-only changes (ADR-0049).
- **`rea/LOCAL-CHANGES.md` "Vendored layout" prose** names "five git
  submodules". It stays true at 7.0.0. Update it if the engine-vendoring branch
  has merged by then.

## Effort

About **2 to 3 agent-days**, plus the owner's review.

| Step | Effort |
| --- | --- |
| Rebuild and record `rea/` at 7.0.0 (`reingest --apply` after the conflict rows are taken out of `LOCAL-CHANGES.md`, then re-added as they are ported) | under 1 hour |
| Retire 4 rows with evidence | 1 hour |
| Re-port 3 CodeQL race fixes onto rewritten upstream code (`exportTree.ts` and the JS worker are the largest) and their tests | 1 day |
| Merge 3 EVO test sets into new upstream test files (agentenv, DesktopBuildBundle, mitmproxy) | 0.5 day |
| Lockfiles: cross-spawn, the tar override, the new minimatch override; regenerate with npm 11.21.3; re-audit | 0.5 day |
| Re-vendor evmole 0.10.1 and mitmproxy 12.3.1 (if the engine branch has merged) | 0.5 day |
| CI: `rea.yml` (about 60 min), `rea-macos.yml`, CodeQL and dependency review on a 9k-file PR; fix what breaks | 0.5 to 1 day |
| `evo_rea_build.py` refusals and tests | 2 hours |

Structure the phase-2 PR so it can be reviewed in parts:

1. The pristine 7.0.0 tree and its `UPSTREAM.json` record.
2. One commit per re-applied or ported row, each with its `REA-Local`
   trailer.
3. The `LOCAL-CHANGES.md` update (retired rows removed, new rows added).

Each commit must be signed. The tree is too large for the automated publisher.

## Risks

- **Reviewing 9,000 files.** Mitigation: the first commit is byte-identical to
  the upstream tag. `rea_upstream.py check`, run against that commit alone,
  proves it.
- **Behaviour changes for any EVO user of REA's CLI or MCP** (the `detail`
  summaries, `failure_kind`, kebab-case options, and Evidence format 2).
  Nothing in EVO parses REA Evidence today apart from the pinned companion
  manifest. Check again before merging.
- **Native prebuilt binaries** (`@napi-rs/lzma`) now arrive through npm's
  optional dependencies. They are covered by `npm ci` integrity hashes and
  dependency review.
