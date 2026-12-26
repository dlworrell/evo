<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:ce80bc33-c6a5-46a8-9ecc-a501f3d350a5
-->

# ADR-0051: Stability contract and release baseline

Status: Proposed (issue #56)

Date: 2026-12-26

## Context

Issue #56 asks for compatibility rules that are documented and that a machine can
check, before EVO becomes 1.0. EVO had neither. EVO-001 recorded what each core
version changed, but nothing stopped an accidental change to a structure, exit
status or schema. The source archive also omitted 39 decision records, three
specifications, three schemas, the notice file and `tests/CMakeLists.txt`. A CMake
build with tests failed from it, and no CI job had tried one.

## Decision

1. [EVO-005](../specs/EVO-005-compatibility-contract.md) is the compatibility
   contract. The C core and the `evo` command have separate rules and versions.
2. The core promises source compatibility within a major version, not binary
   compatibility. It ships only as a static library, so consumers rebuild anyway.
3. A published schema never changes. A new format is a new numbered file.
4. `docs/engineering/stability-baseline.json` records the covered interfaces.
   CI compares it with the source and with each frontend's installed command, and
   compares it with the target branch to require a large enough version step.
5. A generated C test makes both compilers confirm the core's constants, layouts,
   signatures and symbols.
6. CI makes the release archive, then builds, installs and exercises `evo` from it
   with each frontend. One archive and its SHA-256 file are retained.
7. This change does not move either version. Releasing 1.0 stays the owner's
   decision, through the existing Release workflow.

## State of issue #56

| Criterion | State |
|---|---|
| Earlier roadmap issues completed or deferred | #93, #68 and #69 are merged into `dev-daily`. Energy evidence (#125) and REA recovery (#132) are not finished. This record proposes to defer both past 1.0; the owner decides. Neither is part of the product proof: #125 adds a second kind of measurement, and #132 is a separate way to obtain source |
| End-to-end proof retained | `tests/test_standalone_evolution.py`, run by Standalone CLI for both frontends |
| Equivalent frontends | Native build parity, Standalone CLI and installed core version parity |
| Sanitizers, analyzers, fuzzing, replay, checkpoints, isolation, benchmarks, security | Required by [release readiness](../engineering/EVO-release-readiness.md) for the released commit |
| Every changed range can be traced | The evidence bundle, ADR-0050 |
| Compatibility rules documented and checkable | EVO-005 and this record |
| Clean installations and archives give the same command | Standalone CLI, including the source archive jobs |
| EVO never publishes optimized output downstream | `evo` writes only to its output directory and has no network access |

## Human-readable abstraction

ADR-0026's accelerated-representation gate is not applicable. The baseline is
ordered plain JSON that is compared entry by entry. Schemas appear in it as
SHA-256 digests of their constraints. A digest only detects a difference; the
schema files stay the authority, and `check` recomputes every digest from them.

## Consequences

- A pull request that changes a covered interface must also move the version and
  record the baseline. Otherwise CI fails and names the change.
- Two interface changes in one release cycle each move the version.
- Changes of behavior behind an unchanged interface still need review.

## Alternatives rejected

- `libabigail` or `abi-compliance-checker`: they compare shared libraries, which
  EVO does not ship, and they do not cover the command or the schemas.
- Promising binary compatibility: configuration structures have grown at almost
  every version. Freezing them would need padding or size fields, which no
  consumer has asked for.
- Classing schema changes as compatible or not: the v1 schemas refuse unknown
  members, so even an added member breaks a strict reader.

## Verification

`tests/test_stability_baseline.py` covers each class of change and the archive
inventory. `tests/core_abi_test.c` runs in both frontends. The Standalone CLI
workflow runs `check`, `compare` and the archive builds.
