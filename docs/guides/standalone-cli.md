<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:6dcb2c9a-19ba-47d0-9e28-da967a22b6b5
-->

# Standalone CLI development guide

Status: Adopted implementation for [#93](https://github.com/dlworrell/evo/issues/93),
[#68](https://github.com/dlworrell/evo/issues/68) and
[#69](https://github.com/dlworrell/evo/issues/69). The canonical installed
executable is `evo`. It implements `analyze`, `evolve`, `replay` and `report`.
The package version is 0.43.0 development; the separately installed reusable C
core retains compatibility version 0.37.0. [ADR-0050](../adr/ADR-0050-installed-evolution-and-evidence-bundle.md)
records the decisions behind `evolve`, `replay` and the evidence bundle.
[EVO-005](../specs/EVO-005-compatibility-contract.md) states what stays compatible
between versions.

## Installation and dependencies

Use either frontend from a checkout:

```sh
cmake -S . -B build/cli -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="$PWD/build/evo-prefix"
cmake --build build/cli --parallel 2
cmake --install build/cli

# Alternative, independently supported frontend:
autoreconf -fvi
mkdir -p build/cli-autotools
cd build/cli-autotools
../../configure --prefix="$PWD/evo-prefix"
make -j2
make install
```

The inventory is the configured `bindir/evo`, `libdir/libcatalyst_evo.a`,
`includedir/catalyst/evo/evo.h` and `libdir/pkgconfig/catalyst-evo.pc`.
Autotools may additionally install its declared libtool metadata exclusion.
The program statically links private product code; no private `.so`, header,
schema file, Python launcher, checkout, build tree or test fixture is loaded at
runtime. The compiled strict parsers and fixed registries are its runtime
assets. JSON schemas under `docs/schemas` are reference/distribution material,
not a hidden runtime search path. The binary's system C/math/thread runtime
dependencies remain external and are inspected in hosted installation tests.
The Apache-2.0 repository license covers both EVO components. External Clang,
Bubblewrap, build tools and target dependencies retain their own licenses;
this change does not bundle them or add a package-manager dependency.

The current execution and output-publication profile requires Linux with
working unprivileged user/PID/network namespaces, Bubblewrap, Clang 18 exposed
as `clang`, and the explicitly declared target build/test commands. Supported
system-tool directories are `/usr/local/bin`, `/usr/bin` and `/bin`; install
runtimes there before invoking EVO. The example below additionally requires
CMake 3.20+ and a C17 `cc`. EVO validates required production provider identity,
implementation version and capabilities, probes isolation, and records the
observed Clang version before source capture. The Clang distribution line also
labels LLVM; it does not attest to a separate LLVM installation. Arbitrary
target dependency/toolchain identity declarations are not independently
authenticated by this draft. Unsupported tools, options, resource policy or
isolation fail closed. EVO never downloads missing runtimes.

Help/version do not probe providers. macOS can build and install the program
for these provider-free help surfaces; actual output publication is
Linux-only. Windows execution is not supported.

## Downloadable development binary

The active [Standalone CLI workflow](../../.github/workflows/standalone.yml)
builds both native frontends, relocates each installation, and requires the
complete real-provider installed contract before packaging. A successful job
uploads `standalone-linux-x86_64-<frontend>-<run-id>-<attempt>`, containing a
`.tar.gz` plus its SHA-256 sidecar. The tarball preserves the executable mode
that a direct Actions artifact upload would lose. After extracting the tarball,
enter its `evo-linux-x86_64-<frontend>` directory and run:

```sh
sha256sum -c SHA256SUMS
./bin/evo --version
./bin/evo --help
```

The archive contains `bin/evo`, the repository license, usage instructions,
`manifest.json`, complete file checksums, and ELF header, program-header,
dynamic-library, symbol-version, note and resolved-dependency reports.
The manifest records the actual checkout's source commit, declared compiler,
frontend, ELF machine, binary hash, required shared libraries and required
GLIBC symbol versions. Compare these with the destination loader, CPU and
libraries before use; the maximum GLIBC version alone is not a complete
compatibility test. No Clang, CMake, Bubblewrap or system runtime is bundled.
The package is a development build, not a release qualification or REA admission.

`scripts/package_standalone.py` rejects a missing/non-executable ELF, private
runtime library dependencies, unresolved shared libraries and RPATH/RUNPATH.
It extracts its own completed archive, verifies every checksum, and runs the
extracted help/version commands with an installation-only PATH before emitting
the archive checksum. Failure removes its incomplete download directory;
existing output is never overwritten. Package uploads fail if their files are
missing and run only after validation and packaging succeed.

`standalone-diagnostics-<frontend>-<run-id>-<attempt>` is a separate artifact
that may be retained even when a job fails. Those text reports are diagnostics,
not an installable package. Run 40592787634's original two-report archive is
the [before-change example](../engineering/reports/EVO-standalone-artifact-packaging-20261027.md).

Installing a binary does not provide kernel capabilities. In particular, a
jailed Linux host with `user.max_user_namespaces=0` still cannot run the current
analysis provider. Provider-free help/version and report keep their documented
behavior; packaging does not weaken the sandbox or install privileges.

## Complete small-project invocation

Put an installed `bin` directory on PATH, then run this from an unrelated
owner-controlled directory. All generated paths are explicit user inputs;
none refer to the EVO checkout. The sample's independently expected result is
42. It demonstrates baseline execution and analysis, not an optimization; the
next section continues to a measured one.

```sh
mkdir -m 700 project results
cat > project/main.c <<'C'
static int answer(void) { return 42; }
int main(void) { return answer() == 42 ? 0 : 1; }
C
cat > project/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.20)
project(sample C)
set(CMAKE_C_STANDARD 17)
add_executable(sample main.c)
CMAKE
cat > project/compile_commands.json <<'JSON'
[{"directory":".","file":"main.c","arguments":["cc","-std=c17","-c","main.c"]}]
JSON
cat > manifest.json <<'JSON'
{
  "schema":"catalyst.evo-project-manifest.v1",
  "manifest_id":"standalone-example-v1",
  "source":{
    "declared_identity":"answer-42-source-v1",
    "permitted_roots":["CMakeLists.txt","compile_commands.json","main.c"],
    "compilation_database":"compile_commands.json",
    "generated_source_policy":"reject"
  },
  "build":{
    "frontend":"cmake",
    "configure":["cmake","-S",".","-B","build"],
    "compile":["cmake","--build","build","--parallel","1"],
    "correctness":["build/sample"],
    "benchmark":["/bin/true"],
    "benchmark_required":false
  },
  "target":{"language":"c17","platforms":["host-c17"]},
  "dependencies":[{"name":"c-runtime","identity":"iso-c17"}],
  "toolchains":[{"name":"c-compiler","identity":"host-cc-and-clang-18"}],
  "environment":[{"name":"LANG","value":"C"},{"name":"LC_ALL","value":"C"}],
  "workloads":["answer-42"],
  "constraints":["immutable-input","no-network"],
  "search":{"seed":17,"population":2,"generations":1,"workers":1},
  "budgets":{
    "max_files":32,"max_file_bytes":65536,"max_total_bytes":262144,
    "max_path_bytes":512,"max_compilation_database_bytes":65536,
    "max_command_output_bytes":1048576,"max_evidence_bytes":4194304,
    "command_timeout_ms":30000,"max_memory_bytes":1073741824,
    "max_processes":32,"max_storage_bytes":33554432,"network_access":false
  },
  "artifacts":{"retention":"baseline-only","cleanup":"remove-derived-workspace"}
}
JSON
evo analyze --manifest manifest.json --input project --output results/analysis
evo report --evidence results/analysis --output results/report
```

`analyze` retains the exact parsed `manifest.json`, a native
`baseline/baseline.json` and immutable `baseline/snapshot`, native
`analysis/analysis.json`, `summary.json` and `report.md`. The selected successful
machine output is always one JSON summary on stdout after publication.
Diagnostics use stderr. The source directory is never a build workspace.
No Git commit, push, merge, deployment or downstream overwrite operation exists.

`report` needs no compiler or sandbox. It checks unique required root fields,
native schemas/versions, eligible state, fixed provider IDs, corresponding
baseline labels and file/unit/declaration counts, then writes a derived
summary/report to another new directory. It does not re-run source, validate
every nested record or authenticate bytes. Native FNV identities are diagnostic
labels; a matching label is not proof of correctness, integrity or admission.
The summary explicitly sets `derived_projection:true` and
`optimization_claim:false`.

## Evolve, replay and report

This example has a real opportunity. `digest_step` fills a 64-entry table on the
stack at every call, which GCC does even at `-O2`. Run it in the same directory.

```sh
mkdir -m 700 digest
cat > digest/digest.c <<'C'
unsigned int digest_step(unsigned int state, unsigned int byte)
{
    const unsigned int table[64] = {
        53U, 29U, 32U, 22U, 39U, 40U, 28U, 26U, 50U, 42U, 49U, 20U, 55U, 43U, 58U, 47U,
        0U, 57U, 37U, 2U, 8U, 15U, 24U, 31U, 7U, 38U, 36U, 21U, 52U, 60U, 27U, 56U,
        45U, 51U, 62U, 10U, 12U, 44U, 41U, 54U, 13U, 16U, 61U, 11U, 17U, 23U, 34U, 33U,
        14U, 3U, 48U, 18U, 35U, 59U, 1U, 4U, 5U, 9U, 63U, 25U, 46U, 6U, 19U, 30U};

    return (state >> 6U) ^ (table[(state ^ byte) & 63U] * 2654435761U);
}
C
cat > digest/main.c <<'C'
#include <stdlib.h>

unsigned int digest_step(unsigned int state, unsigned int byte);

int main(int argc, char **argv)
{
    const unsigned long rounds = argc > 1 ? strtoul(argv[1], NULL, 10) : 1UL;
    unsigned int state = 0U;

    for (unsigned long index = 0UL; index < rounds; index += 1UL) {
        state = digest_step(state, (unsigned int)index);
    }
    return argc > 1 || state == 53U * 2654435761U ? 0 : 1;
}
C
cat > digest/CMakeLists.txt <<'CMAKE'
cmake_minimum_required(VERSION 3.20)
project(digest C)
add_executable(digest main.c digest.c)
target_compile_options(digest PRIVATE -std=c17 -O2)
CMAKE
cat > digest/compile_commands.json <<'JSON'
[{"directory":".","file":"digest.c","arguments":["cc","-std=c17","-O2","-c","digest.c"]},
 {"directory":".","file":"main.c","arguments":["cc","-std=c17","-O2","-c","main.c"]}]
JSON
sed -e 's/standalone-example-v1/digest-example-v1/' \
  -e 's/answer-42-source-v1/digest-source-v1/' \
  -e 's/"main.c"\]/"digest.c","main.c"]/' \
  -e 's|build/sample|build/digest|' \
  -e 's|\["/bin/true"\]|["build/digest","20000000"]|' \
  -e 's/"benchmark_required":false/"benchmark_required":true/' \
  -e 's/answer-42/twenty-million-rounds/' \
  -e 's/"max_command_output_bytes":1048576/"max_command_output_bytes":16777216/' \
  manifest.json > digest.json
evo analyze --manifest digest.json --input digest --output results/digest-analysis
evo evolve --manifest digest.json --input digest \
  --evidence results/digest-analysis --output results/digest-bundle \
  --checkpoint results/digest-checkpoint
evo replay --manifest digest.json --input digest \
  --evidence results/digest-bundle --output results/digest-replay
evo report --evidence results/digest-bundle --output results/digest-report
cat results/digest-bundle/champion/candidate.patch
```

### What `evolve` does

`evolve` repeats the analysis and stops with exit 3 if the evidence does not
describe this manifest, source and toolchain. It then searches combinations of
the recorded opportunities, using the manifest's `search` settings. Each
candidate is built, checked and timed in its own workspace. The best one is built
and timed again, in ten pairs with the baseline. It is published only if it is at
least 2% faster and wins at least nine of the ten pairs. Otherwise the next one is
tried, up to three. Exit 23 means that none passed.

The manifest needs `benchmark_required:true` and a benchmark command that runs for
100 milliseconds or more. Runs are timed from outside the sandbox, to about 10
milliseconds, so shorter ones hide real gains. The project is never changed.

### The evidence bundle

| Path | Content |
|---|---|
| `report.md`, `summary.json` | The result, derived from `evidence.json` |
| `evidence.json` | Identities, providers, policies, measurement, changed byte ranges in the baseline and in the champion, claims and limits |
| `champion/candidate.patch` | The source change, as a unified diff |
| `champion/` | The recipe, transformations, checks and raw timings behind it |
| `disqualified/` | Finalists that failed, each with its reason in `evidence.json` |
| `search/` | Every evaluated recipe and the order of the search |
| `manifest.json`, `baseline/`, `analysis/` | The inputs, including a copy of the source |
| `SHA256SUMS` | Checksums of every other file; also works with `sha256sum -c` |

Apply the patch to the same source with `git apply` or `patch -p1`. The bundle
contains the project's source, so share it only with people who may see that.
The checksums find changed files. They are not a signature and do not show who
made the bundle.

### What `replay` does

`replay` needs the same manifest and source. It checks the bundle, derives the
search, candidate and patch again and compares them byte for byte. Then it builds,
checks and times the champion again. New times are expected to differ; the
champion must still be faster. Exit 24 names the first difference. A new compiler
or processor can be one, because EVO records both. Exit 3 means that the bundle
itself is damaged or incomplete.

`report` needs no compiler. On a bundle or a replay it checks every file and
writes the same `summary.json` and `report.md` again.

### Checkpoints

`--checkpoint` names a file for the evaluations finished so far. `evolve`
replaces it atomically after each one. To continue after an interruption, run the
same command with `--resume` added. A resumed search takes the same path as an
uninterrupted one and does not repeat finished work. Without `--resume`, an
existing checkpoint is refused, never overwritten. `replay --checkpoint` only
compares the checkpoint with the bundle.

A checkpoint file is an identity record around an evaluation journal
([`catalyst.evo.evaluation-journal.v1`](../schemas/evo-evaluation-journal-v1.schema.json)).
The journal alone names only the baseline, the analysis and the results. The
identity record is what makes `evolve` refuse a checkpoint from another run:

| Changed since the checkpoint | Recorded identity that differs |
|---|---|
| Source or manifest | `baseline_fingerprint` |
| Analysis result | `analysis_fingerprint` |
| Seed | `random_seed` |
| Toolchain declared in the manifest, or the Clang version | `toolchain_identity` |
| Workload, hardware or operating system | `workload_identity` |
| Transformation catalogue | `catalogue_identity`, `catalogue_version` |
| Search, mutation, crossover, repair, orchestration or evaluation policy | the policy identities and versions |

## Paths, environment and failure contract

Relative arguments resolve from the invocation directory. No hidden source,
cache, credential or network location is inferred. Symlink components, `..`,
control characters, overlong paths and special files are rejected. Output must
be a new directory disjoint from source/evidence. Its existing parent must
belong to the effective user and be unwritable by group/others; direct output
under shared `/tmp` is rejected, so first create a private directory there.
Existing output, including dangling symlinks and concurrent creators, is never
replaced. The supported host, system installation and same-UID host processes
are trusted; this is not isolation from a compromised host.

Before Linux analysis probes, inherited environment state is cleared. Host
tools receive only fixed PATH and C locale. Bubblewrap clears target
environment, then supplies fixed PATH and explicitly declared manifest entries.
The manifest cannot override PATH. All target execution retains the provider's
network isolation and resource limits. No weaker fallback is selected.

The CLI caps manifests at 1 MiB, paths at 4095 bytes, individual source files
at 16 MiB, total source at 128 MiB and source inventory at 65,536 files.
Manifest JSON is bounded to 262,144 tokens/depth 64. Native analysis records
are bounded by kind (65,536; 4,096 translation units), with 16 MiB evidence.
The report reader caps each native JSON file at 16 MiB and 1,048,576 tokens /
depth 64; exceeding its token cap fails closed and may require a later reader
profile for larger native outputs. Execution budget ceilings are 600 seconds
per command, 2 GiB address space, 128 descendants, 1 GiB workspace storage and
64 MiB captured command output. A manifest can request lower limits. Clang
writes its syntax tree as command output, about 10 to 40 KiB for each source line,
so real projects need far more than the 1 MiB used above. Owned
stage cleanup is bounded to depth 128 and one million entries.

| Exit | Meaning in this guide |
|---:|---|
| 0 | Complete output committed, or requested help/version emitted |
| 1 | Internal, publication, stdout or cleanup failure |
| 2 | Usage/argument error |
| 3 | Invalid configuration/evidence, unavailable operation/provider/tool/platform |
| 10 | Source ingestion/capture failure |
| 11 | Baseline configure/build failure |
| 12 | Baseline correctness failure |
| 13 | Required baseline benchmark ineligible |
| 20 | Analysis failure |
| 21 | A candidate's source could not be written |
| 22 | A candidate could not be evaluated |
| 23 | No candidate passed the confirmation run; nothing is published |
| 24 | Replay found a difference from the recorded bundle |
| 70 | Allocation, parser/input or execution resource exhaustion |
| 130 | SIGINT/SIGTERM handled before commit, after owned work stops and cleanup succeeds |

SIGINT/SIGTERM request cooperative cancellation. The sandbox supervisor stops
and joins owned work; the CLI removes only its own unpublished stage and
publishes no partial successful directory. `evolve --checkpoint` keeps the
evaluations finished so far; without that option nothing is kept.
The complete directory becomes visible with Linux atomic no-replace rename.
If commit wins the race with a signal, complete output remains. A later parent
fsync/stdout failure reports exit 1 while retaining committed output. This is
an atomic-visibility guarantee, not a power-loss recovery guarantee. Cleanup
failure overrides interruption with exit 1 and identifies the owned staging
path. SIGKILL/host failure cannot run cooperative cleanup; inspect any retained
`.evo-run-*` directory before manually removing it.

## Qualification and remaining work

`tests/product_cli_test.c` is normative for both frontends. Run
`python3 tests/test_standalone_cli.py --prefix /absolute/installed-prefix`
for provider-free paths and observed availability behavior. For qualification,
use `--require-providers`: no unavailable-runtime skip or fake provider is
accepted. The active Standalone CLI workflow does this for relocated
CMake/Clang and Autotools/GCC installations, checks dynamic dependencies and
RPATH, and exercises real analysis/report, build/correctness failures,
attempted input mutation, resource exhaustion and active SIGINT/SIGTERM.
`python3 tests/test_standalone_evolution.py --prefix /absolute/installed-prefix`
qualifies `evolve`, `replay`, `report` and checkpoints on two C projects. It
always needs the real providers and takes about a minute.
AES-BLD independently checks install inventories/core symbols and distcheck.
The archive includes this guide, ADR, workflow proposal and installed contract test.

The workflow is `.github/workflows/standalone.yml`; the matching reviewed copy
remains at `docs/engineering/ci/standalone.yml`. It is a required
source-optimizer gate in the release-readiness catalog.

Known limits of this version:

- Compile database entries must use the `arguments` form with directory `.`.
- Four transformations exist, so many projects have nothing to improve.
- Peak memory is not measured.
- Linux is the only platform that runs `analyze`, `evolve` and `replay`.
- No independent security and release review has been done. It does not hold #93.
  The owner decides on it with the 1.0 release, [#56](https://github.com/dlworrell/evo/issues/56).

There is no third-party provider ABI or runtime plugin search. REA remains an
external reference; this work changes no REA intake or admission decision.
See [ADR-0047](../adr/ADR-0047-standalone-cli-development-boundary.md).
