# EVO Project Analysis

Baseline: `fnv1a64-v1:99d96a08ea6e4c41`

Analysis: `fnv1a64-v1:84504fcee1f6774e`

Provider: `catalyst.evo.provider.clang-analysis.v1`

Clang / LLVM: `Ubuntu clang version 18.1.3 (1ubuntu1)` / `Ubuntu clang version 18.1.3 (1ubuntu1)`

Target / flags: `host-c17` / `fnv1a64-v1:cc336339f8ae9fce`

Runtime profile: **not-configured** (`none`)

## Translation Units

| Stable unit identity |
|---|
| wire_lookup.c |
| wire_pins.c |

## Source Locations

| Identity | File | Range | Kind | Spelling |
|---|---|---|---|---|
| clang-location-v1:wire_lookup.c:13:12:check_range | wire_lookup.c | 13:12-13:12 | spelling | none |
| clang-location-v1:wire_lookup.c:32:12:check_place | wire_lookup.c | 32:12-32:12 | spelling | none |
| clang-location-v1:wire_lookup.c:41:5:main | wire_lookup.c | 41:5-41:5 | spelling | none |
| clang-location-v1:wire_pins.c:11:5:fdev_logic_inbit | wire_pins.c | 11:5-11:5 | spelling | none |
| clang-location-v1:wire_pins.c:257:6:fdev_bram_outbit | wire_pins.c | 257:6-257:6 | spelling | none |
| clang-location-v1:wire_pins.c:347:5:fdev_is_bram8_inwire | wire_pins.c | 347:5-347:5 | spelling | none |
| clang-location-v1:wire_pins.c:363:5:fdev_is_bram8_outwire | wire_pins.c | 363:5-363:5 | spelling | none |
| clang-location-v1:wire_pins.c:374:6:fdev_macc_inbit | wire_pins.c | 374:6-374:6 | spelling | none |
| clang-location-v1:wire_pins.c:467:6:fdev_macc_outbit | wire_pins.c | 467:6-467:6 | spelling | none |
| clang-location-v1:wire_pins.c:49:5:fdev_logic_outbit | wire_pins.c | 49:5-49:5 | spelling | none |
| clang-location-v1:wire_pins.c:88:6:fdev_bram_inbit | wire_pins.c | 88:6-88:6 | spelling | none |
| clang-node-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static | wire_pins.c | 376:2-376:15 | spelling | none |
| clang-node-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static | wire_pins.c | 469:2-469:15 | spelling | none |

## Declarations

| Identity | Name | Unit | Location | Kind | Linkage | Definition |
|---|---|---|---|---|---|---|
| clang-function-v1:wire_lookup.c:13:12:check_range | check_range | wire_lookup.c | clang-location-v1:wire_lookup.c:13:12:check_range | function | internal | yes |
| clang-function-v1:wire_lookup.c:32:12:check_place | check_place | wire_lookup.c | clang-location-v1:wire_lookup.c:32:12:check_place | function | internal | yes |
| clang-function-v1:wire_lookup.c:41:5:main | main | wire_lookup.c | clang-location-v1:wire_lookup.c:41:5:main | function | external | yes |
| clang-function-v1:wire_pins.c:11:5:fdev_logic_inbit | fdev_logic_inbit | wire_pins.c | clang-location-v1:wire_pins.c:11:5:fdev_logic_inbit | function | external | yes |
| clang-function-v1:wire_pins.c:257:6:fdev_bram_outbit | fdev_bram_outbit | wire_pins.c | clang-location-v1:wire_pins.c:257:6:fdev_bram_outbit | function | external | yes |
| clang-function-v1:wire_pins.c:347:5:fdev_is_bram8_inwire | fdev_is_bram8_inwire | wire_pins.c | clang-location-v1:wire_pins.c:347:5:fdev_is_bram8_inwire | function | external | yes |
| clang-function-v1:wire_pins.c:363:5:fdev_is_bram8_outwire | fdev_is_bram8_outwire | wire_pins.c | clang-location-v1:wire_pins.c:363:5:fdev_is_bram8_outwire | function | external | yes |
| clang-function-v1:wire_pins.c:374:6:fdev_macc_inbit | fdev_macc_inbit | wire_pins.c | clang-location-v1:wire_pins.c:374:6:fdev_macc_inbit | function | external | yes |
| clang-function-v1:wire_pins.c:467:6:fdev_macc_outbit | fdev_macc_outbit | wire_pins.c | clang-location-v1:wire_pins.c:467:6:fdev_macc_outbit | function | external | yes |
| clang-function-v1:wire_pins.c:49:5:fdev_logic_outbit | fdev_logic_outbit | wire_pins.c | clang-location-v1:wire_pins.c:49:5:fdev_logic_outbit | function | external | yes |
| clang-function-v1:wire_pins.c:88:6:fdev_bram_inbit | fdev_bram_inbit | wire_pins.c | clang-location-v1:wire_pins.c:88:6:fdev_bram_inbit | function | external | yes |

## Calls

| Identity | Caller | Callee | Location | Kind |
|---|---|---|---|---|

## Control Flow

| Identity | Function | From | To | Location | Kind |
|---|---|---|---|---|---|

## Data Flow

| Identity | Function | Declaration | Location | Kind |
|---|---|---|---|---|

## Compiler Optimization Records

| Identity | Pass | Function | Location | Disposition | Message |
|---|---|---|---|---|---|
| evo-eligibility-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static | catalyst.evo.transformation-eligibility.v1 | clang-function-v1:wire_pins.c:374:6:fdev_macc_inbit | clang-node-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static | missed | catalyst.evo.c.constant-table-to-static@1 |
| evo-eligibility-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static | catalyst.evo.transformation-eligibility.v1 | clang-function-v1:wire_pins.c:467:6:fdev_macc_outbit | clang-node-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static | missed | catalyst.evo.c.constant-table-to-static@1 |

## Runtime Hotspots

Static and dynamic records are separate. An absent or unavailable profile is not zero runtime cost.

| Identity | Workload | Function | Location | Metric | Value |
|---|---|---|---|---|---:|

## Ranked Opportunities

Ranking is exact: runtime evidence sorts before absent runtime evidence, then descending sample count, descending missed-record count, and stable source-location identity.

| Rank | Kind | Location | Missed records | Runtime samples |
|---:|---|---|---:|---:|
| 1 | compiler-missed | clang-node-v1:wire_pins.c:376:2:catalyst.evo.c.constant-table-to-static | 1 | unavailable |
| 2 | compiler-missed | clang-node-v1:wire_pins.c:469:2:catalyst.evo.c.constant-table-to-static | 1 | unavailable |

## Human-Readable Abstraction

The complete ordered records above and their direct deterministic scans are the exact reference form. No compressed, cached, indexed, probabilistic, or otherwise accelerated structure is present. This projection is complete, derives from the same retained owner as `analysis.json`, performs no source write, and invokes no evolutionary operator. FNV labels are replay diagnostics only and are not authority.
