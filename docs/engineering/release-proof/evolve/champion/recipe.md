# EVO Transformation Recipe

- Schema: `catalyst.evo-project-recipe.v1`
- Baseline: `fnv1a64-v1:99d96a08ea6e4c41`
- Analysis: `fnv1a64-v1:84504fcee1f6774e`
- Catalogue: `catalyst.evo.c.ast-transformations` version 2
- Recipe fingerprint: `fnv1a64-v1:50bb34a013118a78`
- Record count: 2
- Authority: canonical JSON record array and direct scans
- Projection: complete
- Probabilistic authority: false
- Raw source bytes: false

## Record 1: `record-000001`

- Baseline: `fnv1a64-v1:99d96a08ea6e4c41`
- Analysis: `fnv1a64-v1:84504fcee1f6774e`
- Catalogue: `catalyst.evo.c.ast-transformations` version 2
- Transformation: `catalyst.evo.c.constant-table-to-static` version 1
- Target: `clang-node-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static` at `wire_pins.c:469:2-469:15` (spelling, spelling `none`)
- Opportunity rank: 2

### Parameters

None.

- Preconditions: `ast-provider-v1`, `automatic-const-integer-table`, `integer-constant-initializer`, `spelling-location-only`, `table-address-does-not-escape`, `target-free-of-comments`
- Dependencies: none
- Declared conflicts: none
- Compiler evidence: `evo-eligibility-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static`
- Runtime evidence: none

## Record 2: `record-000002`

- Baseline: `fnv1a64-v1:99d96a08ea6e4c41`
- Analysis: `fnv1a64-v1:84504fcee1f6774e`
- Catalogue: `catalyst.evo.c.ast-transformations` version 2
- Transformation: `catalyst.evo.c.constant-table-to-static` version 1
- Target: `clang-node-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static` at `wire_pins.c:376:2-376:15` (spelling, spelling `none`)
- Opportunity rank: 1

### Parameters

None.

- Preconditions: `ast-provider-v1`, `automatic-const-integer-table`, `integer-constant-initializer`, `spelling-location-only`, `table-address-does-not-escape`, `target-free-of-comments`
- Dependencies: none
- Declared conflicts: none
- Compiler evidence: `evo-eligibility-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static`
- Runtime evidence: none

