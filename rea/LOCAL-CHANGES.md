# REA local changes

EVO maintains the REA tree under `rea/` (ADR-0046 Amendment 1). This file lists
every change EVO makes to it, so the next upstream sync can re-apply or retire
each one. `tools/rea_recovery/rea_upstream.py check` fails when `rea/` differs
from `rea/UPSTREAM.json` and nothing is recorded here.

## Local fixes

Each fix is an EVO pull request that changes files under `rea/` and carries a
`REA-Local: <reason>` commit trailer.

| Commit           | Paths                                                                                                               | Reason                                                                                         | Upstream status |
| ---------------- | ------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | --------------- |
| 27f6294          | src/application/desktop/DesktopBuildBundle.ts                                                                       | Apt key read through one bounded descriptor (CodeQL js/file-system-race)                       | Not offered yet |
| 27f6294, b6f0095 | src/application/decompileDirectory/exportTree.ts                                                                    | Resume journal opened first and checked on its descriptor (js/file-system-race)                | Not offered yet |
| 27f6294          | src/javascript/analysis/JavaScriptAnalysisWorker.ts                                                                 | Static checkpoint size checks and read on one descriptor (js/file-system-race)                 | Not offered yet |
| 27f6294          | scripts/electron-active-hook-boundaries.cjs                                                                         | dlopen digest through one bounded descriptor (js/file-system-race)                             | Not offered yet |
| 27f6294          | scripts/build-windows-native.mjs                                                                                    | Downloads verified before they are written (js/http-to-file-access)                            | Not offered yet |
| bc712dd          | src/application/decompileDirectory/exportTreeJournal.test.ts                                                        | Tests for the journal's open-first refusals (EVO #212)                                         | Not offered yet |
| b989e54          | bridge/hopper_bridge.py                                                                                             | Docstring lists every global the bootstrap injects (EVO #204)                                  | Not offered yet |
| 2342e53          | bridge/agentenv/computer.py, bridge/agentenv/test_computer.py                                                       | Usage error keeps the JSON-line protocol and exits 2 (EVO #203)                                | Not offered yet |
| de29ba2          | bridge/ghidra/ReaGhidraApplySeeds.java                                                                              | Unknown seed kinds refused as malformed (EVO #205)                                             | Not offered yet |
| a2210ed          | bridge/mitmproxy/capture.py, bridge/mitmproxy/test_capture.py                                                       | mitmdump shut down on an unreadable request (EVO #206)                                         | Not offered yet |
| 03e6ee0          | bridge/native/rea_lldb_tracer.py, bridge/native/test_rea_lldb_tracer.py                                             | Identity-acknowledgement wait bounded at 30 s (EVO #208)                                       | Not offered yet |
| cca59a5          | bridge/nativeaot/NativeAotExtension.java                                                                            | inspectImage() before analyze() is an IllegalStateException (EVO #209)                         | Not offered yet |
| 3df3c31          | bridge/mitmproxy/test_capture.py                                                                                    | Tests for redaction, nesting and read limits, decode() and failure_reply (EVO #207)            | Not offered yet |
| d39f746          | src/application/desktop/DesktopBuildBundle.ts, src/application/desktop/DesktopBuildBundle.test.ts                   | readAptKey and MAX_KEY_BYTES exported for new tests (EVO #214)                                 | Not offered yet |
| 9d6517c          | src/javascript/analysis/JavaScriptAnalysisWorker.ts, src/javascript/analysis/JavaScriptStaticCheckpointFile.test.ts | Checkpoint read extracted as readStaticCheckpointFile, with tests (EVO #213)                   | Not offered yet |
| 129afdd          | src/electron/electronActiveHookDigest.test.ts                                                                       | Tests for the hook digest limit and refusals (EVO #215)                                        | Not offered yet |
| 9429d61          | bridge/process/ProcessRunTokenReaderTests.swift                                                                     | Swift tests for the procargs parser, observations and sysctl retry, run on macOS CI (EVO #210) | Not offered yet |
| a722ff6          | package.json, package-lock.json                                                                                     | cross-spawn 7.0.6 to 7.1.2 for GHSA-ghv9-86vm-4v8m (critical; dependency review on EVO #228)   | Not offered yet |
| 7caadfe          | package.json, package-lock.json                                                                                     | isomorphic-git 1.38.7 to 1.38.8 for GHSA-pvh8-4vwp-j58p (high; dependency review on EVO #228)  | Not offered yet |
| 229f5d9          | package.json, package-lock.json                                                                                     | ws 8.21.0 to 8.23.0 for GHSA-37g9-w4hg-h9qr (high; npm audit of the same lockfile)             | Not offered yet |
| 046070c          | scripts/verify-tools/skills/package.json, scripts/verify-tools/skills/package-lock.json                             | tar 7.5.22 to 8.0.2 by override: 21 node-tar GHSAs, past skills' ^7.5.20 (see note below)      | Not offered yet |
| ad52bca          | third_party/wakaru/crates/core/tests/bundles/metro-gen/package.json, package-lock.json                              | browserslist 4.28.7, image-size 2.0.3, ws 7.5.14 by override (high; npm audit)                 | Not offered yet |
| d984c6c          | third_party/wakaru/crates/core/tests/bundles/rollup-gen/package.json, package-lock.json                             | @rollup/plugin-terser 1.0.0 for serialize-javascript GHSA-5c6j-r48x-rmvq (high; npm audit)     | Not offered yet |
| 4a777f3          | third_party/wakaru/crates/core/tests/bundles/vite-gen/package.json, package-lock.json                               | vite 6.4.6, postcss, nanoid, source-map-js by override (high; npm audit)                       | Not offered yet |
| a4d8063          | third_party/wakaru/docs-site/examples/shop-demo/package.json, package-lock.json                                     | cross-spawn 7.1.2 by override for GHSA-ghv9-86vm-4v8m (critical; npm audit)                    | Not offered yet |
| b0533a1          | third_party/wakaru/docs-site/package.json, package-lock.json                                                        | next 16.4.5 and patched transitives (critical; npm audit)                                      | Not offered yet |
| 85293d2          | third_party/wakaru/playground/package.json, package-lock.json                                                       | vite 6.4.6, browserslist, postcss, nanoid, source-map-js by override (high; npm audit)         | Not offered yet |
| 4a3e483          | third_party/wakaru/testcases/browserify/package.json, pnpm-lock.yaml                                                | pnpm.overrides for pbkdf2, sha.js, elliptic, shell-quote and others (critical; pnpm audit)     | Not offered yet |
| 21a6a53          | third_party/wakaru/testcases/webpack5/package.json, pnpm-lock.yaml                                                  | pnpm.overrides for cross-spawn, browserslist, terser-webpack-plugin (critical; pnpm audit)     | Not offered yet |
| 72e8e11          | third_party/wakaru/Cargo.lock                                                                                       | url 2.5.9 for RUSTSEC-2026-0592 (cargo audit)                                                  | Not offered yet |
| 23eaf30          | third_party/unblob/Cargo.lock, third_party/unblob/rust/Cargo.toml                                                   | pyo3 0.29.0 for GHSA-36hh-v3qg-5jq4 (high) and crossbeam-epoch 0.9.20 (cargo audit)            | In upstream     |
| 6aaed5f          | third_party/unblob/pyproject.toml, third_party/unblob/uv.lock                                                       | cryptography 50.0.0, pillow 13.0.0, certifi and others (critical; OSV)                         | Not offered yet |
| 2d7eb2a          | bridge/ghidra/ReaGhidraBridge.java, tests/evaluation/ghidraRegexTimeLimit.test.ts                                   | Regex search bounded at 10 s per value (ReDoS; CodeQL java/regex-injection)                    | Not offered yet |
| 2d7eb2a          | src/ghidra/GhidraProviderClient.ts, src/ghidra/GhidraProviderCapabilities.ts                                        | regex_search_timed_out mapped to a cpu resource constraint; limitation text                    | Not offered yet |
| 2d7eb2a          | src/ghidra/GhidraProvider.behavior.test.ts                                                                          | Test row for regex_search_timed_out                                                            | Not offered yet |
| 8344af4          | scripts/fixtures/page-cdp-proxy.mjs, scripts/fixtures/page-cdp-proxy.d.mts                                          | Proxy forwards only to the verifier's loopback Chrome (js/request-forgery)                     | Not offered yet |
| 8344af4          | tests/evaluation/pageCdpProxy.test.ts                                                                               | Tests for the proxy's loopback upstream and forwarded routes                                   | Not offered yet |
| b17ee95          | src/cli.ts                                                                                                          | Amp settings.json read once, no existsSync check first (js/file-system-race)                   | Not offered yet |
| b17ee95          | scripts/verify-apktool.mjs, scripts/verify-adb.mjs, scripts/verify/apple/macho-occurrences.mjs                      | Size, digest and mode read once or through one descriptor (js/file-system-race)                | Not offered yet |
| b17ee95          | scripts/lib/verifier-file-snapshot-owner.mts                                                                        | Snapshot file opened before any lstat (js/file-system-race)                                    | Not offered yet |
| b17ee95          | scripts/verify-windows-native.mjs, scripts/verify-qwen-client.mjs                                                   | Mixed-separator helper; Evidence path passed as base64 (CodeQL sanitization rules)             | Not offered yet |
| 9a54612          | scripts/fixtures/page-cdp-proxy.mjs, tests/evaluation/pageCdpProxy.test.ts                                          | Proxy upstream matched as exact http://127.0.0.1:<port> text (SecLists SL-1)                   | Not offered yet |
| bd4b5c6          | scripts/fixtures/page-cdp-proxy.mjs, tests/evaluation/pageCdpProxy.test.ts                                          | Page ids without dots, so .. cannot reach /devtools/ upstream (SecLists SL-2)                  | Not offered yet |
| 4e48c36          | scripts/verify/clients/evidence-read-command.mjs (+ .d.mts), scripts/verify-qwen-client.mjs                         | Qwen Evidence read command in its own module, testable with hostile names                      | Not offered yet |
| 5f118f3          | third_party/README.md                                                                                               | pwndbg added to the engines EVO vendors (owner decision 2026-12-03)                            | Not offered yet |
| 9662cf0          | third_party/README.md                                                                                               | pwntools added to the engines EVO vendors (owner decision 2026-12-03)                          | Not offered yet |
| 14791d5          | third_party/README.md                                                                                               | WABT added to the engines EVO vendors (owner decision 2026-12-03)                              | Not offered yet |
| f650314          | third_party/README.md                                                                                               | EVMole added to the engines EVO vendors (owner decision 2026-12-03)                            | Not offered yet |
| 90abdc2          | third_party/README.md                                                                                               | mitmproxy added to the engines EVO vendors (owner decision 2026-12-03)                         | Not offered yet |
| 59bebda          | third_party/evmole/evmole/Cargo.toml, Cargo.lock                                                                    | pyo3 0.29.0 for GHSA-36hh-v3qg-5jq4 (high) and ruint 1.20.0 (cargo audit)                      | Not offered yet |
| 8373c3b          | third_party/evmole/evmole/javascript/package.json, package-lock.json                                                | fast-uri, handlebars, markdown-it by override (critical; npm audit)                            | Not offered yet |
| 40de8e9          | third_party/evmole/evmole/agent/mcp/package.json, package-lock.json                                                 | MCP SDK 1.32.0, zod 4.6.6 and patched transitives (critical; npm audit)                        | Not offered yet |
| 2073263          | third_party/evmole/evmole/javascript/examples/webpack/package.json, package-lock.json                               | browserslist, cross-spawn, lodash, terser-webpack-plugin by override (critical; npm audit)     | Not offered yet |
| f6610d0          | third_party/evmole/evmole/javascript/examples/vite/package.json, package-lock.json                                  | vite 6.4.6, nanoid, postcss, rollup, source-map-js by override (high; npm audit)               | Not offered yet |
| ffbce55          | third_party/evmole/evmole/javascript/examples/parcel/package.json, package-lock.json                                | base-x, browserslist, js-yaml, picomatch by override (high; npm audit)                         | Not offered yet |
| ef77d5b          | third_party/evmole/evmole/javascript/examples/parcel_packageExports/package.json, package-lock.json                 | base-x, browserslist, js-yaml, picomatch by override (high; npm audit)                         | Not offered yet |
| 21e816e          | third_party/web-network-captures/mitmproxy/pyproject.toml, uv.lock, mitmproxy/net/tls.py                            | brotli, certifi, uv, cryptography 50.0.0 and others; v12.3.1 TLS probe fix (critical; OSV)     | Not offered yet |
| 3e06a9a          | third_party/web-network-captures/mitmproxy/web/package.json, package-lock.json                                      | cross-spawn, vite 7.3.7, lodash 4.18.1 and others by override (critical; npm audit)            | Not offered yet |
| c0c223f          | third_party/pwndbg/pwndbg/pyproject.toml, uv.lock                                                                   | certifi, GitPython 3.2.1, cryptography 50.0.0, uv 0.13.4 and others (critical; OSV)            | Not offered yet |
| e3b3e42          | third_party/evmole/evmole/javascript/package.json, package-lock.json                                                | npm wasm-pack installer dropped: its tar 7.5.22 has high advisories, fixed only in tar 8       | Not offered yet |
| 09dc7d1          | third_party/evmole/evmole/javascript/examples/webpack/package.json, package-lock.json                               | lodash 4.18.1 by override, replacing the withdrawn 4.18.0 (fitment #262)                       | Not offered yet |
| 09dc7d1          | third_party/web-network-captures/mitmproxy/web/package.json, package-lock.json                                      | lodash 4.18.1 by override, replacing the withdrawn 4.18.0 (fitment #262)                       | Not offered yet |
| 1d7178f          | tests/evaluation/evidenceReadCommand.test.ts                                                                        | Required test for the Evidence read command with hostile names (fitment #248)                  | Not offered yet |

### Notes on local fixes

- **Skills CLI tar override (046070c; fitment #239, #240).** The lockfile-pinned
  Skills CLI that `verify:package` runs (`scripts/verify-tools/skills`)
  overrides tar to 8.0.2. skills 1.7.2 declares `tar: ^7.5.20`, so this forces
  a major version outside the range skills requests. Every tar 7 release is
  affected by high advisories fixed only in tar 8 (8.0.2 for the last one):
  GHSA-25mm-r35j-6hgm, GHSA-mhqm-9wj8-w7r4, GHSA-jmj2-9c5q-vw73,
  GHSA-hqgx-p3r3-2cfg, GHSA-gvrf-jx37-rjv5, GHSA-6wwr-g865-f46r,
  GHSA-4pf9-5fpx-xmr6, GHSA-3wwj-8j6r-q339, GHSA-98v3-7xjr-fg83,
  GHSA-wpwg-r92p-fjjh, GHSA-rgjp-p5j7-w36x, GHSA-qv2w-fc3h-pm27,
  GHSA-p96f-8xj2-g85p (moderate), GHSA-mpg7-vg3p-wc3m, GHSA-ffhw-4r4q-5cwv,
  GHSA-7c32-79xj-j3jp, GHSA-72fp-85cc-g945, GHSA-ph3c-p786-j4rp,
  GHSA-xm6h-2993-3ch9, GHSA-9hmx-4f52-v64x and GHSA-9239-v992-p74f.
  `npm audit` reports none for tar 8.0.2. tar 8 requires Node >=22; skills
  1.7.2 already requires Node >=22.20.0, and CI uses 24.22.1 (`.nvmrc`), so the
  floor does not change. tar 8.0.2 drops tar 7's dependencies (minipass,
  minizlib, chownr, @isaacs/fs-minipass, yallist). The repository skill check
  (`scripts/verify-repository-skill.mjs`) ran against this lockfile under Node
  22.23.5 and 24.22.1 on 2026-12-06 and installed the 8 skill files unchanged.
  Remove the override once skills depends on tar 8.0.2 or later.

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
