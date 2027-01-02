# EVO evolution

The change in `champion/candidate.patch` took 32.0% less time than the baseline.

| Measured | Value |
|---|---|
| Baseline median | 112189555 ns |
| Champion median | 76245312 ns |
| Paired runs the champion won | 10 of 10 |
| Workload | `macc-output-lookups` |
| Hardware | `x86_64; Intel(R) Xeon(R) Processor @ 2.30GHz` |
| Toolchain | `c-compiler=host-gcc; analysis=Ubuntu clang version 18.1.3 (1ubuntu1)` |
| Baseline identity | `fnv1a64-v1:99d96a08ea6e4c41` |
| Champion identity | `fnv1a64-v1:134eb77723cb3584` |

## What this shows

- The champion is the best verified candidate found within the recorded bounded search.
- On the recorded host and workload, the champion ran faster than the baseline in a confirmation run separate from the search.
- Every declared build and correctness command passed on the champion, and Clang accepted each changed translation unit.

## Limits

- The result applies to the recorded source, toolchain, host and workload. It is not a claim about other machines, inputs or compilers.
- The search is bounded and seeded. It does not show that no better program exists.
- Correctness evidence is limited to the project's own declared commands and the transformation's checked preconditions.
- Timing includes the sandbox start-up of each run and has a resolution of about 10 milliseconds, so it suits workloads of 100 milliseconds or more. Peak memory is not measured.
- FNV labels are diagnostic identities. SHA256SUMS detects changed bytes but is not a signature.
- The project's toolchain names are as declared in its manifest; the built programs are bound by SHA-256.

This page is derived from `evidence.json`, which is the authority.
