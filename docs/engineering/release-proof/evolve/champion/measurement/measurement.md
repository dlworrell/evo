# EVO Candidate Measurement and Fitness

- Candidate: `fnv1a64-v1:134eb77723cb3584`
- Assurance: `fnv1a64-v1:4932824e6b913e94`
- Baseline: `fnv1a64-v1:99d96a08ea6e4c41`
- Policy: `catalyst.evo.product-confirmation-measurement.v1`
- Policy fingerprint: `fnv1a64-v1:bc166d316f46f5e4`
- Measurement provider: `catalyst.evo.provider.linux-bwrap.v1`
- Condition fingerprint: `fnv1a64-v1:d4dd45b25c1c9398`
- Hardware: `x86_64; Intel(R) Xeon(R) Processor @ 2.30GHz`
- Operating system: `Linux 6.18.44-fc-v5796`
- Compiler: `c-compiler=host-gcc; analysis=Ubuntu clang version 18.1.3 (1ubuntu1)`
- Linker: `c-compiler=host-gcc; analysis=Ubuntu clang version 18.1.3 (1ubuntu1)`
- Optimization flags: `fnv1a64-v1:cc336339f8ae9fce`
- Environment: `fnv1a64-v1:4fb76c12f5b595f2`
- Dataset: `macc-output-lookups`
- Baseline binary: `sha256:582b13f7c5034f0b073ed8cfd13c58fa2e1d835f14778575e26bb7a90ed658fd`
- Candidate binary: `sha256:114fa962a541530b36bf76e58b004ac61ccbd0807471bfd06a57e0be752b53d2`
- Overall comparison: **faster**
- Fitness available: **yes**

Correctness authority is unchanged from candidate assurance; performance evidence cannot alter it.

## Workload policy

| Workload | Order | Warmups | Repetitions | Min included | Outlier policy | Outlier deviation ns | Max range ppm | Tolerance ppm | Min improvement ppm | Timeout ms | Weight | Peak-memory mix | Binary-size mix |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| macc-output-lookups | alternate-baseline-first | 1 | 10 | 10 | none | 0 | 4294967295 | 10000 | 20000 | 30000 | 1 | 0 | 1 |

## Workload results

| Workload | Comparison | Baseline ns | Candidate ns | Baseline range ppm | Candidate range ppm | Included B/C | Runtime improvement | Memory improvement | Reliability improvement | Maintainability improvement |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| macc-output-lookups | faster | 112189555 | 76245312 | 64164 | 36069 | 10/10 | 0.32038849784188911 | -0.0030876109610189118 | 0 | 0 |

## Raw sample trace

| Seq | Pair | Workload | Phase | Subject | Completed | Timed out | Failed | Condition | Runtime ns | Memory bytes | Binary bytes | Reliability ppm | Maintainability ppm | Exclusion |
|---:|---:|---|---|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| 0 | 0 | macc-output-lookups | warmup | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 112519572 | 0 | 20728 | 1000000 | 1000000 | none |
| 1 | 0 | macc-output-lookups | warmup | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 75892365 | 0 | 20792 | 1000000 | 1000000 | none |
| 2 | 0 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 113126800 | 0 | 20728 | 1000000 | 1000000 | none |
| 3 | 0 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 75911759 | 0 | 20792 | 1000000 | 1000000 | none |
| 4 | 1 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 76284487 | 0 | 20792 | 1000000 | 1000000 | none |
| 5 | 1 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 113237897 | 0 | 20728 | 1000000 | 1000000 | none |
| 6 | 2 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 109423201 | 0 | 20728 | 1000000 | 1000000 | none |
| 7 | 2 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 75431908 | 0 | 20792 | 1000000 | 1000000 | none |
| 8 | 3 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 76206137 | 0 | 20792 | 1000000 | 1000000 | none |
| 9 | 3 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 113004727 | 0 | 20728 | 1000000 | 1000000 | none |
| 10 | 4 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 110788631 | 0 | 20728 | 1000000 | 1000000 | none |
| 11 | 4 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 75547416 | 0 | 20792 | 1000000 | 1000000 | none |
| 12 | 5 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 77881200 | 0 | 20792 | 1000000 | 1000000 | none |
| 13 | 5 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 111930415 | 0 | 20728 | 1000000 | 1000000 | none |
| 14 | 6 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 112448696 | 0 | 20728 | 1000000 | 1000000 | none |
| 15 | 6 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 76408133 | 0 | 20792 | 1000000 | 1000000 | none |
| 16 | 7 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 76898941 | 0 | 20792 | 1000000 | 1000000 | none |
| 17 | 7 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 111911926 | 0 | 20728 | 1000000 | 1000000 | none |
| 18 | 8 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 109617948 | 0 | 20728 | 1000000 | 1000000 | none |
| 19 | 8 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 75417702 | 0 | 20792 | 1000000 | 1000000 | none |
| 20 | 9 | macc-output-lookups | recorded | candidate | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 78167829 | 0 | 20792 | 1000000 | 1000000 | none |
| 21 | 9 | macc-output-lookups | recorded | baseline | yes | no | no | fnv1a64-v1:d4dd45b25c1c9398 | 116621725 | 0 | 20728 | 1000000 | 1000000 | none |

## Fitness

| Component | Value | Weight | Contribution |
|---|---:|---:|---:|
| correctness | 1 | 1 | 1 |
| performance | 0.32038849784188911 | 1 | 0.32038849784188911 |
| memory_use | -0.0030876109610189118 | 0.01 | -3.0876109610189117e-05 |
| reliability | 0 | 0 | 0 |
| maintainability | 0 | 0 | 0 |
| constraint_penalty | 0 | 1 | -0 |

Recorded scalar total: `1.320357621732279`

The scalar total is the sum of the recorded component contributions above. No default consumer objective is supplied.

A later selected result may be described only as the **best verified candidate found within the recorded bounded search contract**; this evidence does not claim a globally optimal program.
