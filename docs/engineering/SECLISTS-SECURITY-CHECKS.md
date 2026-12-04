# SecLists hostile-input checks

Status: report-only pilot (AES-SEC-003, AEMS-ADR-003)
Workflow: [`.github/workflows/seclists-security.yml`](../../.github/workflows/seclists-security.yml)
Corpus: [`tools/ci_security/seclists.json`](../../tools/ci_security/seclists.json),
SecLists `c4a05c45d5d2120bad53a2e9decdb860b0b516d3` (2026-12-02), the commit AEMS pins in
`config/aes-sec-003-seclists.json`

These checks feed [SecLists](https://github.com/danielmiessler/SecLists) payloads
to the input boundaries of the `rea/` code fixed for CodeQL findings in EVO #236
(see `rea/docs/engineering/CODEQL-TRIAGE.md`).

## Corpus

SecLists is never vendored. `tools/ci_security/seclists.py fetch` downloads only
the files listed in the manifest, from raw.githubusercontent.com at the pinned
commit, into `.cache/seclists/<commit>`, and refuses any file whose SHA-256
differs. Each check verifies every list again before reading it. A missing or
mismatched corpus is indeterminate (exit 2), never a pass. Changing the commit
or a list is a dependency change and needs a reviewed pull request that
refreshes every digest (`seclists.py pin --from <checkout>`).

The REA engine checks (`docs/engineering/REA-ENGINES-CI.md`) read the lists
tagged `rea-engines` ("engines" below) as hostile input for the vendored
engines under `rea/third_party/`.

| Use                      | SecLists file                                             | SHA-256                                                            | Checks                      |
| ------------------------ | --------------------------------------------------------- | ------------------------------------------------------------------ | --------------------------- |
| metacharacters           | `Fuzzing/Metacharacters.fuzzdb.txt`                       | `ee2241c0f31f3de75bf23c3233190c71f88b03c7129085dc49c8ae3e0b06c401` | regex, qwen, engines        |
| naughty-strings          | `Fuzzing/big-list-of-naughty-strings.txt`                 | `9bc3cee68d957ce65fef9d6803ab9c9c0c61c08248cfb45a25feb288c4658bb5` | regex, proxy, qwen, engines |
| overflow-strings         | `Fuzzing/FuzzingStrings-SkullSecurity.org.txt`            | `26ad3fba350d119af682de238181f7349a52244bf76ace9c8aee8e569da9c2cf` | regex                       |
| special-chars            | `Fuzzing/special-chars.txt`                               | `35d0cac8294508c83d31bcdbd263464c78064ea719be4e5a54ce96f4f24d327c` | regex                       |
| unicode                  | `Fuzzing/Unicode.txt`                                     | `b952dfffaf73d5deefa5ea5dd722fa08bc31d0ef3744454a520229040d8c82b1` | regex                       |
| format-strings           | `Fuzzing/FormatString-Jhaddix.txt`                        | `c8586e9dd6552afcd859fe8d59c92bb5dcef027b4a17a4d412073ac0db9c13bb` | regex, engines              |
| url-schemes              | `Fuzzing/curl-protocols.txt`                              | `a0230d4e64b45a1175e0af3f973b6fc5182c4c88e0c0fc20843675d5a07e6383` | proxy, engines              |
| uri-hex                  | `Fuzzing/URI-hex.txt`                                     | `4921a0d422a662ecf12c201de03aedc163a1202e6e0e66a551592f8c903ffd2b` | proxy                       |
| double-uri-hex           | `Fuzzing/doble-uri-hex.txt`                               | `4bc19d8cd337fc1b586d4a8cfe563cb5bd3fcc1d63ee08de8eed8776eafb4538` | proxy                       |
| special-chars-urlencoded | `Fuzzing/special-chars + urlencoded.txt`                  | `c2562c4966c955781f06e09d47113aa0891566bd2411359f26fb6ba00785da9f` | proxy                       |
| reverse-proxy-paths      | `Discovery/Web-Content/reverse-proxy-inconsistencies.txt` | `1649cd23b8f8adee49fddd0708232985eb5362b622a6853cca5f85c2ff976ff4` | proxy                       |
| lfi                      | `Fuzzing/LFI/LFI-Jhaddix.txt`                             | `2fe4a8e45cb25ced4cd21344744c7821acdf050ce07bf3299d7ef3529cacf1a3` | proxy, engines              |
| router-ips               | `Discovery/Infrastructure/common-router-ips.txt`          | `cd188a14812ee5eecc151a3b44a6b29326b64c13b3fdc684da6aaa29b9cdebb0` | proxy                       |
| command-injection        | `Fuzzing/command-injection-commix.txt`                    | `e8a3d8e9251ecea011d58994856fb7aae8c9ef9c074d97b3868afbe1240769af` | qwen, engines               |
| xss-polyglots            | `Fuzzing/XSS/Polyglots/XSS-Polyglots.txt`                 | `6c834cacfcbf17699d91d383a3af500116237d17df83b4c3498caaec5832eafb` | engines                     |
| xss                      | `Fuzzing/XSS/robot-friendly/XSS-Jhaddix.txt`              | `1b7ec661af015daa7d8d67d3c9032099275e346b503ec8686f8b7df4dca3ca69` | engines                     |
| xxe                      | `Fuzzing/XXE-Fuzzing.txt`                                 | `0542e81dea83030b07a10d54583ee73dc089b7981642743a8d65f3c1cd871796` | engines                     |
| numeric-edge             | `Fuzzing/numeric-fields-only.txt`                         | `08c162fc477db7897a26d3506e211c1b7b6560cb956d485c3275282030e91b82` | engines                     |

SecLists at this commit has no dedicated SSRF or ReDoS list. The proxy check
therefore combines the encoding, scheme, traversal and IP lists above with
built-in loopback spellings (decimal, octal and hex, `0`, `[::]`, `localhost.`,
userinfo, DNS-rebinding hosts). The regex check uses the metacharacter,
naughty-string, special-character, format-string, Unicode and overflow lists as
patterns and values, plus classic catastrophic patterns.

## Checks

| Job                                  | Target                                                                                                                         | What must hold                                                                                                                                                                                                                                                                                                                                                     | Code                                                                     |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------ |
| `seclists_rea_regex_time_limit`      | `rea/bridge/ghidra/ReaGhidraBridge.java` `regexMatcher`, `BoundedRegexInput` (compiled from the shipped source without Ghidra) | Every pattern and value ends as a match, no match, `invalid_regex_pattern`, `regex_stack_exhausted` or `regex_search_timed_out` within the limit plus 2 s; no crash or hang; a finished match equals plain `java.util.regex`. The corpus runs with a 250 ms limit; the shipped 10 s limit stops `(.*a){12}x`, `(.*a){20}` and `(a+)+$` on long non-matching input. | `tools/ci_security/seclists_rea/regex_time_limit.mjs`, `RegexProbe.java` |
| `seclists_rea_cdp_proxy_target`      | `rea/scripts/fixtures/page-cdp-proxy.mjs`                                                                                      | Only `http://127.0.0.1:<port>` passes as the upstream. Hostile request-targets and upgrade paths reach the fake DevTools upstream only as `/json/version`, `/json/list`, or the exact `/devtools/page/<id>` asked for.                                                                                                                                             | `tools/ci_security/seclists_rea/cdp_proxy_target.mjs`                    |
| `seclists_rea_qwen_evidence_command` | `rea/scripts/verify/clients/evidence-read-command.mjs`                                                                         | With hostile file names (and executable names), the command run by `/bin/sh` reads exactly that file, prints its facts and creates nothing.                                                                                                                                                                                                                        | `tools/ci_security/seclists_rea/qwen_evidence_command.mjs`               |

The other CodeQL fixes in EVO #236 have no hostile input boundary: `cli.ts`
reads the fixed Amp settings path, the apktool, adb and Mach-O verifiers and
the snapshot owner read paths the verifier itself chose, and the
mixed-separator helper is test-internal.

Each check prints the lists it read with their digests and one of `pass`,
`violation` or `indeterminate`. `tools/ci_security/seclists_run.sh` writes the
outcome to the job summary and exits 0 while `SECLISTS_MODE=report-only`.
These jobs are separate from the required REA tests; the regressions they found
are also covered by required tests in `rea/tests/evaluation/`.

## Running locally

```bash
python3 tools/ci_security/seclists.py fetch
(cd rea && npm ci --ignore-scripts)
node tools/ci_security/seclists_rea/regex_time_limit.mjs      # needs javac and java
node tools/ci_security/seclists_rea/cdp_proxy_target.mjs
node tools/ci_security/seclists_rea/qwen_evidence_command.mjs
```

## Promotion

Report-only results never block a merge. To make a check blocking: the
findings below are fixed or waived, the owner approves, the job name is added
to the ruleset, and `SECLISTS_MODE` is set to `enforce` (Catylist ADR-0007
§2.5, ADR-0009).

## First-run findings (2026-12-04, SecLists `c4a05c45d5d2`)

| ID   | Severity                    | Where                                                              | Finding                                                                                                                                                                                                                                                                                                                                                                                                                                       | Fix                                                                                                         |
| ---- | --------------------------- | ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| SL-1 | Low (input validation)      | `rea/scripts/fixtures/page-cdp-proxy.mjs` `loopbackDevToolsOrigin` | The upstream was parsed with WHATWG URL, so spellings that normalize to loopback were accepted: `2130706433`, `0177.0.0.1`, `0x7f000001`, `127.1`, `127.0.0.1.`, `%31%32%37.0.0.1`, `HTTP:`, `http:/`, empty userinfo, a lone `?` or `#`, `/..`, surrounding spaces and an embedded tab (36 spellings). 1,854 unparseable values (control-character encodings, `file://`) escaped as `TypeError: Invalid URL` instead of the proxy's refusal. | **Fixed** (9a54612): matched as text, `^http://127.0.0.1:<1-65535>/?$`; 16 cases in `pageCdpProxy.test.ts`. |
| SL-2 | Medium (fixture SSRF scope) | same file, page-socket upgrade                                     | The page id allowed `.`, so `/devtools/page/..` was forwarded and normalized to `/devtools/` upstream, and `/devtools/page/.` to `/devtools/page/`: DevTools endpoints outside the page sockets the proxy exists to expose (84 forwarded paths in all, 82 of them dotted ids such as `.bash_history`).                                                                                                                                        | **Fixed** (bd4b5c6): ids are `[A-Za-z0-9_-]+`; upgrade test in `pageCdpProxy.test.ts`.                      |

Clean results:

- Regex: 97,760 cases (2,166 invalid patterns, 1,592 time-limit stops, the
  rest matches or no-matches equal to plain `java.util.regex`); no crash, no
  hang, no case over its limit.
- Proxy: after SL-1 and SL-2, 20,920 cases; nothing but the exact endpoint
  passes, and the upstream sees only the allowed paths.
- Qwen command: 1,121 hostile file and executable names; each read exactly its
  file and ran nothing else.
