<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:dbfc4775-03fd-4e3b-a2a5-e919ddce84b6
-->

# REA third-party engine checks

Status: report-only (ADR-0049 Amendment 1)
Owner: EVO
Workflow: `.github/workflows/rea-engines.yml`, aggregate job `rea-engines`
Manifest: `tools/rea_engines/engines.toml`
Runner: `tools/rea_engines/rea_engines.py`

## Purpose

REA's analysis engines are vendored as source under `rea/third_party/`
(ADR-0046 Amendment 1). Before this workflow, EVO built and tested only REA
and EVO. The owner decided that release builds also build these engines from
source and run every security and bug check against them.

EVO's other checks do not cover the engines:

- `Security` (ADR-0049) runs CodeQL with build mode `none`, and only for the
  languages a pull request changes.
- Dependency review reads only the dependency changes in a pull request, and
  does not read `rea/third_party/` lockfiles that a pull request leaves alone.
- `REA scope` (`rea.yml`) builds and tests REA itself, not its engines.

## What runs

Each engine in the manifest gets these checks:

| Check | What it does | Finding when |
| --- | --- | --- |
| `manifest` | Checks the entry against the tree: source present, `rea/UPSTREAM.json` record, toolchain pin equal to `rust-toolchain.toml`, every lockfile listed | (never; problems are indeterminate) |
| `build` | Builds the engine from the vendored tree with the pinned toolchain | (never; a failed build is indeterminate, and every later check of that engine is too) |
| `test` | Runs the engine's own test suites (cargo, pytest, Gradle) | a test fails that is not a listed known failure |
| `audit` | `cargo audit` for each `Cargo.lock`; `npm audit` / `pnpm audit` at `--audit-level=high` for each npm or pnpm lockfile (pnpm at the version the lockfile's `package.json` declares); OSV for `uv.lock`, `requirements*.txt` pins and the Gradle dependency tree; OSV by commit for the vendored upstream commit | `cargo audit` reports any vulnerability; npm, pnpm or OSV report a high or critical one |
| `codeql:<language>` | CodeQL `security-extended` scoped to the engine directory (`source-root`) | a result at security severity 7.0 or more |
| `hostile` | Feeds the pinned SecLists corpus to the engine's parsers, with a timeout and a memory limit per input | a crash, panic, hang, unhandled exception or memory use above the limit |
| `fuzz:<target>` | Runs the engine's own fuzz target for a bounded time | the fuzzer saves a crash or hang |

CodeQL build modes:

- Java and Kotlin (jadx-headless-mcp, ghidra-nativeaot) use `manual`: the
  workflow runs the engine's Gradle build under the CodeQL tracer. Kotlin is
  analysed only from a traced build.
- Rust uses `none`: CodeQL's Rust extractor supports no other mode. It still
  runs cargo (metadata, build scripts, proc macros) with the pinned toolchain.
- Python and JavaScript/TypeScript use `none`, which is their only mode.

Hostile input uses the SecLists corpus that AEMS pins for AES-SEC-003, at
SecLists commit `c4a05c45d5d2120bad53a2e9decdb860b0b516d3`, one SHA-256 per
file. The engines share EVO's SecLists manifest and fetcher with the
`SecLists security` workflow (`tools/ci_security/seclists.json` and
`seclists.py`, `docs/engineering/SECLISTS-SECURITY-CHECKS.md`). They read the 10
lists tagged `rea-engines`. The corpus is never vendored:
`python3 tools/ci_security/seclists.py fetch` downloads exactly those files and
refuses any that differ, as AEMS `scripts/aes_sec_003_corpus.py` and
code-noodling `scripts/ci/seclists.py` do. The runner checks each digest again
before use. Inputs are each whole list plus 200 lines spread evenly over each
list (about 1,050 inputs). A missing or mismatched corpus makes the check
indeterminate, never a pass.

| Engine | Hostile-input target | Fuzz target |
| --- | --- | --- |
| wakaru | the `wakaru` CLI (JavaScript parser and decompiler), debug build with overflow checks, each input as a `.js` file | none upstream |
| binwalk | `binwalk` signature scan, debug build, each input as a file | `fuzzing/` (AFL++ through cargo-afl 0.15.10, nightly toolchain pinned, 600 s) |
| unblob | `unblob.finder.search_chunks` over every handler, the entry point of upstream's fuzzer (`tools/rea_engines/harness/unblob_search_chunks.py`); and the `unblob` CLI on each whole list | `fuzzing/search_chunks_fuzzer.py` (atheris, 600 s) |
| jadx-headless-mcp | none yet | none upstream |
| ghidra-nativeaot | none yet | none upstream |

binwalk's fuzz target is AFL++ through cargo-afl (`fuzzing/Cargo.toml`), not
cargo-fuzz. It is run as upstream documents it, with `-V` bounding the time.

A hostile input passes when the engine handles it: a clean exit, or an error
exit that is not a crash. Each target must also exit 0 on at least one input.
If it never does, the check is indeterminate: failing every input is how a
broken command line or build looks, so it is evidence about neither. A hang is a run longer than 20 s for one input.
Unbounded memory is a peak resident set above 1,024 MiB for one input; the
address space is also capped at four times that.

## When it runs

- Every pull request into `main` and `fitment`, which covers promotion and
  release pull requests.
- Pull requests into `dev-daily` that change `rea/third_party/**`,
  `rea/UPSTREAM.json`, `tools/rea_engines/**`, the SecLists pins
  (`tools/ci_security/seclists.json`) or the workflow. The `plan` job
  decides this, so on any other `dev-daily` pull request `rea-engines` still
  reports, with the result "skipped". A check that never reports would block a
  merge once it is required (ADR-0049 decision 4).
- Weekly (Monday 07:23 UTC), and on manual dispatch.

## Reading the results

Each check is `pass`, `finding` or `indeterminate` (Catylist ADR-0007 §2.3):

- **pass** means the check ran and found nothing.
- **finding** means a security or bug issue in the engine at its vendored
  commit.
- **indeterminate** means the check could not produce evidence: the build
  failed, a tool or download failed, the corpus is missing, a job was
  cancelled, or a result is missing. It is never a pass.

The `rea-engines` job summary has an engine-by-check table, then each engine's
checks with a one-line summary and time. Below that it lists the engine's known
skips and known failures. The `rea-engines-report` artifact (kept 90 days)
holds:

- `report/report.json` and `report/report.md`;
- `rea-engines-results/<engine>/`: one JSON file per check, build and test
  logs, the JUnit file, failing hostile inputs (`hostile/<target>/`), and fuzz
  crashes and hangs (`fuzz/<target>/`);
- `report/sarif/`: the CodeQL SARIF for each analysis.

Each job also keeps its own `rea-engines-results-*` artifact for 30 days.

Findings become issues only when someone asks: run the workflow manually with
`mutation_policy: create-issues`. This is the opt-in policy Project Zero uses
(`project-zero.yml`). Then the `issues` job opens one issue per engine that has
findings, or comments on an open issue with the same title. No other job has
`issues: write`. Scheduled and pull-request runs only report. The job builds
the issue bodies with `rea_engines.py issues --report <report.json> --out
<dir> [--run-url <url>]`: one Markdown file per engine with findings, whose
first line is the issue title.

## Known skips and known failures

The manifest records each one with its reason, and the report lists it every
time. A known failure still runs; only its failure is expected. If a test
outside the known patterns fails, the result is a finding.

- **unblob**: 119 Python tests read fixtures under `tests/integration` or
  `tests/files`, which upstream keeps in Git LFS. EVO carries none of the
  2,648 LFS files (`rea/UPSTREAM.json`, `lfs_files_not_ingested`). They are
  `tests.test_handlers::*`, the CLI option cases in `tests.test_cli`,
  `tests.test_processing_suffixes::test_top_level_*` and one extfs regression.
- **unblob**: `flake.lock` is not audited. It pins Nix inputs, which OSV does
  not cover, and EVO does not build unblob with Nix.
- **ghidra-nativeaot**: upstream ships no tests. The build check confirms
  that the extension zip holds `extension.properties`, `Module.manifest` and a
  jar with classes (`tools/rea_engines/harness/check_ghidra_extension.py`).

## The ratchet switch

`mode` in `tools/rea_engines/engines.toml` is the only switch:

- `report-only` (now): `rea-engines` reports every result and exits 0 on
  findings and indeterminate results. It fails only when the `plan` job fails,
  which means the manifest or the tooling is broken and nothing was checked.
- `enforce`: `rea-engines` fails unless every expected check of every engine
  passes. Missing results and known audit findings count. Known test failures
  and declared skips do not, because they are listed in the manifest with a
  reason.

The switch is part of the manifest, so changing it is a reviewed pull request
that changes `tools/rea_engines/**`. That pull request triggers the workflow on
`dev-daily`. Do not add advisory ignores or lower thresholds to get a pass.
Fix the engine as an REA-Local change and record it in `rea/LOCAL-CHANGES.md`,
or ask the owner to decide.

### Ratchet to required

This follows Catylist ADR-0007 §2.5 and ADR-0009, and ADR-0049 Amendment 1:

1. **Baseline.** Keep report-only until the weekly runs and the `main` and
   `fitment` pull requests show a stable result: every engine builds, and no
   check is indeterminate because of flakiness.
2. **Triage.** Fix each finding as an REA-Local commit with a `REA-Local:`
   trailer and a row in `rea/LOCAL-CHANGES.md`. Otherwise, the owner records
   a decision for it: accept, divergence, or removal. Remove each fixed
   lockfile's `known` note.
3. **Owner approval.** The owner approves promotion in writing, on the pull
   request or in the ADR. For CodeQL, that is the ADR-0009 promotion evidence
   for this profile.
4. **Switch.** One pull request sets `mode = "enforce"` and records the
   approval in ADR-0049 Amendment 1. It may also upload CodeQL results to code
   scanning (`upload: always`).
5. **Require.** The owner adds the `rea-engines` check to the `main` ruleset.
   Agents do not change rulesets. A release-readiness gate for this workflow
   (`scripts/release_readiness.py`) can be added in the same step, so a
   release commit needs a successful run.

## Adding an engine

Add an `[[engines]]` entry to `tools/rea_engines/engines.toml`. The workflow
does not change. Fields:

- `name`, `path` (under `rea/third_party/`), `upstream_record` (the
  `vendored_submodules` path in `rea/UPSTREAM.json`), `languages`.
- `[engines.toolchain]`: `rust` (equal to the engine's `rust-toolchain.toml`
  if it has one), `rust_nightly`, `node`, `python`, `uv`, `java`, `gradle`
  (`wrapper` or a version), `system_setup` (a shell command, run with
  passwordless sudo on the runner), and `[engines.toolchain.ghidra]`-style
  pinned archives (`url`, `sha256`, `directory`). Read the versions from the
  engine's own CI configuration and pin them.
- `[engines.build]`: `command`.
- `[[engines.tests]]`: `name`, `command`, `format` (`cargo`, `junit` with
  `junit`, or `none` with `expected_tests = 0` and a reason).
- `[[engines.known_failures]]`: `pattern` (fnmatch over `classname::name` or
  the cargo test name) and `reason`.
- `[[engines.lockfiles]]`: `path` and `audit` (`cargo-audit`, `npm`,
  `pnpm`, `osv-uv`, `osv-requirements`, `osv-gradle`, or `none` with a
  `reason`), optional `known`. Every lockfile and Gradle or Maven build file
  under the engine must be listed. A file that is not listed makes `manifest`
  and `audit` indeterminate.
- `[[engines.codeql]]`: `language`, `build_mode`, `build_command` for
  `manual`, optional `paths_ignore`.
- `[[engines.hostile]]`: `name`, `description`, `command` (placeholders
  `{input}`, `{inputs_dir}` with `batch = true`, `{scratch}`, `{engine}`,
  `{cargo_target}`, `{evo}`, `{ghidra}`), `suffix`, optional
  `whole_lists_only`.
- `[[engines.fuzz]]`: `name`, `kind` (`cargo-afl` or `atheris`), `seconds`
  and the kind's fields.

An entry whose source is not vendored yet (only a README or licence under its
path) is left out of the matrices, and every check reports indeterminate:
"source is not vendored yet". So entries for engines being vendored
(pwndbg, pwntools, wabt, evmole, web-network-captures) can land before or
after their source. A new toolchain kind (for example Go) is the only change
that needs a workflow step.

Check an entry locally:

```sh
python3 tools/rea_engines/rea_engines.py validate
python3 -m unittest discover -s tools/rea_engines -p 'test_*.py'
python3 tools/ci_security/seclists.py fetch
export REA_ENGINES_WORK=/tmp/rea-engines REA_ENGINES_RESULTS_ROOT=/tmp/rea-engines-results
python3 tools/rea_engines/rea_engines.py setup <engine>   # --no-system: skip system packages
for check in build test audit hostile; do
  python3 tools/rea_engines/rea_engines.py check <engine> "$check"
done
python3 tools/rea_engines/rea_engines.py aggregate --out /tmp/rea-engines-report
```

The aggregate reports the CodeQL checks as missing (indeterminate) on a local
run; CodeQL runs only in the workflow.

## Trust and limits

- Engines run third-party build scripts, tests and installers (for example
  unblob's `install-deps.sh`). The workflow runs only on hosted runners, with
  `contents: read`, no secrets, `persist-credentials: false` and never
  `pull_request_target`. CodeQL jobs need no `security-events: write`, because
  results are not uploaded in report-only mode. Only the opt-in `issues` job
  gets `issues: write`.
- Downloads are pinned: actions by commit, the CodeQL bundle by release,
  toolchains by version, Ghidra 12.1.4 by SHA-256, SecLists by commit and
  SHA-256. `cargo-audit` 0.23.0, `cargo-afl` 0.15.10 and pnpm (as each lockfile
  declares) are installed by exact version.
- The Rust debug profile is built without debug info
  (`CARGO_PROFILE_DEV_DEBUG=0`), which keeps wakaru's test build small enough
  for a hosted runner. Overflow checks and debug assertions stay on. Work
  directories go on the runner's `/mnt` disk.
- Hostile input and fuzzing find crashes and hangs, not logic errors.
  Coverage is bounded by time and by the corpus.
