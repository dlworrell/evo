# EVO Structured Recipe Search

- Policy: `catalyst.evo.product-search-policy.v1`
- Baseline: `fnv1a64-v1:99d96a08ea6e4c41`
- Analysis: `fnv1a64-v1:84504fcee1f6774e`
- Catalogue: `catalyst.evo.c.ast-transformations`

Raw C source bytes are never mutation or crossover authority. Exact recipe records, live recipe reconstruction, evaluation mappings, and the EVO core result remain authority.

## Operator events

| Ordinal | Generation | Index | Operator | Parent A | Parent B | Result recipe | Status | Rejection |
|---:|---:|---:|---|---|---|---|---|---|
| 0 | 0 | 0 | initialize |  |  | fnv1a64-v1:312583c269059e01 | success | none |
| 1 | 0 | 1 | initialize |  |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 2 | 0 | 2 | initialize |  |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 3 | 0 | 3 | initialize |  |  | fnv1a64-v1:312583c269059e01 | success | none |
| 4 | 0 | 4 | initialize |  |  | fnv1a64-v1:312583c269059e01 | success | none |
| 5 | 0 | 5 | initialize |  |  | fnv1a64-v1:312583c269059e01 | success | none |
| 6 | 0 | 6 | initialize |  |  | fnv1a64-v1:312583c269059e01 | success | none |
| 7 | 0 | 7 | initialize |  |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 8 | 1 | 0 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 9 | 1 | 1 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 10 | 1 | 0 | mutation-replace | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 11 | 1 | 1 | mutation-parameterize | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 12 | 1 | 2 | crossover | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | success | none |
| 13 | 1 | 3 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 14 | 1 | 2 | mutation-remove | fnv1a64-v1:312583c269059e01 |  |  | invalid-argument | recipe-invalid |
| 15 | 1 | 3 | mutation-parameterize | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 16 | 1 | 4 | mutation-reorder | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 17 | 1 | 6 | crossover | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 18 | 1 | 7 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:312583c269059e01 | success | none |
| 19 | 1 | 6 | mutation-parameterize | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 20 | 1 | 5 | clone | fnv1a64-v1:15da6fb82d6f4c2e |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 21 | 2 | 0 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 22 | 2 | 1 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 23 | 2 | 0 | mutation-remove | fnv1a64-v1:15da6fb82d6f4c2e |  |  | invalid-argument | recipe-invalid |
| 24 | 2 | 1 | mutation-parameterize | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 25 | 2 | 2 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 |  | invalid-argument | recipe-invalid |
| 26 | 2 | 3 | crossover | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e |  | invalid-argument | recipe-invalid |
| 27 | 2 | 3 | mutation-add |  |  |  | genome-corrupt | recipe-invalid |
| 28 | 2 | 4 | mutation-reorder | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 29 | 2 | 5 | mutation-replace | fnv1a64-v1:312583c269059e01 |  |  | recipe-invalid | recipe-invalid |
| 30 | 2 | 6 | clone | fnv1a64-v1:15da6fb82d6f4c2e |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 31 | 2 | 7 | clone | fnv1a64-v1:15da6fb82d6f4c2e |  | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 32 | 3 | 0 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 33 | 3 | 1 | crossover | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | success | none |
| 34 | 3 | 2 | mutation-remove | fnv1a64-v1:15da6fb82d6f4c2e |  |  | invalid-argument | recipe-invalid |
| 35 | 3 | 3 | mutation-reorder | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 36 | 3 | 4 | mutation-remove | fnv1a64-v1:15da6fb82d6f4c2e |  |  | invalid-argument | recipe-invalid |
| 37 | 3 | 5 | mutation-replace | fnv1a64-v1:15da6fb82d6f4c2e |  |  | recipe-invalid | recipe-invalid |
| 38 | 3 | 6 | mutation-remove | fnv1a64-v1:15da6fb82d6f4c2e |  |  | invalid-argument | recipe-invalid |
| 39 | 3 | 7 | mutation-add | fnv1a64-v1:15da6fb82d6f4c2e |  | fnv1a64-v1:50bb34a013118a78 | success | none |

## Ordered lineage

| Generation | Index | Operator | Operator events | Recipe | Parent A | Parent B | Valid | Evaluated | Total | Rejection | Winner |
|---:|---:|---|---:|---|---|---|---|---|---:|---|---|
| 0 | 0 | initialize | 1 | fnv1a64-v1:312583c269059e01 |  |  | yes | yes | 1.0199516226861427 | none | no |
| 0 | 1 | initialize | 1 | fnv1a64-v1:15da6fb82d6f4c2e |  |  | yes | yes | 1.2321162887083354 | none | no |
| 0 | 2 | initialize | 1 | fnv1a64-v1:15da6fb82d6f4c2e |  |  | yes | yes | 1.2321162887083354 | none | no |
| 0 | 3 | initialize | 1 | fnv1a64-v1:312583c269059e01 |  |  | yes | yes | 1.0199516226861427 | none | no |
| 0 | 4 | initialize | 1 | fnv1a64-v1:312583c269059e01 |  |  | yes | yes | 1.0199516226861427 | none | no |
| 0 | 5 | initialize | 1 | fnv1a64-v1:312583c269059e01 |  |  | yes | yes | 1.0199516226861427 | none | no |
| 0 | 6 | initialize | 1 | fnv1a64-v1:312583c269059e01 |  |  | yes | yes | 1.0199516226861427 | none | no |
| 0 | 7 | initialize | 1 | fnv1a64-v1:15da6fb82d6f4c2e |  |  | yes | yes | 1.2321162887083354 | none | no |
| 1 | 0 | mutation-replace | 2 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 1 | 1 | mutation-parameterize | 2 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 1 | 2 | mutation-remove | 2 |  | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 1 | 3 | mutation-parameterize | 2 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | no | no | 0 | recipe-invalid | no |
| 1 | 4 | mutation-reorder | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 1 | 5 | clone | 1 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e |  | yes | yes | 1.2321162887083354 | none | no |
| 1 | 6 | mutation-parameterize | 2 |  | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 1 | 7 | crossover | 1 | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | yes | yes | 1.0199516226861427 | none | no |
| 2 | 0 | mutation-remove | 2 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 2 | 1 | mutation-parameterize | 2 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 2 | 2 | crossover | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:312583c269059e01 | no | no | 0 | recipe-invalid | no |
| 2 | 3 | mutation-add | 2 |  | fnv1a64-v1:312583c269059e01 | fnv1a64-v1:15da6fb82d6f4c2e | no | no | 0 | recipe-invalid | no |
| 2 | 4 | mutation-reorder | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 2 | 5 | mutation-replace | 1 |  | fnv1a64-v1:312583c269059e01 |  | no | no | 0 | recipe-invalid | no |
| 2 | 6 | clone | 1 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e |  | yes | yes | 1.2321162887083354 | none | no |
| 2 | 7 | clone | 1 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e |  | yes | yes | 1.2321162887083354 | none | no |
| 3 | 0 | crossover | 1 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | yes | yes | 1.2321162887083354 | none | no |
| 3 | 1 | crossover | 1 | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | fnv1a64-v1:15da6fb82d6f4c2e | yes | yes | 1.2321162887083354 | none | no |
| 3 | 2 | mutation-remove | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 3 | 3 | mutation-reorder | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 3 | 4 | mutation-remove | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 3 | 5 | mutation-replace | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 3 | 6 | mutation-remove | 1 |  | fnv1a64-v1:15da6fb82d6f4c2e |  | no | no | 0 | recipe-invalid | no |
| 3 | 7 | mutation-add | 1 | fnv1a64-v1:50bb34a013118a78 | fnv1a64-v1:15da6fb82d6f4c2e |  | yes | yes | 1.3224676228243848 | none | yes |

## Winner

Best recipe: `fnv1a64-v1:50bb34a013118a78`

This is the **best verified candidate found within the recorded bounded search contract**; it is not a claim of global program optimality.

No accelerated representation participates in recipe acceptance, rejection, ranking, exact-tie handling, or winner selection.
