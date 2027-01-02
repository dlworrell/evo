# REA local changes

EVO maintains the REA tree under `rea/` (ADR-0046 Amendment 1). This file lists
every change EVO makes to it, so the next upstream sync can re-apply or retire
each one. `tools/rea_recovery/rea_upstream.py check` fails when `rea/` differs
from `rea/UPSTREAM.json` and nothing is recorded here.

## Local fixes

Each fix is an EVO pull request that changes files under `rea/` and carries a
`REA-Local: <reason>` commit trailer.

| Commit                    | Paths                                                                                                                                | Reason                                                                                                         | Upstream status |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------- | --------------- |
| this change               | src/application/InstalledReaPackage.ts, src/application/ClientRegistrationIdentity.ts                                                | Bound package and launcher reads to one descriptor (CodeQL findings 339/340 on EVO #295)                       | Not offered yet |
| this change               | src/filesystem/readBoundedRegularFileSync.ts, src/filesystem/readBoundedRegularFileSync.test.ts                                      | Shared bounded sync reader and regression coverage for size, file type and errors                              | Not offered yet |
| 27f6294, 475b518          | src/application/desktop/DesktopBuildBundle.ts                                                                                        | Apt key read through one bounded descriptor (CodeQL js/file-system-race)                                       | Not offered yet |
| 27f6294, b6f0095, 475b518 | src/application/decompileDirectory/exportTree.ts                                                                                     | Resume journal opened first and checked on its descriptor (js/file-system-race)                                | Not offered yet |
| 27f6294, 475b518          | src/javascript/analysis/JavaScriptAnalysisWorker.ts                                                                                  | Static checkpoint size checks and read on one descriptor (js/file-system-race)                                 | Not offered yet |
| 27f6294                   | scripts/electron-active-hook-boundaries.cjs                                                                                          | dlopen digest through one bounded descriptor (js/file-system-race)                                             | Not offered yet |
| bc712dd                   | src/application/decompileDirectory/exportTreeJournal.test.ts                                                                         | Tests for the journal's open-first refusals (EVO #212)                                                         | Not offered yet |
| b989e54                   | bridge/hopper_bridge.py                                                                                                              | Docstring lists every global the bootstrap injects (EVO #204)                                                  | Not offered yet |
| de29ba2                   | bridge/ghidra/ReaGhidraApplySeeds.java                                                                                               | Unknown seed kinds refused as malformed (EVO #205)                                                             | Not offered yet |
| 03e6ee0                   | bridge/native/rea_lldb_tracer.py, bridge/native/test_rea_lldb_tracer.py                                                              | Identity-acknowledgement wait bounded at 30 s (EVO #208)                                                       | Not offered yet |
| cca59a5                   | bridge/nativeaot/NativeAotExtension.java                                                                                             | inspectImage() before analyze() is an IllegalStateException (EVO #209)                                         | Not offered yet |
| 3df3c31, 475b518          | bridge/mitmproxy/test_capture.py                                                                                                     | Tests for redaction, nesting and read limits, decode() and failure_reply (EVO #207)                            | Not offered yet |
| d39f746, 475b518          | src/application/desktop/DesktopBuildBundle.ts, src/application/desktop/DesktopBuildBundleAptKey.test.ts                              | readAptKey and MAX_KEY_BYTES exported for new tests (EVO #214)                                                 | Not offered yet |
| f882239                   | src/application/desktop/DesktopExportReaders.ts, src/application/desktop/DesktopExportScreenFile.test.ts                             | one descriptor for the screenshot's checks and read (CodeQL js/file-system-race; EVO #283)                     | Not offered yet |
| 9d6517c, 475b518          | src/javascript/analysis/JavaScriptAnalysisWorker.ts, src/javascript/analysis/JavaScriptStaticCheckpointFile.test.ts                  | Checkpoint read extracted as readStaticCheckpointFile, with tests (EVO #213)                                   | Not offered yet |
| 129afdd                   | src/electron/electronActiveHookDigest.test.ts                                                                                        | Tests for the hook digest limit and refusals (EVO #215)                                                        | Not offered yet |
| 9429d61                   | bridge/process/ProcessRunTokenReaderTests.swift                                                                                      | Swift tests for the procargs parser, observations and sysctl retry, run on macOS CI (EVO #210)                 | Not offered yet |
| this change               | .agents/skills/reverse-engineer-anything/references/native-and-artifacts.md                                                          | UniFFI guidance under its own heading (EVO #293)                                                               | Not offered yet |
| this change               | .cursor-plugin/skills/reverse-engineer-anything/references/native-and-artifacts.md                                                   | UniFFI guidance under its own heading (EVO #293)                                                               | Not offered yet |
| ad52bca                   | third_party/wakaru/crates/core/tests/bundles/metro-gen/package.json, package-lock.json                                               | browserslist 4.28.7, image-size 2.0.3, ws 7.5.14 by override (high; npm audit)                                 | Not offered yet |
| d984c6c                   | third_party/wakaru/crates/core/tests/bundles/rollup-gen/package.json, package-lock.json                                              | @rollup/plugin-terser 1.0.0 for serialize-javascript GHSA-5c6j-r48x-rmvq (high; npm audit)                     | Not offered yet |
| 4a777f3                   | third_party/wakaru/crates/core/tests/bundles/vite-gen/package.json, package-lock.json                                                | vite 6.4.6, postcss, nanoid, source-map-js by override (high; npm audit)                                       | Not offered yet |
| a4d8063                   | third_party/wakaru/docs-site/examples/shop-demo/package.json, package-lock.json                                                      | cross-spawn 7.1.2 by override for GHSA-ghv9-86vm-4v8m (critical; npm audit)                                    | Not offered yet |
| b0533a1                   | third_party/wakaru/docs-site/package.json, package-lock.json                                                                         | next 16.4.5 and patched transitives (critical; npm audit)                                                      | Not offered yet |
| 85293d2                   | third_party/wakaru/playground/package.json, package-lock.json                                                                        | vite 6.4.6, browserslist, postcss, nanoid, source-map-js by override (high; npm audit)                         | Not offered yet |
| 4a3e483                   | third_party/wakaru/testcases/browserify/package.json, pnpm-lock.yaml                                                                 | pnpm.overrides for pbkdf2, sha.js, elliptic, shell-quote and others (critical; pnpm audit)                     | Not offered yet |
| 21a6a53                   | third_party/wakaru/testcases/webpack5/package.json, pnpm-lock.yaml                                                                   | pnpm.overrides for cross-spawn, browserslist, terser-webpack-plugin (critical; pnpm audit)                     | Not offered yet |
| 72e8e11                   | third_party/wakaru/Cargo.lock                                                                                                        | url 2.5.9 for RUSTSEC-2026-0592 (cargo audit)                                                                  | Not offered yet |
| 23eaf30                   | third_party/unblob/Cargo.lock, third_party/unblob/rust/Cargo.toml                                                                    | pyo3 0.29.0 for GHSA-36hh-v3qg-5jq4 (high) and crossbeam-epoch 0.9.20 (cargo audit)                            | In upstream     |
| 6aaed5f                   | third_party/unblob/pyproject.toml, third_party/unblob/uv.lock                                                                        | cryptography 50.0.0, pillow 13.0.0, certifi and others (critical; OSV)                                         | Not offered yet |
| 2d7eb2a                   | bridge/ghidra/ReaGhidraBridge.java, tests/evaluation/ghidraRegexTimeLimit.test.ts                                                    | Regex search bounded at 10 s per value (ReDoS; CodeQL java/regex-injection)                                    | Not offered yet |
| 2d7eb2a, 475b518          | src/ghidra/GhidraSessionErrorProjection.ts, src/ghidra/GhidraProviderCapabilities.ts                                                 | regex_search_timed_out mapped to a cpu resource constraint; limitation text                                    | Not offered yet |
| 2d7eb2a                   | src/ghidra/GhidraProvider.behavior.test.ts                                                                                           | Test row for regex_search_timed_out                                                                            | Not offered yet |
| 8344af4                   | scripts/fixtures/page-cdp-proxy.mjs, scripts/fixtures/page-cdp-proxy.d.mts                                                           | Proxy forwards only to the verifier's loopback Chrome (js/request-forgery)                                     | Not offered yet |
| 8344af4                   | tests/evaluation/pageCdpProxy.test.ts                                                                                                | Tests for the proxy's loopback upstream and forwarded routes                                                   | Not offered yet |
| b17ee95, 475b518          | scripts/verify-apktool.mjs, scripts/verify-adb.mjs, scripts/verify/apple/macho-occurrences.mjs                                       | Size, digest and mode read once or through one descriptor (js/file-system-race)                                | Not offered yet |
| b17ee95                   | scripts/lib/verifier-file-snapshot-owner.mts                                                                                         | Snapshot file opened before any lstat (js/file-system-race)                                                    | Not offered yet |
| b17ee95, 475b518          | scripts/verify-windows-native.mjs, scripts/verify-qwen-client.mjs                                                                    | Mixed-separator helper; Evidence path passed as base64 (CodeQL sanitization rules)                             | Not offered yet |
| 9a54612                   | scripts/fixtures/page-cdp-proxy.mjs, tests/evaluation/pageCdpProxy.test.ts                                                           | Proxy upstream matched as exact http://127.0.0.1:<port> text (SecLists SL-1)                                   | Not offered yet |
| bd4b5c6                   | scripts/fixtures/page-cdp-proxy.mjs, tests/evaluation/pageCdpProxy.test.ts                                                           | Page ids without dots, so .. cannot reach /devtools/ upstream (SecLists SL-2)                                  | Not offered yet |
| 4e48c36, 475b518          | scripts/verify/clients/evidence-read-command.mjs, scripts/verify/clients/evidence-read-command.d.mts, scripts/verify-qwen-client.mjs | Qwen Evidence read command in its own module, testable with hostile names                                      | Not offered yet |
| 5f118f3                   | third_party/README.md                                                                                                                | pwndbg added to the engines EVO vendors (owner decision 2026-12-03)                                            | Not offered yet |
| 9662cf0                   | third_party/README.md                                                                                                                | pwntools added to the engines EVO vendors (owner decision 2026-12-03)                                          | Not offered yet |
| 14791d5                   | third_party/README.md                                                                                                                | WABT added to the engines EVO vendors (owner decision 2026-12-03)                                              | Not offered yet |
| f650314                   | third_party/README.md                                                                                                                | EVMole added to the engines EVO vendors (owner decision 2026-12-03)                                            | Not offered yet |
| 90abdc2                   | third_party/README.md                                                                                                                | mitmproxy added to the engines EVO vendors (owner decision 2026-12-03)                                         | Not offered yet |
| 59bebda, f6dfd23          | third_party/evmole/evmole/Cargo.toml, Cargo.lock                                                                                     | pyo3 0.29.3 for GHSA-36hh-v3qg-5jq4 (high) and serde_json 1.0.157 (OSV)                                        | Not offered yet |
| 40de8e9, f6dfd23          | third_party/evmole/evmole/agent/mcp/package.json, package-lock.json                                                                  | MCP SDK 1.32.0, zod 4.6.6 and patched transitives (critical; npm audit)                                        | Not offered yet |
| 2073263                   | third_party/evmole/evmole/javascript/examples/webpack/package.json, package-lock.json                                                | browserslist, cross-spawn, lodash, terser-webpack-plugin by override (critical; npm audit)                     | Not offered yet |
| f6610d0                   | third_party/evmole/evmole/javascript/examples/vite/package.json, package-lock.json                                                   | vite 6.4.6, nanoid, postcss, rollup, source-map-js by override (high; npm audit)                               | Not offered yet |
| ffbce55                   | third_party/evmole/evmole/javascript/examples/parcel/package.json, package-lock.json                                                 | base-x, browserslist, js-yaml, picomatch by override (high; npm audit)                                         | Not offered yet |
| ef77d5b                   | third_party/evmole/evmole/javascript/examples/parcel_packageExports/package.json, package-lock.json                                  | base-x, browserslist, js-yaml, picomatch by override (high; npm audit)                                         | Not offered yet |
| 21e816e, f6dfd23          | third_party/web-network-captures/mitmproxy/uv.lock                                                                                   | urllib3 2.8.1, pyasn1 0.6.5, uv 0.14.0, virtualenv 21.19.0, filelock 4.7.0 and others (critical; OSV)          | Not offered yet |
| 3e06a9a, f6dfd23          | third_party/web-network-captures/mitmproxy/web/package.json, package-lock.json                                                       | cross-spawn, vite 7.3.8, parse5 8.1.1, lodash 4.18.1 and others by override (critical; npm audit)              | Not offered yet |
| c0c223f                   | third_party/pwndbg/pwndbg/pyproject.toml, uv.lock                                                                                    | certifi, GitPython 3.2.1, cryptography 50.0.0, uv 0.13.4 and others (critical; OSV)                            | Not offered yet |
| e3b3e42, f6dfd23          | third_party/evmole/evmole/javascript/package.json, package-lock.json                                                                 | npm wasm-pack installer dropped: its tar 7.5.22 has high advisories, fixed only in tar 8                       | Not offered yet |
| 09dc7d1                   | third_party/evmole/evmole/javascript/examples/webpack/package.json, package-lock.json                                                | lodash 4.18.1 by override, replacing the withdrawn 4.18.0 (fitment #262)                                       | Not offered yet |
| 09dc7d1, f6dfd23          | third_party/web-network-captures/mitmproxy/web/package.json, package-lock.json                                                       | lodash 4.18.1 by override, replacing the withdrawn 4.18.0 (fitment #262)                                       | Not offered yet |
| 1d7178f                   | tests/evaluation/evidenceReadCommand.test.ts                                                                                         | Required test for the Evidence read command with hostile names (fitment #248)                                  | Not offered yet |
| 7d8256c, 710fa28          | third_party/pwntools/pwntools/pwnlib/tubes/ssh.py                                                                                    | Remote archives unpacked only inside the target folder (py/tarslip); upload archive created safely and removed | Not offered yet |
| 7d8256c                   | third_party/pwntools/pwntools/pwnlib/gdb.py                                                                                          | Debug programs no longer set to mode 0777 (py/overly-permissive-file)                                          | Not offered yet |
| 7d8256c, 759c214          | third_party/pwndbg/pwndbg/pwndbg/aglib/file.py                                                                                       | Remote file copy created with mkstemp and removed after any failure (py/insecure-temporary-file)               | Not offered yet |
| 7d8256c                   | third_party/evmole/evmole/javascript/src/evmole_cli.mjs, third_party/evmole/evmole/javascript/tests/cli.test.mjs                     | Size check and read on one file handle, with a test (js/file-system-race)                                      | Not offered yet |
| 7d8256c                   | third_party/jadx-headless-mcp/src/main/kotlin/com/atxx/jhmcp/JadxSession.kt                                                          | Two temporary folders created with unpredictable names                                                         | Not offered yet |
| 3b84de3                   | package-lock.json, licenses/npm-dependencies.txt                                                                                     | semver 5.7.3 in a development-only dependency (ReDoS advisory)                                                 | Not offered yet |
| 3b84de3, 0acfee4          | third_party/evmole/evmole/agent/mcp/package.json, package-lock.json, README.md                                                       | fast-uri, hono, @hono/node-server and ip-address by override; needs Node 22.12 (Dependabot)                    | Not offered yet |
| 3b84de3, b8085e8          | third_party/evmole/evmole/javascript/examples/{esbuild,parcel,parcel_packageExports,webpack}/package.json, package-lock.json         | Bundlers and their parsers updated (Dependabot)                                                                | Not offered yet |
| 3b84de3                   | third_party/wabt/wabt/docs/demo/third_party/package.json, package-lock.json                                                          | esbuild 0.28.1 (Dependabot)                                                                                    | Not offered yet |
| 3b84de3                   | third_party/wakaru/docs-site/package.json, package-lock.json                                                                         | vite 8.2.6, parse5, minimatch and vitest (Dependabot)                                                          | Not offered yet |
| 3b84de3                   | third_party/wakaru/docs-site/examples/shop-demo/package.json, package-lock.json                                                      | webpack 5.104.1 (Dependabot)                                                                                   | Not offered yet |
| 3b84de3                   | third_party/wakaru/playground/package.json, package-lock.json                                                                        | dompurify, @babel/core and vitest (Dependabot)                                                                 | Not offered yet |
| 3b84de3                   | third_party/wakaru/crates/core/tests/bundles/{metro-gen,rollup-gen}/package-lock.json                                                | terser (Dependabot)                                                                                            | Not offered yet |
| 3b84de3                   | third_party/wakaru/testcases/{browserify,webpack5}/package.json, pnpm-lock.yaml                                                      | qs 6.16.1 and webpack 5.104.1 (Dependabot)                                                                     | Not offered yet |
| 3b84de3                   | third_party/web-network-captures/mitmproxy/web/package.json, package-lock.json                                                       | brace-expansion, postcss, @babel/core, semver and others by override (Dependabot)                              | Not offered yet |

### Notes on local fixes

- **Retired at rea-agents-7.2.0 (EVO #277).** Upstream now has the same fix or a
  later version, so these rows were removed:
  - 27f6294, `scripts/build-windows-native.mjs`: upstream checks the SHA-256
    before it writes a download.
  - 2342e53, `bridge/agentenv/computer.py`: a wrong argument count gives one JSON
    error line and exit 2, and upstream tests it.
  - a2210ed, `bridge/mitmproxy/capture.py`: the request is read inside the block
    that always shuts mitmdump down.
  - b17ee95, `src/cli.ts`: upstream moved the Amp settings code and no longer
    checks for the file before it reads it.
  - a722ff6, 7caadfe and 229f5d9: upstream locks cross-spawn 8.0.0,
    isomorphic-git 1.45.3 and ws 8.23.2.
  - 046070c: upstream overrides tar to 8.0.2 for the Skills CLI itself.
  - 8373c3b: EVMole 0.10.1 locks no affected version of those packages.
- **docutils 0.19 in mitmproxy's `uv.lock` (high, GHSA-c3cf-rq9c-2hg9).** Only
  awscli needs it, for mitmproxy's own releases, and awscli allows nothing newer.
  EVO neither installs nor runs it.
- **Overrides across a major version (EVO #310, #312).** The open advisories have
  no fix in the older major version. Checked on 2026-12-31 with Node 22.24:
  - css-what 8.1.0 and domutils 4.1.0 in EVMole's JavaScript examples: css-what
    up to 8.0.0 and domutils up to 4.0.2 are affected. `npm run build` succeeds
    for the webpack, parcel, parcel_packageExports, esbuild and vite examples with
    the committed lock files and the published evmole 0.10.1 package.
  - minimatch 11.0.10 for `^9` in mitmproxy's `web`: 7.0.0 to 11.0.7 are affected.
    Only typescript-eslint uses it, so it is a development tool and not shipped.
    ESLint, `tsc`, all 382 Jest tests and `vite build` pass. It needs Node 20 or
    22 and later, which vite 7.3.8 already requires. Its licence is BlueOak-1.0.0
    instead of ISC. `licenses/npm-dependencies.txt` lists REA's own packages, so
    it does not cover this one.

## Vendored layout

EVO carries REA as plain files. Several upstream files describe a git checkout
of REA and do nothing inside EVO. They are kept byte-identical to upstream and
are listed here instead of being edited.

- **Submodules are vendored (EVO #199, #200, #201).** REA's five git submodules
  (`third_party/binwalk`, `ghidra-nativeaot`, `jadx-headless-mcp`, `unblob` and
  `wakaru`) are copied in as ordinary files, each with its licence files (owner
  decision, ADR-0046 Amendment 1). Their pinned commits and tree digests are in
  `UPSTREAM.json` under `vendored_submodules`. Where `THIRD_PARTY_NOTICES.md`
  says "pinned submodule" and "Git submodules pin inspection sources", read
  "vendored under `rea/third_party` at the commit in `UPSTREAM.json`". Inside
  EVO, `rea/.gitmodules` and the `git submodule update` steps in
  `CONTRIBUTING.md` (including the Windows Unblob workaround) do not apply.
  To refresh one, copy the submodule's tree at REA's new pin into
  `rea/third_party/<name>` and re-record with
  `rea_upstream.py record <rea-checkout> --vendored third_party/<name>=<checkout>`
  (see `tools/rea_recovery/README.md`). Recording fails unless the copy
  matches the checkout file for file.
- **External engines are vendored (owner decision 2026-12-03).** pwndbg,
  pwntools, WABT (with its seven submodules), EVMole and mitmproxy (for
  `web-network-captures`) are referenced by REA only through README files,
  workflows and version constants, not as submodules. EVO copies each
  engine's source at the commit REA's pin names into
  `third_party/<engine>/<project>`, with its licence files, and records it in
  `UPSTREAM.json` under `vendored_engines` (`rea_upstream.py engine`; see
  `tools/rea_recovery/README.md`). Large binary assets (pwndbg's videos,
  screenshots and glibc test builds, pwntools' prebuilt format-string
  binaries, WABT's demo bundles, SIMDe's tests, EVMole's benchmark and
  mitmproxy's raw docs and WireGuard test clients) and symbolic links are
  left out and listed there with how to get them. REA's `.gitmodules`,
  package `files` lists and adapters do not use these copies. EVMole's
  JavaScript package no longer installs wasm-pack from npm (its installer
  needs tar 7, which has high advisories); install wasm-pack 0.15 before
  `npm run build` there.
- **Git LFS objects are excluded (EVO #202).** Unblob's 2,648 LFS test files
  are not in EVO. `UPSTREAM.json` lists them by `top_paths` and says how to get
  them.
- **`.github/CODEOWNERS` is inert (EVO #197).** GitHub reads CODEOWNERS only at
  the repository root, `.github/` or `docs/`, so `rea/.github/CODEOWNERS`
  gates nothing. Its root-anchored paths would also match EVO's root, not
  `rea/`. Changes under `rea/` are review-gated by EVO's branch rules and by
  this file's REA-Local trailer, not by REA's owners.
- **`.github/dependabot.yml` is inert (EVO #198).** Dependabot reads only the
  repository-root file, and EVO has none. Dependency updates for `rea/`
  (`package-lock.json`, `scripts/verify-tools/skills`, `website/requirements.txt`
  and `.github/actions`) arrive through an upstream re-ingest. A security fix
  that cannot wait for one is an REA-Local change in the table above. Dependency
  review still checks every pull request that changes them.
- **wakaru's webpack 4 testcase has no manifest (b77906e).**
  `third_party/wakaru/testcases/webpack4/package.json` and `pnpm-lock.yaml`
  are removed; `src/` and the checked-in `dist/` bundle wakaru's Rust tests
  read are kept. The lockfile resolved 10 critical and 46 high advisories,
  nothing installs it (EVO runs none of wakaru's workflows, and wakaru's own
  CI does not install `testcases/`), and at its pinned versions `pnpm run
  build` fails (Babel 6 cannot parse the TypeScript in `src/`), so it could
  not regenerate the fixture. babel-traverse 6.26.0 (GHSA-67hx-6x53-jw92,
  critical) has no patched 6.x release. Recorded under Divergences.
- **Workflows under `rea/.github/workflows` do not run.** EVO runs the `rea/`
  scope's own checks (ADR-0046 Amendment 1, ADR-0049).

## Divergences

Paths where EVO has stopped taking upstream changes (owner decision).

| Path                                                                                                     | Date       | Reason                                                                                                                           | Last upstream commit taken        |
| -------------------------------------------------------------------------------------------------------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------- | --------------------------------- |
| third_party/wakaru/testcases/webpack4/package.json, third_party/wakaru/testcases/webpack4/pnpm-lock.yaml | 2026-12-03 | Removed (b77906e): unbuildable webpack 4 / Babel 6 fixture toolchain with unfixable critical advisories; `src/` and `dist/` kept | wakaru at the `UPSTREAM.json` pin |
