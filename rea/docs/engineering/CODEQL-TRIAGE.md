# CodeQL triage: `rea/` scope

Status: first triage, 2026-11-07; updated for EVO #228, 2026-12-03
Scope: `rea/` (EVO ADR-0046 Amendment 1), under EVO ADR-0049 and Catylist ADR-0009
Source: CodeQL 2.27.2 `security-extended`. The scans were the PR analysis of
EVO #188 and a whole-tree run (EVO Actions run 42345658923, SARIF retained as
artifacts).
Reviewer: claude-code (agent triage; owner confirmation pending)

This file is EVO-owned scope evidence. It records a disposition for every
CodeQL result that blocked or was flagged on the first promotion that carried
`rea/`, and the categories of the remaining whole-tree results. Code fixes are
`REA-Local` changes listed in `rea/LOCAL-CHANGES.md`.

## Results flagged on EVO #188

The 20 `rea/` results, plus one in EVO's own workflow, that GitHub annotated
as new in the promotion:

| Location                                                                  | Rule                          | Disposition                                                                                                                                                                                                                                                                                                                                                                                                      |
| ------------------------------------------------------------------------- | ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/application/desktop/DesktopBuildBundle.ts:62`                        | js/file-system-race           | **Fixed** (27f6294): the apt key is read through one bounded descriptor.                                                                                                                                                                                                                                                                                                                                         |
| `src/application/decompileDirectory/exportTree.ts:653`                    | js/file-system-race           | **Fixed** (27f6294, b6f0095; tests bc712dd): the journal is opened first (no-follow, non-blocking) and checked on its descriptor, with no name check before the open.                                                                                                                                                                                                                                            |
| `scripts/electron-active-hook-boundaries.cjs:255`                         | js/file-system-race           | **Fixed** (27f6294): the shipped hook hashes the add-on through one bounded descriptor.                                                                                                                                                                                                                                                                                                                          |
| `scripts/build-windows-native.mjs:71`                                     | js/http-to-file-access        | **Fixed** (27f6294): downloads are verified against SHASUMS256 before they are written. CodeQL still reports the write (now line 82) as network data written to a file, because writing a verified download to disk is this script's job. Dismiss as won't fix.                                                                                                                                                  |
| `src/artifacts/SafeOutputTree.ts:326`                                     | js/file-system-race           | Not a defect. REA reopens its own just-written output with `O_NOFOLLOW`, checks the descriptor's identity against the file it created exclusively (line 260), then hashes it and compares the result with the inventory. Still reported on EVO #228; dismiss as false positive.                                                                                                                                  |
| `src/cli.ts:522`                                                          | js/file-system-race           | **Fixed** (b17ee95): Amp's `settings.json` is read once, and a missing file means "not created"; there is no `existsSync` check before the read.                                                                                                                                                                                                                                                                 |
| `src/filesystem/RegularFile.ts:121`                                       | js/insecure-temporary-file    | False positive. Every flagged source is a temp file created by a test (`tests/boundary/...`). Product code only opens an existing file read-only. Still reported on EVO #228; dismiss as used in tests.                                                                                                                                                                                                          |
| `bridge/ghidra/ReaGhidraBridge.java:4959`                                 | java/regex-injection          | Intended, and the ReDoS is **fixed** (2d7eb2a). Regex search is the feature, and the pattern comes from the local agent session, so CodeQL will keep reporting it. Each value is now matched through a deadline-checked `CharSequence`: a match running over 10 s fails as `regex_search_timed_out` (a resource constraint that keeps the session), and matches that finish are unchanged. Dismiss as won't fix. |
| `scripts/fixtures/page-cdp-proxy.mjs:151`                                 | js/request-forgery (critical) | **Fixed** (8344af4; SecLists SL-1 9a54612, SL-2 bd4b5c6): the proxy accepts only the endpoint spelled exactly `http://127.0.0.1:<port>`, forwards only `/json/version` and `/json/list` by constant path, and page sockets only for an id without dots.                                                                                                                                                          |
| `scripts/verify-windows-native.mjs:252`, `:347`                           | js/incomplete-sanitization    | **Fixed** (b17ee95): the deliberate first-backslash swap that tests mixed-separator paths is a named helper using `indexOf`, not `replace()`.                                                                                                                                                                                                                                                                    |
| `scripts/verify/apple/macho-occurrences.mjs:15`, `:77`                    | js/file-system-race           | **Fixed** (b17ee95): mode, bytes and the `chmod` round trip use one descriptor.                                                                                                                                                                                                                                                                                                                                  |
| `scripts/verify-apktool.mjs:68`, `scripts/verify-adb.mjs:303`             | js/file-system-race           | **Fixed** (b17ee95): size and digest come from one read of the file.                                                                                                                                                                                                                                                                                                                                             |
| `scripts/lib/verifier-file-snapshot-owner.mts:43`                         | js/file-system-race           | **Fixed** (b17ee95): the file is opened first; `lstat` runs only after `ENOENT`, to tell a missing name from a dangling link.                                                                                                                                                                                                                                                                                    |
| `scripts/verify-qwen-client.mjs:333`                                      | js/bad-code-sanitization      | **Fixed** (b17ee95; moved to `scripts/verify/clients/evidence-read-command.mjs` in 4e48c36): the Evidence path enters the generated script as base64, not as a `JSON.stringify` literal.                                                                                                                                                                                                                         |
| `scripts/verify/clients/{anthropic-model,gemini-model,model}-fixture.mjs` | js/http-to-file-access        | Local mock model servers log their own requests to a temp folder; test only. Still reported on EVO #228 (lines 30, 28 and 49); dismiss as used in tests.                                                                                                                                                                                                                                                         |
| `.github/workflows/aes-sec-001-governance.yml:26` (EVO)                   | actions/unpinned-tag          | **Fixed** in EVO #193: the AEMS reusable workflow is pinned by commit.                                                                                                                                                                                                                                                                                                                                           |

## Remaining whole-tree results

The whole-tree run reported 204 results: 2 critical, 145 high and 57 medium.
Beyond the table above:

- **`third_party/wakaru/testcases/webpack5/dist/modules.js`** (property
  injection, XSS, dynamic method calls, one critical): bundled webpack
  _output_ used as a decompiler test input. It is not executed by REA.
- **`tests/**`, `src/**/*.test.ts` and `tests/fixtures/**`** (about 70
  file-system races, fake servers): test code on temp files the tests own.
- **`third_party/binwalk/src/structures/common.rs:167`** (rust/cleartext-logging):
  logs a parsed SquashFS uid table in debug output. That is filesystem
  metadata, not a secret. Upstream binwalk.
- **`src/native/SignatureTargetBinding.ts:329`** and
  **`src/flutter/FlutterBuildProvider.ts:1172`** (js/file-system-race): not a
  defect. The first checks with `lstat` and then opens with
  `O_NOFOLLOW | O_NONBLOCK`. The second reopens a file REA created
  exclusively (`wx`) in its own snapshot root.
- **`src/hopper/HopperFileOffset.ts:155`** (js/insecure-temporary-file): the
  same pattern as `RegularFile.ts`. The temp files are created by the tests.
- **`src/javascript/analysis/JavaScriptAnalysisWorker.ts:790`**: **fixed**
  (27f6294). The checkpoint's size checks and read now use one descriptor.

EVO's own C code had two results, outside `rea/`. Both stay with EVO's
AES-SEC-001 process:

- `src/project_provider_sandbox.c:308` (cpp/path-injection): not a defect. The
  "user input" is a numeric PID read with `%ld` from `/proc/<pid>/task/<tid>/children`
  and formatted back into a `/proc` path.
- `tests/product_cli_test.c:95` (cpp/world-writable-file-creation): the test
  sets a fixture folder to 0777 on purpose, to check that
  `evo_product_stage_prepare` refuses a shared writable output parent. It then
  restores 0700.

## EVO #228 (release promotion)

GitHub annotated the same 16 results as new on the promotion to `main`
(check summary: 17 alerts, 1 critical). 2d7eb2a, 8344af4 and b17ee95 fix ten
of them and the ReDoS behind the Ghidra regex result; a local CodeQL 2.27.2
`security-extended` run on the changed files reports none of the ten. The
remaining six are dispositioned in the table above and are for the owner to
dismiss: `ReaGhidraBridge.java` (won't fix), `SafeOutputTree.ts:326` (false
positive), `RegularFile.ts:121` (used in tests), the three model fixtures
(used in tests) and `build-windows-native.mjs:82` (won't fix). The same scan
also reports `src/hopper/HopperFileOffset.ts:155`,
`src/flutter/FlutterBuildProvider.ts:1172` and
`src/native/SignatureTargetBinding.ts:329`, dispositioned under "Remaining whole-tree results".

The fixes were also checked with hostile inputs from SecLists (AES-SEC-003;
EVO `docs/engineering/SECLISTS-SECURITY-CHECKS.md`, report-only workflow
`seclists-security.yml`). That found two defects in the page CDP proxy, each
fixed in its own commit:

- **SL-1** (low, 9a54612): the upstream check parsed the endpoint as a URL, so
  spellings that normalize to loopback (`2130706433`, `0x7f000001`, `127.1`,
  `127.0.0.1.`, an embedded tab) passed, and unparseable values threw
  `TypeError`. It is now matched as text.
- **SL-2** (medium, bd4b5c6): a page id of `..` or `.` was forwarded and
  normalized upstream to `/devtools/` or `/devtools/page/`. Page ids are now
  `[A-Za-z0-9_-]+`.

The regex time limit (97,760 cases) and the Qwen Evidence command (1,121
hostile names) were clean.

## Open items

- **Dismissals in code scanning.** This session cannot dismiss alerts (the
  API is not available to it). The dispositions above are the record. In the
  Security tab the owner can dismiss them as "false positive", "used in
  tests" or "won't fix".
