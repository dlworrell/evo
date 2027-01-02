# EVO candidate assurance

- Candidate: `fnv1a64-v1:134eb77723cb3584`
- Policy: `catalyst.evo.product-assurance-policy.v1` (`fnv1a64-v1:0012d3996ed441a3`)
- Execution provider: `catalyst.evo.provider.linux-bwrap.v1`
- Stage: `finalist`
- Assurance: `fnv1a64-v1:4932824e6b913e94`
- Performance eligible: `true`
- Champion eligible: `true`
- Projection complete: `true`
- Probabilistic authority: `false`

## Ordered gate trace

| # | gate | profile | stage | required | result | exit | signal | filesystem | network | cleanup |
|---:|---|---|---|---|---|---:|---:|---|---|---|
| 1 | configure | declared-build | fast | yes | passed | 0 | 0 | yes | yes | yes |
| 2 | compile | declared-build | fast | yes | passed | 0 | 0 | yes | yes | yes |
| 3 | correctness | declared-build | fast | yes | passed | 0 | 0 | yes | yes | yes |
| 4 | clang-frontend-1 | clang-frontend | finalist | yes | passed | 0 | 0 | yes | yes | yes |

The command contract is argv-only (`shell_interpretation:false`). Environment evidence exposes keys only; configured values remain policy inputs. Required gate rejection carries no performance/champion authority.
