<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:130bd462-95ab-4b1d-ae0b-bfe5a3ddfa67
-->

# ADR-0050: Installed evolution, replay and the evidence bundle

Status: Accepted (issues #93, #68 and #69)
Acceptance: accepted by Donovan Worrell, as owner decision, by merging this status change.

Date: 2026-12-26

## Context

ADR-0047 delivered an installed `evo` with `analyze` and `report`. `evolve` and
`replay` returned exit 3. The private foundation already had every stage they
need: analysis, recipes, transformations, isolated candidates, assurance,
measurement, seeded search and checkpoints. Nothing connected them for a user,
and nothing wrote a result that someone else could check.

Running the foundation on real code also showed three gaps. The analyzer
recorded no opportunities, so search had no targets. None of the three
transformations changed what an optimizing compiler produces. Limits sized for
fixtures refused ordinary source files.

## Decision

### One session for every operation

`analyze`, `evolve` and `replay` open the same session. It parses the manifest,
plans the providers, captures the baseline and analyzes it inside the
operation's private stage. `evolve` and `replay` do not trust the analysis they
are given: they repeat it and require the same baseline and analysis identities.

### Eligibility comes from the syntax tree

The analysis provider records each node that a catalogue transformation can
apply to. Search proposes only those pairs. An opportunity is an invitation to
try, not a claim of benefit.

### A transformation that helps optimized builds

Catalogue version 2 adds `catalyst.evo.c.constant-table-to-static`. GCC rebuilds
a function-local `const` table on the stack at every call. The transformation
gives the table static storage when the tree shows that its elements are
constant and that its address never leaves the function. The edit covers only the
declaration up to the table's name, so comments in the initializer are untouched.

### Search, then confirm

Search measures each distinct recipe once and keeps the outcome in an evaluation
journal. Search results are selected for looking good, so they cannot prove an
improvement. The best recipe is therefore built, checked and measured again from
scratch, in ten baseline/candidate pairs run in balanced order. It becomes the
champion only when all of these hold:

- every declared build and correctness command passes, and Clang accepts each
  changed translation unit;
- the measurement policy calls it faster, by at least 2%; and
- a one-sided sign test over the ten pairs has a probability of at most 1/60
  under no effect. Nine or ten wins pass. Ties and incomplete runs count against
  the candidate.

No sample is discarded, and there is no range limit. One run that the host
interrupted would otherwise void the whole measurement, which happened in about
one replay in 25 during testing. The median and the sign test are not moved much
by one such run, and it counts against the candidate if it falls on its side.

A finalist that fails is kept under `disqualified/` with its reason, and the next
one is tried. At most three are tried, so the chance of a false champion in one
run stays at or below 1/20. With no champion, `evolve` returns exit 23 and
publishes nothing.

### The bundle

`evolve` publishes one directory. `evidence.json`
(`catalyst.evo.evidence-bundle.v1`) states identities, providers, policies,
environment, search bounds, measurement, changed ranges, disqualified finalists,
claims and limitations. It refers to the native evidence of each stage, which the
bundle also holds, with the baseline source and `champion/candidate.patch`.
`summary.json` and `report.md` are derived from `evidence.json`.

`SHA256SUMS` covers every other file. `report` and `replay` require the listed
set to be exactly the files present, all unmodified. This detects damage and
substitution of single files. It is not a signature: someone who can rewrite the
bundle can rewrite the sums.

### Replay

`replay` verifies the bundle, then derives everything again from the caller's
manifest and source. It reruns the search from the recorded journal, without
measuring, and requires byte-identical search, recipe, transformation, candidate
and patch files. It builds, checks and measures the champion afresh, with a sign
test risk of 1/20 because only one candidate is tested. A difference returns exit
24. Times are not compared with the recorded ones. A forged bundle with fresh
checksums fails here, because replay derives the content instead of reading it.

### Checkpoints

`--checkpoint` names a file that `evolve` rewrites atomically after each
evaluation. It holds the journal inside the product checkpoint format, whose
identity record binds it to the baseline, analysis, seed, toolchain, workload,
host and policies. The [guide](../guides/standalone-cli.md#checkpoints) lists each
identity and the change it detects. `--resume` is needed to use an
existing file. The seeded search then runs again from the start and takes finished
outcomes from the journal, so it follows the same path. `replay --checkpoint`
only compares that journal with the bundle's.

### Patches

`candidate.patch` was one hunk that replaced each whole file. It is now a unified
diff with three lines of context. It still applies only to the recorded baseline.

### Limits

The ceiling for captured command output rises from 4 MiB to 64 MiB, because Clang
writes the syntax tree of an ordinary source file as tens of MiB of JSON. The
manifest still sets the actual limit.

## Human-readable abstraction

ADR-0026's accelerated-representation gate is not applicable. The journal is an
ordered list that is scanned directly. Reuse is by exact recipe identity, and
`replay` recomputes the result from the reference path. `search/search.md`, the
stage Markdown files and `report.md` are complete projections of their JSON.

## Consequences

- A user can run the documented four commands on a C project and get a patch that
  another person can check on their own machine.
- The bundle contains the project's source. Share it as you would the source.
- Results cover the recorded host, workload and toolchain only. The report says so.
- Each run is timed from outside the sandbox, with a resolution of about 10 ms.
  Workloads should run for 100 ms or more.
- Only `arguments`-form compile database entries with directory `.` are supported.

## Alternatives rejected

- Accepting the search winner without a second measurement: picking the best of
  several noisy results overstates it.
- A bootstrap interval or t-test: both need assumptions about timing noise that a
  sign test does not.
- Saving random-generator state in the checkpoint: rerunning the seeded search is
  simpler, and it checks itself.
- Trusting recorded files in `replay` after checking their sums: it would confirm
  only that the bundle was not damaged.

## Verification

`tests/test_standalone_evolution.py` runs an installed `evo` with real providers
on an oracle project and on an unmodified excerpt of public-domain fpgatools code. It checks
bundles with `hashlib`, `git apply` and an ordinary build, and covers changed,
missing, added, unsealed and forged evidence, changed source, SIGINT, SIGTERM,
resume, no champion and a missing benchmark. The Standalone CLI workflow runs it
for both build frontends and is a required release gate.
