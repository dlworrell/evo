<!--
SPDX-FileCopyrightText: 2026 Donovan Worrell and Just a Geek LLC
SPDX-License-Identifier: Apache-2.0
Catalyst-File-ID: urn:uuid:4b3363f4-ec81-4c21-97b7-2f108959bff7
-->

# EVO Version Surfaces

EVO has two semantic versions, because it installs two things: the `evo` command and the reusable `catalyst_evo` C17 core. [EVO-005](../specs/EVO-005-compatibility-contract.md) states what each version promises and which version step a change needs.

## Product version

The product version is the `project(... VERSION ...)` value in CMake and the `AC_INIT` package version in Autotools. `evo --version` prints it. It covers the commands, exit statuses, providers and JSON formats of the installed `evo`. It is 0.43.0.

It says nothing about the C core. A new `evo` version does not, by itself, advance the core API.

Build frontends expose this value internally as `EVO_PRODUCT_VERSION`.

## Installed reusable-core version

The installed `catalyst_evo` library version is authoritative in the public header:

- `EVO_VERSION_MAJOR`
- `EVO_VERSION_MINOR`
- `EVO_VERSION_PATCH`

Those macros identify core version `0.37.0`.

Both build frontends derive `EVO_CORE_VERSION` from those public macros. The generated `catalyst-evo.pc` file publishes `EVO_CORE_VERSION`, so `pkg-config --modversion catalyst-evo` must report the same semantic version as a consumer compiled against `<catalyst/evo/evo.h>`.

A product-version increment must therefore leave installed pkg-config metadata unchanged unless the reusable core version macros are also intentionally advanced under the core compatibility contract.

## Compatibility rule

For an installed `catalyst_evo` package, these values must agree exactly:

1. `pkg-config --modversion catalyst-evo`;
2. the version compiled from `EVO_VERSION_MAJOR`, `EVO_VERSION_MINOR`, and `EVO_VERSION_PATCH` in the staged public header; and
3. the version metadata emitted by both CMake and Autotools installs.

No public symbol or ABI change is implied by separating these version surfaces.

## Enforcement

`scripts/stability_baseline.py check` compares both products with [`stability-baseline.json`](stability-baseline.json), and `compare` requires a large enough version step. The Standalone CLI workflow runs both.

`scripts/verify-installed-core-version.sh` is the staged-install assertion. It deliberately resolves only pkg-config metadata beneath the supplied installation prefix, compiles and links a small external consumer against the staged static package, executes that consumer to read the public header macros, and fails if the two versions differ.

`.github/workflows/version-parity.yml` runs this assertion independently for CMake and GNU Autotools staged installs. This makes future product/core version drift a CI failure rather than a downstream ambiguity.

The broader AES-BLD-001 parity workflow remains authoritative for full compiler/toolchain, install-manifest, symbol, package-metadata, and downstream-consumer parity.
