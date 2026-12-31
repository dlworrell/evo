<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:4f12ce3b-a4a7-4391-9241-91534c2c97e3
-->

# EVO-005: Compatibility contract

Status: Proposed (issue #56); adopted when its pull request is merged

Decision: [ADR-0051](../adr/ADR-0051-stability-contract-and-release-baseline.md)

## 1. Purpose

This contract states what a user of EVO can rely on from one version to the next.
It covers two products with separate versions: the reusable C core and the
installed `evo` command. [Version surfaces](../engineering/version-surfaces.md)
explains where each version is recorded.

The covered interfaces are listed in
[`stability-baseline.json`](../engineering/stability-baseline.json). A check
compares that list with the source tree and with an installed `evo`.

## 2. Version steps

Versions are `MAJOR.MINOR.PATCH`. Every change to a covered interface is one of:

| Class | Before 1.0 | From 1.0 |
|---|---|---|
| none | any later or equal version | any later or equal version |
| additive | minor step | minor step |
| breaking | minor step | major step |

A change is compared with the branch that it merges into, so the version moves in
the same pull request as the interface.

## 3. The C core

The core is the header `catalyst/evo/evo.h`, `libcatalyst_evo.a` and
`catalyst-evo.pc`. It is a static library. EVO ships no shared library, so there
is no promise that a program can swap core versions without being rebuilt.
**Rebuild every consumer when the core version changes, and use the header and
the library from the same version.**

Within one major version, correct C source keeps compiling and keeps its meaning.

- Additive: a new function, type, macro or enumerator; and new fields at the end
  of a structure. A zero value in a new input field keeps the earlier behavior.
- Breaking: removing or renaming a public name; changing a function or callback
  signature, an enumerator's value or a macro's value; and removing, moving or
  retyping a field. A field whose size or offset changes counts as moved, even
  when its declared type reads the same.
- New enumerators may appear in a minor version. Handle unknown status and
  termination values.
- Use designated initializers, or clear a structure before you fill it. Positional
  initializers are not covered.
- Ownership, thread-safety, callback order and determinism are defined by
  [EVO-001](EVO-001-library-contract.md). A change to a policy that can alter a
  seeded run changes that policy's version macro, and is therefore breaking.
- Names that the header does not declare are private, even when the archive
  exports them.

Structure sizes and offsets are recorded for 64-bit Unix (LP64). They detect
accidental changes. They are not a promise that old object files keep working.

### Core checkpoints

`EVO_CHECKPOINT_FORMAT_VERSION` identifies the format. The library reads only the
format version it writes, and refuses others with an error. Changing the format is
breaking. There is no conversion: start the run again.

## 4. The `evo` command

| Surface | Additive | Breaking |
|---|---|---|
| Commands and options | a new command or optional option; a required option becoming optional | removing one; a new required option; an optional option becoming required |
| Exit statuses | a new status | removing a status or changing its number |
| Providers | a new identity | removing one or changing its implementation version |
| JSON formats | a new schema file | any change of constraint in an existing schema file |

A published schema file is fixed. A changed format gets a new file with the next
number, such as `evo-evidence-bundle-v2.schema.json`. Rewording a schema's title,
description or comment is not a change.

These formats are covered: the project manifest that you write, and every JSON
document that EVO writes with a schema in `docs/schemas/`.

These are not covered, and may change in any version: help text beyond the command
and option names, messages on standard error, the wording and layout of Markdown
reports, and measured times.

### Evidence and replay

- `evo report` reads every `v1` evidence document written by any version with the
  same major number.
- `evo replay` promises the same result only with the EVO version, provider
  versions, Clang and other tools that the evidence records. A later version may
  search differently. It then reports a mismatch (exit 24), never a false success.
  Keep the recorded version if you need to replay old evidence.
- Resuming an `evolve` checkpoint is promised only with the EVO version that wrote
  it. EVO refuses a checkpoint whose recorded baseline, analysis, seed, toolchain,
  workload, host, catalogue or policies differ. The
  [CLI guide](../guides/standalone-cli.md#checkpoints) lists each identity.

## 5. Supported systems

| Use | Supported | Checked in CI by |
|---|---|---|
| C core, and `evo --help`, `--version` | Linux x86-64 with GCC 13 or Clang 18; macOS with Apple Clang | CI, native build parity |
| `evo analyze`, `evolve`, `replay`, `report` | Ubuntu 24.04 x86-64 with Clang 18, Bubblewrap and unprivileged user namespaces | Standalone CLI |
| Build with CMake | 3.20 or later | native build parity |
| Build with Autotools | Autoconf 2.69, Automake 1.16, Libtool 2.4, GNU Make 4.0 or later | native build parity |
| Link the core from C | C17, through `pkg-config` or directly | installed core version parity |
| Target projects | C with a compile database whose entries use `arguments` and directory `.` | Standalone CLI |

Other 64-bit Linux systems and later compilers may work, but are not tested.
Windows is not supported. The core is not tested on 32-bit systems.

Release sources are the `make dist` archive with its SHA-256 file. Both build
frontends work from that archive without the repository.

## 6. How the contract is checked

`scripts/stability_baseline.py` has three commands:

- `record` writes the baseline and `tests/core_abi_test.c`.
- `check` fails when the header, exit statuses, schemas or an installed `evo`
  differ from the baseline, or when the release archive omits a decision record,
  specification or schema.
- `compare` classes the difference between two baselines and fails when the
  version step is too small.

To change a covered interface, make the change, move the version, build and
install `evo`, run `record`, and review the difference:

```sh
python3 scripts/stability_baseline.py record --evo /path/to/prefix/bin/evo
git diff docs/engineering/stability-baseline.json
```

Both build frontends compile `tests/core_abi_test.c`, so GCC and Clang each
confirm the constants, layouts, signatures and symbols.

The check cannot see a change of meaning that leaves the interface alone, such as
an existing option that starts to behave differently. Reviewers judge those with
the rules above.

## 7. After 1.0

- An interface is deprecated in a minor version, with its replacement named in the
  release notes, before a major version removes it.
- A security fix may refuse input that was accepted before. The release notes say so.
- Fixes go to the latest minor version. EVO does not promise older branches.
- The core and the command move separately. A new `evo` version alone does not
  mean that consumers of the C core must do anything.
