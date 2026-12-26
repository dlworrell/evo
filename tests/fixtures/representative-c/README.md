<!-- SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Representative C project

This project runs EVO on real code that was not written for EVO. It is the wire
tables of fpgatools, a public-domain toolkit for Xilinx Spartan-6 FPGAs.
`tests/test_standalone_evolution.py` uses it with
`tests/fixtures/representative-c.manifest.json`.

## What comes from fpgatools

The code is from the 2012-12 release, which carries the Unlicense (see
`UNLICENSE`). It comes from `fpgatools_0.0+201212.orig.tar.gz` in the Ubuntu
archive, SHA-256
`ae85565323b610c3f34e8b57272ea252da6c858571af35a7c7b6729c0e313b05`.

| File | SHA-256 |
|---|---|
| `UNLICENSE` | `7e12e5df4bae12cb21581ba157ced20e1986a0508dd10d0e8a4ab9a4cf94e85c` |
| `helper.h` | `ce6f63bf7ffe84c05ee747bbdbd0f0526934d704f2a0bd80ecc3a072cfa349f3` |
| `model.h` | `1bd516b9e88cbb1a89c9ecf8343ac6b4e06e59d66d939687afa2c5e0d2cb3ad1` |
| `parts.h` | `8a13ebcecc1a04490e137ff3b34f83074897b2378cc32caddc86e1bacc30e9a2` |
| `wire_pins.c` | `8d720aed47f9e7d5bd5ec97d5f8d6ece4cd7d3eebde5af1841a0e1add2a20ae6` |

All but `wire_pins.c` are byte-for-byte copies. `wire_pins.c` is lines 1 to 9 and
1967 to 2471 of `libs/model_helper.c` (SHA-256
`b4dadba6df69ba035c4ba002256f78dd7dd81753d406359356a1b4996aa82588`), unchanged and
joined by one blank line. Those lines hold the pin tables of the logic, block RAM
and multiplier tiles. The rest of that file formats wire names with unbounded
string functions, which this repository does not accept, and no lookup needs it.

Do not edit or reformat these files. The test checks their digests.

## What was added

`wire_lookup.c`, `CMakeLists.txt` and `compile_commands.json` are EVO's own, under
Apache-2.0. Without arguments `wire_lookup` checks that every multiplier wire has a
place of its own and compares sample entries with values read from the tables by
hand. With a count it repeats the lookups, which is the benchmark.

`fdev_macc_outbit` builds a constant table on the stack on every call. EVO is
expected to find that and to make the table static.
