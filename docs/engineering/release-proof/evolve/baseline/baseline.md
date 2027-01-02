# EVO Project Baseline

- State: **eligible**
- Manifest: `fpgatools-wire-lookup-v1`
- Declared source: `fpgatools-201212-wire-lookup`
- Compilation database: `compile_commands.json`
- Frontend: `cmake`
- Benchmark required: yes
- Language: `c17`
- Generated-source policy: `reject`
- Generated sources: none
- Execution provider: `catalyst.evo.provider.linux-bwrap.v1`
- Manifest fingerprint: `fnv1a64-v1:4fb76c12f5b595f2`
- Baseline fingerprint: `fnv1a64-v1:99d96a08ea6e4c41`
- Normalized build fingerprint: `fnv1a64-v1:cc336339f8ae9fce`

The FNV-1a labels are deterministic diagnostics, not authentication or sole identity authority. The read-only snapshot bytes and the complete ordered registry below are canonical.

## File Registry

| Relative path | Bytes | Source mode | Diagnostic fingerprint |
|---|---:|---:|---|
| `CMakeLists.txt` | 365 | `0644` | `fnv1a64-v1:72e20f7802f8b94d` |
| `UNLICENSE` | 1211 | `0644` | `fnv1a64-v1:159eefceb4e6bcf4` |
| `compile_commands.json` | 233 | `0644` | `fnv1a64-v1:0b9077838b971acf` |
| `helper.h` | 6164 | `0644` | `fnv1a64-v1:9e52c9bc5cc489bb` |
| `model.h` | 35823 | `0644` | `fnv1a64-v1:d0758d5230fa5b56` |
| `parts.h` | 14735 | `0644` | `fnv1a64-v1:c154e4d8d7e311db` |
| `wire_lookup.c` | 2086 | `0644` | `fnv1a64-v1:0ac9fb4b99fd879a` |
| `wire_pins.c` | 17859 | `0644` | `fnv1a64-v1:9d6b27a42b9d40e5` |

## Normalized Compilation Units

The ordered registry below is the complete normalized projection of the retained compilation database. `arguments` preserves an explicit argv vector; `command` preserves an opaque shell command without interpreting it.

| Source file | Directory | Output | Form | Invocation |
|---|---|---|---|---|
| `wire_lookup.c` | `.` | — | arguments | `cc` `-std=gnu17` `-D_GNU_SOURCE` `-O2` `-c` `wire_lookup.c` |
| `wire_pins.c` | `.` | — | arguments | `cc` `-std=gnu17` `-D_GNU_SOURCE` `-O2` `-c` `wire_pins.c` |

## Baseline Gate Trace

| Stage | Invocation | Disposition | Exit | Output bytes | Diagnostic fingerprint |
|---|---|---|---:|---:|---|
| `configure` | `cmake` `-S` `.` `-B` `build` | passed | 0 | 470 | `fnv1a64-v1:2380b8d1c58192fd` |
| `compile` | `cmake` `--build` `build` `--parallel` `1` | passed | 0 | 206 | `fnv1a64-v1:9b0034078711d4bd` |
| `correctness` | `build/wire_lookup` | passed | 0 | 0 | `fnv1a64-v1:6819b37c4552a845` |
| `benchmark` | `build/wire_lookup` `40000` | passed | 0 | 0 | `fnv1a64-v1:6819b37c4552a845` |

## Manifest Policy

### Permitted Roots

- `CMakeLists.txt`
- `UNLICENSE`
- `compile_commands.json`
- `helper.h`
- `model.h`
- `parts.h`
- `wire_lookup.c`
- `wire_pins.c`

### Generated Sources

- None. Manifest policy `reject` permits no generated source in the immutable baseline.

### Targets

- `host-c17`

### Workloads

- `macc-output-lookups`

### Constraints

- `immutable-input`
- `no-network`

### Dependencies

| Name | Identity |
|---|---|
| `c-runtime` | `iso-c17` |

### Toolchains

| Name | Identity |
|---|---|
| `c-compiler` | `host-gcc` |

### Environment

| Name | Value |
|---|---|
| `LANG` | `C` |
| `LC_ALL` | `C` |

### Search

| Field | Value |
|---|---:|
| `seed` | 17 |
| `population` | 8 |
| `generations` | 3 |
| `workers` | 1 |

### Resource Budgets

| Budget | Value |
|---|---:|
| `max_files` | 32 |
| `max_file_bytes` | 262144 |
| `max_total_bytes` | 1048576 |
| `max_path_bytes` | 512 |
| `max_compilation_database_bytes` | 65536 |
| `max_command_output_bytes` | 67108864 |
| `max_evidence_bytes` | 4194304 |
| `command_timeout_ms` | 30000 |
| `max_memory_bytes` | 2147483648 |
| `max_processes` | 32 |
| `max_storage_bytes` | 33554432 |
| `network_access` | false |

### Artifact Policy

- Retention: `baseline-only`
- Cleanup: `remove-derived-workspace`

## Human-Readable Abstraction

No compressed, cached, indexed, probabilistic, or otherwise accelerated structure is introduced. The snapshot, ordered file and compilation-unit registries, ordered policy registries, and gate trace are the exact reference form. This projection is complete and generated from the same retained owner immediately before commit.
