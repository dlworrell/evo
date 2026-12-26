# SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.20)
project(fpgatools_wire_lookup C)
set(CMAKE_C_STANDARD 17)
add_executable(wire_lookup wire_lookup.c wire_pins.c)
target_compile_definitions(wire_lookup PRIVATE _GNU_SOURCE)
target_compile_options(wire_lookup PRIVATE -O2 -w)
