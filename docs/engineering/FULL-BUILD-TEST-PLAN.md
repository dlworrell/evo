# Full-Build Test Plan: EVO, REA and Every Component

Status: Proposed (owner decision 2026-12-04 to build and test the whole
software tree from source). Accepted when the owner merges the pull request
that adds it.
Owner: EVO
Builds on: ADR-0046 Amendment 1 (`rea/` scope), ADR-0049 and its Amendment 1
(REA engine checks), Catylist ADR-0009 (CodeQL), AES-DEV-001, AES-SEC-001,
AES-SEC-003.
Provenance: written by Claude (Anthropic); no independent review asserted
(Catylist ADR-0007 §2.6).

## 1. Purpose

A release of EVO ships REA and drives REA's analysis engines. Until now only
EVO's C code and REA's own TypeScript were built and tested in CI; the five
vendored engines were added on 2026-12-04 (`rea-engines.yml`). Nothing else
REA depends on is built from source, and REA's 115 real-tool verifier lanes
(`npm run verify:*`) do not run in CI against tools we built.

This plan closes that gap. Its goal: **every component a release depends on is
fetched from a fork the owner controls, at a recorded pin, built from source,
tested with its own suite, scanned, and then exercised together with EVO and
REA**, with each result recorded as evidence.

## 2. Inventory

Pins come from `rea/UPSTREAM.json`, `rea/third_party/README.md`,
`rea/licenses/upstream-sources.json`, `rea/.nvmrc`, `rea/package.json` and
`tools/rea_engines/engines.toml`. "Fork" is the owner's copy under
`dlworrell/`.

### 2.1 Software we ship

| Component | Language / build | Pin | Built in CI today |
| --- | --- | --- | --- |
| EVO | C (Autotools, CMake; gcc and clang) | `dev-daily` | Yes (`ci.yml`, AES-BLD-001 matrix, sanitizers) |
| REA | TypeScript (npm 11.16.0, turbo, vitest) | upstream `99db80a` (7.0.0 re-ingest planned) | Yes (`rea.yml`); macOS lane `rea-macos.yml` |

### 2.2 Engines vendored under `rea/third_party/`

| Engine | Fork | Language / build | Pin | Built in CI today |
| --- | --- | --- | --- | --- |
| wakaru | `dlworrell/wakaru` | Rust 1.97.0, Node 24 | `8219bf5` | Yes (`rea-engines.yml`, report-only) |
| binwalk | `dlworrell/binwalk` | Rust 1.97.0, cargo-fuzz | v3.1.0 `4fdab3d` | Yes |
| unblob | `dlworrell/unblob` | Rust 1.92.0, Python 3.10 + uv | 26.6.4 `1fcc7a0` | Yes (Git LFS tests skipped, listed) |
| ghidra-nativeaot | `dlworrell/ghidra-nativeaot` | Java, Gradle | `effeb73` | Yes |
| jadx-headless-mcp | `dlworrell/jadx-headless-mcp` | Java, Gradle | v0.7.1 `5844800` | Yes |
| pwndbg | `dlworrell/pwndbg` | Python, gdb | REA's pin | No: vendoring in evo #243 |
| pwntools | `dlworrell/pwntools` | Python (+ unicorn, pyelftools) | REA's pin | No: evo #243 |
| WABT | `dlworrell/wabt` | C++ (CMake) | 1.0.42 | No: evo #243 |
| EVMole | `dlworrell/evmole` | Rust, Python/JS bindings | REA's pin | No: evo #243 |
| mitmproxy / web captures | (fork to create) | Python | REA's pin | No: evo #243 |

### 2.3 Components REA uses as binaries or packages

| Component | Fork | Pin | How REA gets it today | Built from source today |
| --- | --- | --- | --- | --- |
| Ghidra | `dlworrell/ghidra` | 12.1.4 (`Ghidra_12.1.4_build`) | Separately installed | No |
| jadx | `dlworrell/jadx` | jadx-headless-mcp's dependency | Gradle dependency / release JAR | No |
| Frida | `dlworrell/frida` | 17.23.2 (`9adf8ed`) | Separately installed | No |
| pefile | `dlworrell/pefile` | 2024.8.26 (`4b3b1e2`) | Python package | No |
| protobuf-es | `dlworrell/protobuf-es` | v2.16.0 (`b3b232f`) | npm package | No |
| cfworker | `dlworrell/cfworker` | `5409fdc` | npm package | No |
| xterm.js | `dlworrell/xterm.js` | `f447274` | npm package | No |
| microsoft/uf2 | `dlworrell/uf2` | `cf3bd7f` | Vendored format code | No |
| har-schema | `dlworrell/har-schema` | npm pin | npm package | No |

### 2.4 Toolchains and runtimes

| Toolchain | Pin | Source of truth |
| --- | --- | --- |
| Node.js | 24.22.1 (`.nvmrc`); REA supports `^22.23.4`, `^24.22.1`, `>=26.12.1`; Node 22.19.0 is bundled for Windows SEA | nodejs.org release, SHASUMS256 signed |
| npm | 11.16.0 | `packageManager` |
| Rust | 1.97.0, 1.92.0 (unblob), `nightly-2026-11-20` (fuzz) | rustup channel manifests |
| Python | 3.10 and 3.11+ (unblob tooling); uv | python.org / uv release |
| JDK and Gradle | per engine Gradle wrapper | wrapper checksum |
| GCC / MinGW-w64 | GCC 14.2.0, MinGW-w64 12.0.0 (Windows native build) | release tarballs |
| .NET runtime | `a3b2d40` (NativeAOT parser) | dotnet release |
| gcc, clang, autotools, CMake | Ubuntu 24.04 packages (EVO matrix) | distro archive |

## 3. Source library (fetch and provenance)

**T0. Every build fetches from the owner's forks, never directly from
upstream.**

1. Each fork carries a tag `evo-pin/<component>/<version>` at the pinned
   commit. A sync job checks that tag equals upstream's commit for that
   version, so the fork cannot drift silently.
2. A machine-readable source manifest, extending `tools/rea_engines/engines.toml`
   to all of section 2, records fork, upstream, tag, commit, tree hash and
   license for every component.
3. Toolchains (2.4) are not forked or bootstrapped from source. They come from
   official release archives verified against published checksums or
   signatures, recorded in the same manifest. Building compilers from source
   adds days of CI and does not remove the need to trust a first compiler;
   it is listed as optional future work (section 9).
4. Every run emits an SBOM (CycloneDX) for what it built, and the release
   attaches it.

Pass: every component resolves to a fork tag whose commit and tree hash match
the manifest; every toolchain archive matches its checksum.

## 4. Test levels

| Level | What | Where it runs | Pass criterion |
| --- | --- | --- | --- |
| **T0** Provenance | Section 3 | every run | all hashes match |
| **T1** Build | Build every component in 2.1 to 2.3 from its fork | `rea-engines.yml` extended; new `full-build.yml` | every build succeeds with pinned toolchain; warnings recorded |
| **T2** Component tests | Each component's own suite (wakaru ~6,000 Rust tests, unblob pytest, Ghidra's test tasks where feasible, WABT's testsuite, pwntools' tests, ...) | same jobs | 0 new failures; known skips listed with reason (e.g. unblob Git LFS) |
| **T3** Integration | REA built and run against the **engines and tools built in T1**, not separately obtained ones: `REA_JADX_MCP_JAR` = our JAR, Ghidra = our build, Frida = our build, etc. Run REA's verifier lanes (`verify:ghidra:*` 22, `verify:hopper*`, `verify:apktool`, `verify:adb`, `verify:frida*`, `verify:wasm*`, `verify:pe*`, `verify:uf2`, `verify:pcap`, `verify:package`, ... 115 in total) | new `full-build.yml` integration stage | every lane that does not need hardware or a commercial tool passes; others are listed as out of scope with reason |
| **T4** System / end-to-end | EVO product CLI driving REA on the public fixtures (`npm run fixtures:android`, firmware and wasm fixtures) | integration stage | product command contract and recovery outputs match recorded baselines |
| **T5** Security | Dependency audits for every lockfile; CodeQL with real builds per language per component; SecLists hostile input (pinned corpus); cargo-fuzz / atheris time-boxed; EVO sanitizers | `rea-engines.yml`, `security.yml`, `sanitizers.yml` | no new high/critical; findings filed as issues |
| **T6** Platforms | Linux x64 (all), macOS (`rea-macos.yml`, Apple and Hopper lanes), Windows (`verify:windows*`, native build with MinGW-w64) | per-platform runners | per-platform subset passes |

Hardware, commercial tools (Hopper, IDA), signed Apple toolchains and devices
(ADB, ESP, Pi) are out of CI scope. Each such lane is listed in the run report
as "not run: <reason>", never as passed.

## 5. Order of execution

1. **Now (done or in review).** EVO and REA builds; five vendored engines
   (T1, T2, T5) in `rea-engines.yml`.
2. **Vendoring (evo #243).** Add pwndbg, pwntools, WABT, EVMole and mitmproxy
   to the engine manifest (T1, T2, T5).
3. **Source library (T0).** Tag the 19 forks, add the source manifest and fork
   sync check, generate SBOMs.
4. **Components from source (2.3).** Ghidra 12.1.4 (Gradle, large), jadx,
   Frida 17.23.2 (large, multi-platform), pefile, protobuf-es, cfworker,
   xterm.js, uf2, har-schema. npm and Python packages are rebuilt from the
   fork and compared with the published package bytes; a mismatch is a
   finding.
5. **Integration (T3, T4).** Wire T1 outputs into REA's verifier lanes and
   EVO's product tests.
6. **REA 7.0.0 re-ingest** (`docs/engineering/REA-7.0.0-REINGEST-PLAN.md`),
   then repeat 2 to 5 at the new pins.
7. **Ratchet.** After two consecutive clean weekly runs and owner approval,
   `rea-engines` and `full-build` become required checks on `main`.

## 6. Cadence and cost

- Pull requests into `dev-daily`: only the components whose paths change.
- Promotion and release PRs (`fitment`, `main`): full T0 to T5 on Linux.
- Weekly: everything, all platforms.
- Expected Linux wall time for the full run is several hours (Ghidra and
  Frida dominate). Caches (cargo, Gradle, uv, npm, ccache) are keyed on the
  source manifest so unchanged components are not rebuilt.

## 7. Evidence and reporting

Each run writes one JSON and one Markdown report: per component, per level,
pass / finding / indeterminate / not run with reason, plus timings, SBOM and
the source manifest digest. Releases attach the report. Findings open or
update one issue per component.

## 8. Roles

- Agents implement each step as pull requests into `dev-daily`.
- The owner approves promotions and releases through omnibus PRs
  (Catylist ADR-0016), opens upstream PRs for fixes we carry
  (`code-noodling/upstream-contributions/`), and approves the ratchet.

## 9. Open items and future work

- Bootstrapping toolchains from source (reproducible-builds style) is not
  planned; revisit if the threat model requires it.
- macOS and Windows runners have limited minutes; T6 may run weekly only.
- Git LFS test data for unblob is excluded from EVO; T2 for unblob runs
  without it until the owner decides to fetch it in CI.
- The fork for mitmproxy / web-network-captures has not been created yet.
