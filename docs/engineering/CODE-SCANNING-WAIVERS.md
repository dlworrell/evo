# Code scanning waivers

Repository: `dlworrell/evo`
Owner of every waiver: `dlworrell`
Review date of every waiver: 2027-03-31, or at the next REA re-ingest if that is sooner

CodeQL reports each alert below correctly, but the code does what its authors
intended and EVO does not change it now. Each alert is listed with its exact
path, rule and count in
[`code-scanning-dispositions.toml`](code-scanning-dispositions.toml), and each
of its "won't fix" entries names one waiver here.

Status: **proposed**. The owner approves the waivers by running the
"Code scanning dispositions" workflow with `apply` turned on. That run dismisses
the listed alerts on `main`, with these reasons. Until then the alerts stay
open. Merging `code-scanning-approvals.toml` into `dev-daily` approves the
waivers of the alerts it names, and dismisses those. A waiver covers only the count in the list: one more alert of the same
kind in the same file stays open.

These waivers are separate from [`AES-SEC-001-waivers.md`](AES-SEC-001-waivers.md),
which covers the secure C and C++ rules and has no approved waiver.

Two facts apply to every waiver for a path under `rea/third_party/`. EVO keeps
those copies so that they can be built, tested and scanned. REA's adapters,
packages and checks use separately installed releases, not these copies
(`rea/third_party/README.md`), and neither EVO nor REA ships them.

## CSW-001: EVO runs the project's own command

- **Rule:** cpp/uncontrolled-process-operation
- **Where:** `src/project_provider_sandbox.c`, the `execvp` call of the sandbox launcher
- **Why:** `evo` exists to run the command that a project declares, and to measure it.
- **What keeps it safe:** the program started is always `bwrap`. The project's
  command is a list of arguments after it, never a shell string, and runs with
  the declared limits on time, memory, processes and network.
- **Evidence:** the project provider and product CLI tests in `tests/`.
- **Plan:** none to remove. Reassess if the sandbox launcher changes.

## CSW-002: Ghidra regular expression search

- **Rule:** java/regex-injection
- **Where:** `rea/bridge/ghidra/ReaGhidraBridge.java`, `regexMatcher`
- **Why:** searching by regular expression is the feature.
- **What keeps it safe:** each value is matched for at most 10 seconds. A
  slower match fails as `regex_search_timed_out` and the session continues.
- **Evidence:** `rea/tests/evaluation/ghidraRegexTimeLimit.test.ts`.
- **Plan:** none to remove. Reassess if Ghidra offers an engine without backtracking.

## CSW-003: REA maintainer scripts that use the network

- **Rules:** js/http-to-file-access, js/file-access-to-http
- **Where:** `rea/scripts/build-windows-native.mjs`,
  `rea/scripts/generate-wpf-baml-known-types.mjs`, `rea/scripts/ci/npm-release.mjs`
- **Why:** these scripts download pinned build inputs, or ask the npm registry
  whether a version is published.
- **What keeps it safe:** each download must match a SHA-256 before it is used.
  The registry question holds only the public package name and version.
- **Evidence:** the digest checks in the scripts themselves.
- **Plan:** remove a waiver when upstream REA removes or replaces its script.

## CSW-004: REA checks a small file and then reads it

- **Rule:** js/file-system-race
- **Where:** `readBoundedRegularFile` in `rea/src/application/ClientRegistrationIdentity.ts`,
  `scriptPackageEvidence` in `rea/src/application/InstalledReaPackage.ts`,
  `readShim` in `rea/src/process/AubeBinShim.ts`
- **Why:** each function checks the type and size of a small file by name and
  then opens it by name. The three are synchronous, and REA's lint rule
  `no-raw-file-handle-close` allows a file descriptor only through its
  asynchronous owner.
- **What keeps it safe:** the answer depends only on the bytes that were read.
  Two of the three check the length again after the read. Swapping the file
  needs write access to the user's own installation, and gives nothing that
  this access does not already give.
- **Evidence:** the setup and client registration tests under
  `rea/tests/boundary/filesystem/`.
- **Plan:** add a synchronous bounded read to REA's descriptor owner in
  `rea/src/filesystem/`, move the three functions to it, and offer that to
  upstream REA. Remove this waiver when it lands.

## CSW-005: pwntools makes its built programs executable

- **Rule:** py/overly-permissive-file
- **Where:** `pwnlib/asm.py` (three places) and `pwnlib/elf/elf.py`
- **Why:** each file is a program that was just built and must be run.
- **What keeps it safe:** mode 0755 lets only the owner change the file. The
  world-writable mode 0777 that `pwnlib/gdb.py` set on top is removed in EVO.
- **Evidence:** CodeQL no longer reports `pwnlib/gdb.py`.
- **Plan:** offer mode 0700 to pwntools, whose users may rely on 0755 for
  programs that another account runs.

## CSW-006: pwntools `Path.mktemp`

- **Rule:** py/insecure-temporary-file
- **Where:** `pwnlib/filesystem/path.py`
- **Why:** it is a public function that promises a name that does not exist yet.
  Creating the file would break that promise.
- **What keeps it safe:** no code in the vendored copy calls it.
- **Evidence:** a search of the vendored copy for `Path.mktemp`.
- **Plan:** ask pwntools to deprecate it in favour of `Path.mkdtemp`.

## CSW-007: pwntools accepts new SSH host keys

- **Rule:** py/paramiko-missing-host-key-validation
- **Where:** `pwnlib/tubes/ssh.py`, `ssh.__init__`
- **Why:** pwntools connects to short-lived practice hosts, which have a new key each time.
- **What keeps it safe:** unless `ignore_config` is set, it loads the user's
  `known_hosts`, and paramiko refuses a changed key for a known host. Files
  from the remote host can no longer be written outside the download folder
  (fixed in EVO).
- **Evidence:** `tools/rea_engines/test_vendored_fixes.py` for the download fix.
- **Plan:** offer pwntools an option that refuses unknown hosts.

## CSW-008: GitHub action files inside vendored engines

- **Rules:** actions/code-injection/medium, actions/unpinned-tag
- **Where:** `.github/actions/` of `rea/third_party/unblob` and `rea/third_party/wabt/wabt`
- **Why:** these belong to the release process of those projects.
- **What keeps it safe:** GitHub runs workflows only from EVO's top-level
  `.github/workflows`, and none of them uses these actions.
- **Evidence:** a search of `.github/workflows` for the two action paths.
- **Plan:** take the upstream versions at each re-ingest.

## CSW-009: demo pages, manuals and developer scripts of vendored engines

- **Rules:** js/code-injection, js/xss-through-dom, py/redos,
  js/file-system-race, js/shell-command-injection-from-environment,
  js/indirect-command-line-injection
- **Where:** WABT's `docs/demo` and PLY's `doc/makedoc.py`, mitmproxy's
  `docs/src/assets/search.js`, wakaru's `scripts/`
- **Why:** they are tools for the developers and readers of those projects.
- **What keeps it safe:** EVO neither runs the scripts nor hosts the pages. The
  input is the project's own documents, or what the user types in their own browser.
- **Evidence:** a search of EVO's workflows and `tools/rea_engines/engines.toml`,
  which build and test the engines but do not call these files.
- **Plan:** take the upstream versions at each re-ingest. If EVO ever hosts one
  of the pages, fix it first.

## CSW-010: file handling of the WABT command line tools

- **Rules:** cpp/toctou-race-condition, cpp/world-writable-file-creation
- **Where:** `ReadFile` in `src/common.cc`, `OutputBuffer::WriteToFile` and
  `FileStream` in `src/stream.cc`
- **Why:** the tools read and write the files that their user names, like any compiler.
- **What keeps it safe:** the tools run with the user's own rights. The input
  is opened for reading only, and the user's umask sets the mode of the output.
- **Evidence:** WABT's own test suite.
- **Plan:** take the upstream versions at each re-ingest.

## CSW-011: mitmproxy compatibility and local interface

- **Rules:** py/insecure-protocol, py/weak-sensitive-data-hashing,
  py/bind-socket-all-network-interfaces, py/log-injection, py/stack-trace-exposure
- **Where:** `net/tls.py`, `proxy/server.py`, `utils/htpasswd.py`,
  `net/free_port.py`, `contentviews/_registry.py`, `tools/web/app.py`
- **Why:** mitmproxy inspects old and new traffic, so it must know old TLS
  versions and read Apache's SHA-1 password entries. The other alerts are
  about messages to the person who runs it.
- **What keeps it safe:** the TLS probe has no peer. The insecure example
  server is separate from the real proxy. The free-port sockets close without
  accepting a connection. The web interface requires its user's token.
- **Evidence:** mitmproxy's own tests, which are vendored with it.
- **Plan:** take the upstream versions at each re-ingest.

## CSW-012: `elliptic` in a wakaru test case (dependency alert)

- **Advisory:** GHSA-848j-6mx2-7j84, low, no patched release
- **Where:** `rea/third_party/wakaru/testcases/browserify/pnpm-lock.yaml`
- **Why:** browserify brings it in to build a sample for the decompiler tests.
- **What keeps it safe:** the sample does no cryptography, and EVO does not run this build.
- **Evidence:** the other 126 dependency alerts of 2026-12-26 are fixed.
- **Plan:** update it when a fixed release appears. Dismiss the Dependabot alert
  by hand as "vulnerable code is not actually used". The workflow does not
  touch dependency alerts.
