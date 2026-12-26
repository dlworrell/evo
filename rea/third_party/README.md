# Upstream analysis engines

REA integrates existing tools through provider adapters. Upstream source remains
unmodified and retains its own license; it is not copied into REA's domain or
application code.

## jadx-headless-mcp

- Source: <https://github.com/1013503897/jadx-headless-mcp>
- Submodule: `third_party/jadx-headless-mcp`
- Release: `v0.8.0`
- Commit: `2b2a560e8035169f75e3c4f1695e773f9c0eebd0`
- License: Apache-2.0; see the submodule's `LICENSE`.
- Release identity: `src/android/JadxRelease.ts`.
- REA integration: `src/android/`; no upstream patches in this version.

Fetch source for inspection with:

```sh
git submodule update --init third_party/jadx-headless-mcp
```

Normal REA builds and installed npm packages do not require this submodule or a
Gradle build. Supply a separately obtained JAR with `REA_JADX_MCP_JAR`; REA never
downloads engines during an analysis operation. Only a JAR from the pinned
source above — `github.com/1013503897/jadx-headless-mcp`, release `v0.7.1`,
SHA-256 `6e5eacf500b64292bfb73c49797c1958f6ee44646e43e868039ae7feb573ff75`,
as recorded in `src/android/JadxRelease.ts` — matches what REA documents;
do not search npm for a package named `jadx-headless-mcp`: an unrelated,
independently maintained project shares the name (and obtains an unverified
platform binary at runtime), so an identically named install is not this JAR.
The audited release JAR is identified by SHA-256. A caller-supplied build reporting the supported protocol
version retains its actual digest and an unknown source revision unless its
bytes match the audited release.

When updating: review upstream protocol and license changes, update the gitlink
and release identity together, exercise the adapter's producer regressions, and
run the real APK CLI/MCP lane. Never attribute modified engine bytes to the
audited source revision.

## Public APK fixture

`npm run fixtures:android` (`scripts/fixtures/android/fetch.mjs`) downloads the audited engine and
Appium ApiDemos v6.0.18 into ignored `_reference/apk-integration/`. Both downloads
are checked against fixed SHA-256 values. Fixture provenance is recorded in
`scripts/fixtures/android/apidemos.json`; the source uses Apache-2.0. This is a
static analysis fixture: no emulator, device, SDK installation or app execution
is needed. APKs and JARs are neither tracked nor included in npm packages.

## Firmware engines

| Engine | Source | Release | Pinned commit | License |
| --- | --- | --- | --- | --- |
| Binwalk | <https://github.com/ReFirmLabs/binwalk> | v3.1.0 | `4fdab3d464d97b68e0af9088df3f9e2e1545b21c` | MIT, upstream `LICENSE` |
| Unblob | <https://github.com/onekey-sec/unblob> | 26.6.4 | `1fcc7a0a584a70a96c31f5a276c20944d199a089` | MIT, upstream `LICENSE` |

Source remains unmodified in `third_party/binwalk` and `third_party/unblob`.
Release records live in `src/firmware/FirmwareRelease.ts`; REA adapters own the
CLI/report interpretation and lifecycle in `src/firmware/`. Caller-supplied
executables retain their actual launcher digest and unknown source revision;
version output alone does not establish source identity. REA does not bundle
extractors or download/install firmware engines during analysis.

On updates: inspect actual pinned CLI and report producers, preserve licenses,
update gitlinks/release records, run report regressions and the real firmware
lane. See [firmware setup and coverage](../docs/guides/firmware/firmware-analysis.md).

## Engines EVO vendors

EVO only (owner decision 2026-12-03, recorded in `../LOCAL-CHANGES.md`).
REA integrates these engines without a git submodule: each is a caller-supplied
tool or a package whose release REA pins in its own source. EVO vendors each
engine's upstream source, at the commit that pin names, under
`third_party/<engine>/<project>`, so it can be built, tested and scanned like
the submodules above. REA's adapters, packages and verification lanes do not
use these copies. Each has its own entry under `vendored_engines` in
`../UPSTREAM.json`, with its tree digest, the files left out (large binary
assets, and symbolic links with their targets) and how to get them.

| Engine | Source | Release | Pinned commit | License | Vendored at | Pin named in |
| --- | --- | --- | --- | --- | --- | --- |
| pwndbg | <https://github.com/pwndbg/pwndbg> | 2026.09.15 | `55596aa676a2756efb8d67034f31675170eabe48` | MIT, upstream `LICENSE.md` | `pwndbg/pwndbg` | `pwndbg/README.md`, `.github/workflows/real-recorded-crash.yml` |
| pwntools | <https://github.com/Gallopsled/pwntools> | 4.15.0 | `3ad86ec5adab1abf9781ca7552a6f5d7cff7a33c` | MIT, with GPL and BSD-2-Clause parts under `pwnlib/constants` and `pwnlib/data`; upstream `LICENSE-pwntools.txt` and the `LICENSE.txt` files there | `pwntools/pwntools` | `pwntools/README.md`, `.github/workflows/real-binary-layout.yml` |
| WABT | <https://github.com/WebAssembly/wabt> | 1.0.42 | `ff0ef7e0009402740c805a9744c09b05be063e48` | Apache-2.0, upstream `LICENSE` | `wabt/wabt` | `wabt/README.md`, `../src/wasm/WabtRelease.ts` |
| EVMole | <https://github.com/cdump/evmole> | 0.10.1 | `763f2984f6be5ea33636336e804022c75318a260` | MIT, upstream `LICENSE` | `evmole/evmole` | `evmole/README.md`, `../package.json` (`evmole` 0.10.1) |
| web-network-captures: mitmproxy | <https://github.com/mitmproxy/mitmproxy> | v12.3.1 | `51c1d6b2d8d3367a773411eb7a3eeccec82b3ea7` | MIT, upstream `LICENSE` (`mitmproxy/contrib`: click BSD-3-Clause, imghdr PSF-2.0, Kaitai Struct formats MIT or CC0, wbxml MIT) | `web-network-captures/mitmproxy` | `web-network-captures/README.md`, `.github/workflows/real-web-network-captures.yml` |

WABT's own git submodules are vendored inside it at WABT's gitlinks, each
recorded on its own (`--pin-source gitlink:third_party/wabt/wabt`):
`third_party/gtest` (BSD-3-Clause), `picosha2` (MIT), `ply` (BSD-3-Clause, in
its `README.md`), `simde` (MIT, `COPYING`; the `simde/` headers only, without
its test suite and Docker files), `testsuite` (Apache-2.0), `uvwasi` (MIT) and
`wasm-c-api` (Apache-2.0).

`web-network-captures` has a single native engine, mitmproxy, which is
vendored. Its npm upstreams (har-schema, jsonc-parser, lossless-json, AJV,
ajv-formats) are exact packages in REA's own `package-lock.json` and are
audited there, so they are not vendored again.

The lockfiles in these copies are audited like the submodules'. Where one
resolved packages with high or critical advisories, EVO upgraded them to the
smallest patched releases; each change is a row in `../LOCAL-CHANGES.md`.
