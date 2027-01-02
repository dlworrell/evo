# ADR-0049: Language-Matched Security Checks on Every Change

Status: Accepted
Date: 2026-11-07 (America/Los_Angeles)
Owner: EVO
Builds on: [ADR-0046](ADR-0046-rea-assisted-recovery-and-source-admission.md) Amendment 1 (the `rea/` scope)
Governed by: [Catylist ADR-0009](https://github.com/dlworrell/Catylist/blob/main/docs/adr/ADR-0009-codeql-assisted-security-review.md) (CodeQL-assisted security review; Accepted)
Acceptance: accepted by the owner on 2026-11-07 (UTC) by merging [EVO #191](https://github.com/dlworrell/evo/pull/191)
Amended: 2026-12-04, Amendment 1 (REA third-party engine checks), proposed; accepted when the owner merges the pull request that adds it

## Context

On 2026-11-07, after REA was ingested under `rea/` (EVO #189), the owner directed:
"anytime a file changes, check the security of the appropriate programming
language."

Before this ADR:

- EVO's only security gate was AES-SEC-001 governance, which covers C and C++.
- `rea/` brought TypeScript and JavaScript (about 6,600 files), Python, Java,
  Swift, shell, and, through its vendored submodules, Rust and more.
  None of these had a security check.
- EVO's C build, test and analysis workflows ran on every change, including
  `rea/`-only changes they cannot affect. That breaks the owner's rule of
  2026-11-06 that one subgroup's gates never run on another subgroup's changes.

## Decision

1. **Each changed language gets its own check.** A `changes` job
   (`tools/ci_security/changed_languages.py`) reads the files a pull request or
   push changes and selects:
   - **CodeQL**, one analysis per changed language: C/C++, JavaScript/TypeScript,
     Python, Java/Kotlin, C#, Go, Rust, Ruby, and GitHub Actions workflows.
     It uses the `security-extended` query suite and build mode `none`
     (`autobuild` for Go). Results upload to code scanning.
   - The CodeQL action is pinned to the v4.39.3 commit, and the CLI to bundle
     2.27.2. That is the release AEMS's AES query packs are qualified on
     (ADR-0009 decision 4).
   - **ShellCheck** at warning severity for changed shell scripts.
   - **Dependency review** on pull requests. It fails when a change adds a
     dependency with a known vulnerability of high severity or worse, in any
     ecosystem (npm, pip, Cargo, Maven, Go and others).
   - **C and C++** also keep AES-SEC-001 governance, which still runs on every
     change for the repository remainder and the `rea/` scope.
2. **CodeQL starts report-only, as Catylist ADR-0009 requires** (decisions 3
   and 7).
   - `tools/ci_security/sarif_gate.py` flags a result with security severity
     7.0 or higher (high or critical) in a file the change touches. It
     annotates the line as a warning and lists it in the job summary.
   - Results in other files, and lower severities, are listed in code scanning
     but not flagged.
   - A missing, partial or failed analysis fails the job. ADR-0009 calls this
     indeterminate: it is never a clean pass.
   - Blocking on flagged results (`--mode block`) is a promotion under ADR-0009.
     It needs the CQL-G01 to CQL-G10 evidence and the owner's recorded approval
     for EVO's profile. This ADR does not authorize it.
   - ShellCheck and dependency review are not CodeQL. They fail on their
     findings: ShellCheck at warning severity in changed scripts EVO owns
     (outside `rea/`, and `rea/ci/`), and dependency review when a pull request
     adds a high-severity vulnerable dependency. ShellCheck findings in upstream
     REA and vendored scripts are reported as warnings: those files change
     through ingestion and syncs, and a fix to them is an `REA-Local` change.
     *(Added 2026-11-07, after the first promotion carrying all of `rea/`.)*
   - Each CodeQL run keeps its SARIF as a workflow artifact for 30 days
     (ADR-0009 decision 5).
3. **Languages with no check here are named, not hidden.** CodeQL's Swift
   analysis needs a macOS build. A change to Swift files produces a notice that
   no analysis ran for them.
4. **EVO's native checks skip `rea/`-only changes.**
   - Optional C workflows use `paths-ignore: rea/**`.
   - The required checks (`verify`, `formatting`, `static-analysis`) cannot use
     path filters: a required check that never reports blocks merging. A
     `changes` job therefore skips them, and a skipped job reports success.
   - Any change outside `rea/` still runs all of them.
   - A run whose change cannot be computed runs every check. That includes a
     manual run, a new branch and a missing base commit.
5. **Trust.** All of these run on hosted runners, never on
   `pull_request_target`. CodeQL jobs alone get `security-events: write` to
   upload results.

## Alternatives considered

- **GitHub's CodeQL default setup.** It analyses every language on every change.
  It cannot fail a pull request on new results in the files it changed, and the
  EVO repository cannot tune it.
- **Blocking from the start.** The owner's direction reads naturally as a
  gate, but Catylist ADR-0009 requires report-only until promotion evidence
  exists. The existing `rea/` tree is also untriaged. The ratchet for C and C++
  stays with AES-SEC-001.
- **A separate tool per language** (Bandit, ESLint security plugins, cargo-audit
  and so on). CodeQL covers these languages with one result format and one gate.
  Dependency review covers dependency vulnerabilities across ecosystems.

## Consequences

- A change runs only the analyses its languages need. A `rea/` TypeScript
  change runs CodeQL for JavaScript/TypeScript, REA's own checks and
  AES-SEC-001 governance. It does not run EVO's C build and tests.
- **Program scope.** Catylist ADR-0009 adopted CodeQL as a security-review
  input program-wide. This ADR is EVO's first per-language profile under it,
  in report-only mode.
  - It does not yet run the AEMS AES-SEC-001/002 query packs. Wiring those for
    C/C++ through the AEMS evaluator is a follow-up.
  - It does not change rulesets, and none of the new checks is required.
  - Swift and the other surfaces ADR-0009 lists as needing their own
    extraction are named as not assessed.
- **Promotion is a later owner decision.** Promoting a language profile to
  blocking, or making `Security` a required check, needs the ADR-0009 evidence
  package. The first report-only runs are the start of that evidence.

## Amendment 1 (2026-12-04): REA third-party engine checks

Status: Accepted (2026-12-04): the owner merged #242, which adds it.

### Context

The owner decided that release builds also build REA's third-party engines
(`rea/third_party/`, ADR-0046 Amendment 1) from source and run every security
and bug check against them. The decisions above do not cover them well:

- CodeQL runs only for the languages a pull request changes, with build mode
  `none`.
- Dependency review reads only the dependency changes in a pull request.
- Nothing builds the engines or runs their tests, fuzz targets or
  hostile-input checks.

### Decision

1. A data-driven manifest, `tools/rea_engines/engines.toml`, lists each
   vendored engine with its toolchain pins, build and test commands,
   lockfiles and audit tools, CodeQL languages, hostile-input and fuzz
   targets, and its known skips and failures with reasons. Adding an engine
   is a manifest entry. The workflow does not change.
2. The `REA engines` workflow (`.github/workflows/rea-engines.yml`) builds and
   tests each engine and audits its lockfiles. It runs CodeQL scoped to the
   engine, feeds it the pinned SecLists corpus as hostile input, and runs its
   fuzz targets. One aggregate job, `rea-engines`, reports pass, finding or
   indeterminate for each engine and check (Catylist ADR-0007 §2.3). It runs
   on pull requests into `main` and `fitment`, on pull requests into
   `dev-daily` that change the engines or the manifest, weekly, and on
   dispatch.
3. **CodeQL build mode.** For the engines, Java and Kotlin are analysed from a
   real build (`manual`), unlike decision 1's `none`. A release build of an
   engine is a build, and Kotlin needs one. Rust, Python and
   JavaScript/TypeScript keep `none`, the only mode their extractors support.
   Each analysis is scoped to the engine directory and uses
   `security-extended`. A finding is a result at security severity 7.0 or
   more, as in decision 2.
4. **Report-only.** The manifest's `mode` is `report-only`. Results are not
   uploaded to code scanning, `rea-engines` does not fail on findings, and it
   is not a required check. Issues are opened only on a dispatch with
   `mutation_policy: create-issues`, as in Project Zero.
5. **Ratchet.** Switching `mode` to `enforce` needs the steps in
   `docs/engineering/REA-ENGINES-CI.md` ("Ratchet to required"):
   - a stable baseline;
   - each finding fixed as an REA-Local change or decided by the owner;
   - the owner's written approval, which is the ADR-0009 promotion evidence
     for this profile;
   - a reviewed change to the manifest.

   Making `rea-engines` a required check, and adding it to the release
   readiness gates, are owner actions.

### Consequences

- Release and promotion pull requests carry evidence for every vendored
  engine, not only REA's own code.
- The checks run third-party build scripts and tests. They run on hosted
  runners with read-only contents permission and no secrets.
- A full run takes several runner-hours. Pull requests into `dev-daily` that
  do not touch the engines skip it, and the aggregate still reports.


## Amendment 2 (2026-12-04): one run per commit on promotions and releases

Status: Accepted (2026-12-04): the owner merged #254, which adds it.

### Context

Every workflow runs on `push` to `dev-daily`, `fitment` and `main` and on
every `pull_request`. Under the Catylist ADR-0013 flow, the only pull requests
into `fitment` are promotions from `dev-daily`, and the only pull requests into
`main` are release candidates from `fitment`. The head of such a pull request
is the commit the push run already tested. So each workflow ran twice on the
same commit. Release candidate #228 carried 161 check runs on one commit, and
CodeQL, the sanitizers, AES-SEC-001 governance and the SecLists checks each
ran twice.

The push runs cannot be the ones dropped. The fitment cycle gates the
`dev-daily` head before it opens a promotion, and the `fitment` head before it
opens a release candidate. Both gates read the check runs on that commit
before any pull request exists. Required status checks match by name on the
head commit, whatever event produced them.

### Decision

1. Each workflow that runs on `push` to `fitment` and `main` ignores pull
   requests into those branches (`pull_request.branches-ignore: [main,
   fitment]`). Its push run on the same commit is the evidence that the
   rulesets and the fitment gates read.
2. `rea-engines`, which ran only on pull requests, now runs a full build on
   `push` to `fitment` and `main`. On pull requests into `dev-daily` it runs as
   before, when engine sources, the manifest or the workflow change.
3. Pull requests into `dev-daily` are unchanged. They test a topic head, which
   no push run covers.
4. Skipped duplicate jobs are not used. A skipped check with the same name
   counts as passing and could hide a failed push run. The pull request run
   is not started at all.

### Consequences

- Each promotion and release commit is tested once per workflow, which halves
  runner time and the check list on those pull requests.
- A pull request into `main` or `fitment` from any other branch gets no CI.
  The rulesets then keep it blocked, which is the intended fail-closed
  result: under ADR-0013 such pull requests are not part of the flow.
- Code scanning results for these commits are uploaded under the branch ref
  (`refs/heads/fitment`, `refs/heads/main`), not under a pull request merge
  ref.
- `archive-audit` runs only on pull requests and is unchanged.

## Amendment 3 (2026-12-26): every open alert gets a fix or a recorded reason

Status: Proposed. The owner accepts it by merging the pull request that adds it.

### Context

CodeQL stays report-only (Catylist ADR-0009), and nothing carried its results
back into the work. By 2026-12-26, 319 code scanning alerts were waiting on
`fitment` and 127 dependency alerts on `main`. The owner asked for each one to
be fixed in the way its authors intended, or waived with a reason and a plan.

### Decision

1. `docs/engineering/code-scanning-dispositions.toml` lists every alert that is
   not fixed: path, rule, exact count, dismissal reason and comment. "Won't
   fix" also needs a waiver in `docs/engineering/CODE-SCANNING-WAIVERS.md`.
2. The CodeQL jobs compare each scan with that list and warn about any result
   it does not cover. This stays report-only, like the rest of the profile.
3. The owner starts the `Code scanning dispositions` workflow to dismiss the
   listed alerts on `main`. It prints its plan unless `apply` is on, and it
   never runs by itself. One alert more than the count leaves all of that path
   and rule open.

### Consequences

- A new alert shows up as a warning in the change that brings it in, and stays
  open in the Security tab until someone fixes it or records a reason.
- No path or rule is excluded from the scans, and nothing blocks that did not
  block before.
- A change to a listed file may need a new count.

## Amendment 4 (2026-12-27): merging a list approves its dismissals

Status: Proposed. The owner accepts it by merging the pull request that adds it.

### Context

The dispositions workflow runs only from `main`, so it cannot clear alerts that
block a release to `main`. That left dismissing them by hand, one at a time.

### Decision

1. `docs/engineering/code-scanning-approvals.toml` names a pull request and the
   paths and rules whose alerts the owner approves for dismissal.
2. Merging a change to that file into `dev-daily` starts the same workflow. It
   dismisses only those alerts, with the reasons and comments already recorded
   in the dispositions file. This replaces "it never runs by itself" in
   Amendment 3 for this one case: the merge is the owner's start.
3. An approved alert without a disposition, one that the scan does not show, or
   one beyond its recorded count stops the run before anything is dismissed.

### Consequences

- An approval is a merged, signed commit that shows who approved what.
- A merge made for another reason changes nothing, unless it changes this file.
- Agents may prepare the file. They do not merge it.

### Correction (2026-12-31)

Item 1 said "names a pull request". That could not work for a release: under
Amendment 2 the Security workflow skips pull requests into `fitment` and `main`,
so their merge refs hold no alerts. The run for pull request 295 found none of
its alerts and changed nothing. The file now names a branch that is scanned on
every push: `main`, `fitment` or `dev-daily`. An approved alert that is already
dismissed counts as done, so a run that stopped partway can be repeated.

The run after that correction also found nothing. GitHub had failed to process
the JavaScript results of `main` ("Unknown Error" on the analysis), while the
job that uploaded them passed. The file now names `fitment`, which holds the
alerts. A pull request that changes the file first shows, with read access
only, what its merge will dismiss. When an alert is missing, the run also names
the scanned branches that do show it.

## Amendment 5 (2026-12-31): a push to fitment scans every language

Status: Proposed. The owner accepts it by merging the pull request that adds it.

### Context

The checks follow the languages that a change touches. The last push to
`fitment` before release 295 touched only Python and workflow files, so CodeQL
skipped the other languages on that commit. GitHub then reported "6
configurations not found" with a neutral result, and the release check read it
as passing.

### Decision

A push to `fitment` runs CodeQL for every language in the repository, whatever
it changed. Pull requests and pushes to `dev-daily` keep the changed languages
only. A manual run of the workflow already scans every language.

### Consequences

- Each release candidate has a complete scan on its own commit.
- A push to `fitment` waits for the slowest language, about half an hour.
