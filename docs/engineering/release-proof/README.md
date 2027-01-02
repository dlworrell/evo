<!-- SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Retained proof for EVO 1.0

This is the source-optimization proof that the [1.0 gate](../../roadmap.md#10-gate)
asks for (issue #69). An installed `evo` improved real C code that was not
written for EVO, and then reproduced the result.

- **Project:** the wire tables of fpgatools, unmodified
  ([details](../../../tests/fixtures/representative-c/README.md)).
- **Change:** two constant tables in `wire_pins.c` became `static`. The patch is
  [`evolve/champion/candidate.patch`](evolve/champion/candidate.patch). No
  compiler option changed.
- **Result:** 32% less time than the baseline, and faster in 10 of 10 paired runs.
- **Replay:** `evo replay` built the same candidate and measured 32% again with
  fresh runs.
- **Made with:** EVO 0.43.0 on 2027-01-02, from the same C source as release #295.
  The installed Clang build was used.

## What is here

| Path | Content |
|---|---|
| `evolve/` | The complete bundle that `evo evolve` published |
| `evolve/report.md` | The result and its limits, for people |
| `evolve/evidence.json` | The providers, policies, measurements and limits |
| `replay/` | The report, evidence and checksum list of `evo replay` |

The replay published the same source, search, recipe and patch files as
`evolve/`. Its baseline record, assurance, measurement, evidence, summary and
report are its own. `replay/SHA256SUMS` lists every file.

## Check it

```sh
(cd evolve && sha256sum --check SHA256SUMS)
python3 -m unittest tests/test_release_proof.py
```

To repeat the run on a Linux host with Clang 18 and Bubblewrap, from the
repository root:

```sh
project=tests/fixtures/representative-c
evo analyze --manifest $project.manifest.json --input $project --output analysis
evo evolve --manifest $project.manifest.json --input $project --evidence analysis --output evolved
evo replay --manifest $project.manifest.json --input $project --evidence evolved --output replayed
```

Times differ between hosts. CI repeats the proof with both build frontends on
every change (`tests/test_standalone_evolution.py`).

## Limits

The result holds for the recorded source, toolchain, host and workload. It does
not show that no better program exists. `evolve/report.md` lists every limit.

Make the proof again with the 1.0.0 program, because the bundle records the
product version, and replay is only promised with the version that wrote it
([EVO-005](../../specs/EVO-005-compatibility-contract.md)).
