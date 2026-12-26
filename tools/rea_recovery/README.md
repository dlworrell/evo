# REA recovery companion (EVO-004)

## EVO/REA fused build runner and encrypted source vault (ADR-0048, accepted)

`evo_rea_build.py` builds the fused product into one destination. EVO is built from this checkout with its documented CMake build. REA is built from EVO's own `rea/` scope (ADR-0046 Amendment 1), recorded by `rea/UPSTREAM.json`; the build never changes REA's files. `--rea DIR` still accepts a separate REA git checkout, checked against `--pin` (default `9e22da8`).

```sh
python3 tools/rea_recovery/evo_rea_build.py discover --dest /opt/evo-rea                      # REA from rea/
python3 tools/rea_recovery/evo_rea_build.py build    --dest /opt/evo-rea            # prints the plan
python3 tools/rea_recovery/evo_rea_build.py build    --dest /opt/evo-rea --execute  # EVO cmake build/ctest/install, then REA npm ci/build, doctor
python3 tools/rea_recovery/evo_rea_build.py ui evo   --dest /opt/evo-rea [--execute] [evo args]
python3 tools/rea_recovery/evo_rea_build.py ui rea   --dest /opt/evo-rea [--execute] [mcp | <rea CLI args>]
python3 tools/rea_recovery/evo_rea_build.py pdf      report.md --out report.pdf [--print]
python3 tools/rea_recovery/evo_rea_build.py vault list
python3 tools/rea_recovery/evo_rea_build.py vault person add SSHID_USER sshid [--name NAME] [--yes]
python3 tools/rea_recovery/evo_rea_build.py vault person add SSHID_USER age age1... [--device iphone] [--yes]
python3 tools/rea_recovery/evo_rea_build.py vault person remove-key SSHID_USER --fingerprint FP
python3 tools/rea_recovery/evo_rea_build.py vault agent add AGENT_ID age1... --sponsor SSHID_USER [--yes]
python3 tools/rea_recovery/evo_rea_build.py vault grant  VAULT SSHID_USER [--role view|edit] [--expires YYYY-MM-DD]
python3 tools/rea_recovery/evo_rea_build.py vault revoke VAULT SSHID_USER
python3 tools/rea_recovery/evo_rea_build.py vault access SSHID_USER
python3 tools/rea_recovery/evo_rea_build.py vault seal   VAULT SOURCE_DIR --out VAULT_DIR
python3 tools/rea_recovery/evo_rea_build.py vault verify VAULT_DIR
python3 tools/rea_recovery/evo_rea_build.py vault open   VAULT_DIR --identity ~/.age/me.key --dest OPENED_DIR
```

- **`discover`** checks:
  - the platform;
  - the EVO checkout and version, a C compiler, CMake 3.20 or later, and Bubblewrap (the sandbox `evo analyze` uses);
  - Node.js against REA's `engines` range, and npm;
  - that `rea/UPSTREAM.json` is readable (or, for a separate `--rea` checkout, that it is at the pin with a clean tree);
  - that the destination is writable;
  - the PDF backends (pandoc, headless Chromium) and printers (`lp`, `lpr`);
  - whether a display is available for UI;
  - the vault tool, and which vaults someone can actually open.

  Missing EVO source, C compiler, CMake, Node.js, npm, REA source or destination blocks `build`.
- **`ui`** runs the installed `evo` CLI, REA's CLI, or REA's stdio MCP server, using the layout `build` records in `evo-rea.json`. The runner refuses `rea setup`, `rea update`, `rea uninstall`, `rea mcp add`, `rea mcp remove`, and `rea config` with `--set` or `--unset`, because they write agent configuration or user settings, or install.
- **Vaults, modelled on Termius.** `vaults.json` (schema `evo.rea-vaults.v2`) holds the named vaults: `personal-donovan`, `team` and the custom `evo-rea-sources`.
- **People, by sshid.** Each person is listed once under `people`, keyed by their sshid.io username, with their public keys. `vault person add USER sshid` fetches the key from sshid.io and shows its fingerprint. Confirm the fingerprint with the person, then rerun with `--yes`.
- **Grants, per vault.** `vault grant VAULT USER --role view|edit` gives one person access to one vault. **view** means they can open it; **edit** means they may also change members and re-seal, enforced by PR review. `vault access USER` shows exactly which vaults a person has.
- **Fine-grained by vault, not by key.** A key is not scoped to a vault. Each vault's files are encrypted only to the keys of the people granted that vault, so one person with one key opens exactly the vaults they are granted and no others. A key may belong to only one person.
- **Revoking.** `vault revoke VAULT USER` removes the grant (never the last editor). Re-seal the vault afterwards. Copies the person already had stay readable to them, so rotate anything secret in them.
- **SSH ID keys are encrypt-only.** Termius SSH ID passkeys can't be exported, so age can't open files with them. They are stored with `can_decrypt: false`, and `vault seal` refuses any vault that no member can open. Each person who must open a vault adds an `age1` key with `age-keygen -o ~/.age/me.key`, followed by `vault person add USER age age1...`; it applies to every vault they are granted. The owner keeps an offline recovery key in every vault.
- **Names are encrypted too.** `vault seal` stores files as numbered objects; the paths live only in the encrypted `manifest.age`. The public `vault-index.json` lists object hashes and member fingerprints, so `vault verify` needs no key. Seal into an empty directory.
- **One key per device.** Add each device's key with `--device` (for example `iphone`, `mac`, `recovery`); any of a person's keys opens their vaults. If a device is lost, `vault person remove-key USER --fingerprint FP` removes just that key and lists the vaults to re-seal. A person's last key can't be removed; revoke their grants instead.
- **Agents (ADR-0048 §6).** Agents cannot use SSH ID passkeys, because those need a person present. Each agent instead gets its own entry, with an id starting `agent-` (for example `agent-claude`), `kind: agent`, and a human `sponsor`.
  - **Adding an agent.** Run `vault agent add agent-claude age1... --sponsor dlworrell`. It shows the fingerprint and writes only with `--yes`. The key must be the agent's own `age1` key. Its private half lives only in that agent's secret store, never in a repository or Dropbox.
  - **Grants.** Adding an agent grants nothing. An agent may hold only **view**, only with `--expires` (at most 90 days ahead, inclusive of that day), and only on vaults where its sponsor is an editor. Granting again with a later date renews the grant.
  - **People can expire too.** `--expires` also works on a human's **view** grant, with no 90-day ceiling, and the grant lapses the same way: it is shown as expired and left out of the next seal. An **edit** grant can never expire, for agents or people; `--role edit --expires` is refused.
  - **Expiry.** Once a grant expires, `vault list` and `vault access` show it as expired, and the next `vault seal` leaves the agent out. Seals made before the expiry still open with the agent's key, so re-seal after expiry or revocation, as with any revoke.
  - **Hand-edited files.** `load_vaults` refuses agent edit grants, agent grants with no expiry, agent SSH keys, and agents with no sponsor or a sponsor who is not a human editor.
  - **Dropbox access is separate.** It follows the Dropbox account the agent's connector signs in as. Without a vault grant, that account sees only ciphertext.
- **Older files.** A v1 file (keys listed inside each vault) is upgraded to v2 when loaded and written back as v2 on the next change.


`companion_manifest.py` checks a **companion manifest v0.1** (EVO-004 §3) against the retained artifacts it references. This is the first implementation slice of [#132](https://github.com/dlworrell/evo/issues/132), stage E1. Its tests use synthetic fixtures only.

```sh
python3 tools/rea_recovery/companion_manifest.py MANIFEST.json --store STORE_DIR [--pin COMMIT]
```

The command exits with 0 when the manifest is accepted, 3 when it is refused, and 2 for unusable input.

## What it refuses

- **Evidence IDs.** Unknown or duplicate `evidence_id`s, or a native bundle that lists none.
- **References.** A missing, symlinked or altered artifact, or a locator that is absolute or contains `..` or a backslash.
- **Versions and fields.** An unsupported contract version, or unknown or missing top-level fields.
- **REA pin.** A REA commit other than the supported pin. The default is the EVO-004 pin `9e22da8`; `--pin` overrides it.
- **Native bundles.** A bundle that no longer has exactly REA's seven native arrays. Enrichment is refused.
- **Calibration.** Calibration marked unknown or not-applicable without a rationale, or with values attached.
- **Claims.** A passing claim with no evidence, or with evidence that isn't in the manifest. A synthetic manifest passing stage C1, A1, O1, P1 or H1.
- **Access.** A restricted artifact inside a public manifest, or a derivative that doesn't name its original.

## What it does not do

It never runs REA and never changes an artifact. An accepted manifest only matches the bytes it names; it is not compatibility, measurement, timing or safety evidence.

## Design choices (31 October 2026)

1. **Stay on the EVO-004 pin `9e22da8`.** The candidate `eb3b90b` changes only dependencies (vite, zod, fast-uri), and REA's evidence and bundle validator sources are byte-identical. But no retained test run shows REA behaves the same after those changes (TASK-38 finding F-001). The manifest records the pin it was built against, and `--pin` lets a later decision move to the candidate without changing code.
2. **Synthetic first record.** No instrument or capture has been chosen, and private captures may not enter public CI. Synthetic fixtures can prove the E1 refusal behaviour now. They are labelled synthetic and may pass only E1 and C2. C2 (negative and unknown cases) is exempt because EVO-004 expects labelled synthetic corruption, truncation and mismatch cases there. They are barred from C1, A1, O1, P1 and H1.
3. **The evidence store is just a directory.** Locators are paths relative to a store root given at run time. That keeps the validator independent of where originals live (local disk, an access-controlled share), so choosing the real store stays a separate decision.
4. **Strict, closed format.** Unknown top-level fields are refused so that equipment detail cannot leak into the native bundle or drift unreviewed. Groups whose fields EVO-004 leaves to later stages (`subject`, `interface`) are accepted as objects for now and tightened when C1 is implemented.

## Ingested REA under `rea/` (ADR-0046 Amendment 1)

`rea/` holds REA's working tree from upstream `morluto/rea`, maintained by EVO as
its own governed scope. `rea_upstream.py` records and checks it:

```sh
python3 tools/rea_recovery/rea_upstream.py record ../rea-upstream   # after copying a clean upstream tree into rea/
python3 tools/rea_recovery/rea_upstream.py record ../rea-upstream \
    --vendored third_party/wakaru=../wakaru                         # also record a vendored submodule
python3 tools/rea_recovery/rea_upstream.py engine ../pwndbg \
    --path third_party/pwndbg/pwndbg --release 2026.09.15 \
    --pin-source third_party/pwndbg/README.md --exclude docs/assets --copy  # an engine that is not a submodule
python3 tools/rea_recovery/rea_upstream.py check                    # rea/ against rea/UPSTREAM.json
```

- `record` writes `rea/UPSTREAM.json`: repository, commit, commit date, retrieval
  time, the tree's SHA-256, file count, license files, and the upstream git
  submodules that are not ingested (with their pinned commits).
- REA's git submodules are vendored under `rea/third_party/<name>` at the
  commits REA pins. Each has its own entry under `vendored_submodules` with its
  own digest. Git LFS files and symbolic links in them are not copied; the record
  lists them. `rea/third_party/.gitattributes` (EVO-owned) keeps their bytes
  exact.
- Engines REA integrates without a submodule (a caller-supplied tool or a
  package whose release REA pins in its own source) are vendored under
  `rea/third_party/<engine>/<project>` (owner decision 2026-12-03) and recorded
  with `engine` under `vendored_engines`. `--pin-source` names the REA file that
  pins the release; it must contain the checkout's full commit (and `--release`,
  if given). An engine's own git submodule is recorded the same way with
  `--pin-source gitlink:<parent path>`, checked against the gitlink the parent's
  entry lists under `submodules`. `--exclude GLOB` leaves out large binary assets;
  the entry lists the patterns, file count and bytes, and how to get them.
  Symbolic links are not copied; the entry keeps their targets so a build can
  recreate them in a scratch copy. `--copy` copies the files into place first,
  and never deletes; remove stale files yourself when refreshing. `record` keeps
  `vendored_engines` as they are.
- `check` passes when `rea/` matches the record, or when it differs and
  `rea/LOCAL-CHANGES.md` records at least one local change. An unrecorded edit
  fails.
- The digest leaves out EVO-owned paths: `UPSTREAM.json`, `LOCAL-CHANGES.md`,
  `ci/` (the scope's automation) and `docs/engineering/` (its AES-SEC-001
  evidence). `record` refuses an upstream tree with files there.
- CI: `.github/workflows/rea.yml` runs `rea/ci/check-upstream.sh` and
  `rea/ci/node-checks.sh` (`npm ci`, `check:ci:fast`, `test:fast`) only when
  `rea/` changes, on hosted runners with no secrets. The AES-SEC-001 governance
  workflow scans `rea/` as its own scope and the rest of EVO with `rea/`
  excluded.

## Upstream release watch (ADR-0046 Amendment 1)

The owner keeps `rea/` pinned to upstream's latest **stable** release.
`rea_release_watch.py` checks for one, and `.github/workflows/rea-release-watch.yml`
runs it every Monday (and on demand).

```sh
python3 tools/rea_recovery/rea_release_watch.py status --gitlinks          # pin vs latest stable tag, submodule moves
python3 tools/rea_recovery/rea_release_watch.py status --tag rea-agents-6.10.1
python3 tools/rea_recovery/rea_release_watch.py reingest --work /tmp/rr   # dry run: per-row report, writes nothing
python3 tools/rea_recovery/rea_release_watch.py reingest --tag rea-agents-6.10.1 --apply \
    --work /tmp/rr --report-md /tmp/rr/report.md                           # rewrite rea/ when nothing conflicts
```

- **Which tags count.** Upstream (morluto/rea) releases with release-please
  (`release-please-config.json`, `.github/workflows/release.yml`). A release's
  tag, `rea-agents-MAJOR.MINOR.PATCH`, is created on the qualified commit only
  after the npm package is published and verified. Only that exact form is
  stable. A SemVer pre-release (`rea-agents-7.1.0-rc.1`, which upstream's
  `release-npm-tag.mjs` would publish to npm `next`) or build metadata is not;
  `rea-release-attempt/<sha>`, `rea-0.2.x`, `experiment/*` and other refs are
  ignored. Versions are compared numerically (6.10.1 is newer than 6.9.0).
- **Decision.** `status` compares the latest stable tag with the commit in
  `rea/UPSTREAM.json` and the version in `rea/package.json`: `update` (newer
  version), `repin` (same version, but the pin is not the release tag), `ahead`
  (the pin's version is not released yet; nothing to do) or `none`. A new major
  version is flagged `MAJOR:` in the pull request or issue title. Upstream's
  `always-bump-minor` policy also allows breaking changes in a minor release, so
  read the changelog either way.
- **Submodules.** The vendored engines move with REA's gitlinks at the tag.
  `status --gitlinks` reads them with a blobless depth-1 fetch and lists each
  submodule as unchanged, changed (from, to), added or removed. A submodule
  listed under `submodules_not_ingested` stays out; any other submodule at the
  tag is vendored.
- **Re-ingest.** `reingest` follows the `record` procedure: upstream's tree at
  the tag plus each submodule at its gitlink, as plain files, without Git LFS
  objects or symbolic links; files in EVO-owned paths are refused. Every fetch
  is depth 1. It first checks that upstream at the old pin still matches
  `UPSTREAM.json`'s digests, since the local changes are measured against it.
- **Local changes.** A local change is any file where `rea/` differs from the
  recorded upstream tree. Each one is three-way merged (base: old upstream,
  ours: `rea/`, theirs: new upstream) and attributed to the `LOCAL-CHANGES.md`
  rows that list it. A row is **retired** when upstream now has exactly EVO's
  content (the row is removed), **applies** when upstream left the file alone or
  the merge is clean, **conflict** for overlapping edits, a file one side
  removed or both added, a binary file, or a lockfile that changed upstream,
  **kept** for a Divergences row (EVO keeps its state), and **stale** when it
  lists no path that differs. Lockfiles (`package-lock.json`, `pnpm-lock.yaml`,
  `Cargo.lock`, `uv.lock` and similar) are never text-merged: a clean textual
  merge of a lockfile can still be an inconsistent lock, so the pin must be
  re-resolved against the new lockfile and re-audited. A changed file that no
  row lists is **unrecorded** and blocks.
- **Workflow.** `watch` (read-only) decides. `reingest` (read-only, git and
  Python only) rebuilds `rea/`, runs `check-upstream.sh`, checks that the
  change fits one verified commit, and hashes a patch before any third-party
  code runs. `checks` (read-only, no secrets) checks out `dev-daily`, refuses
  the patch unless `rea/` is still the tree it was built on, applies it, and
  runs `rea/ci/node-checks.sh` (`npm ci`, `check:ci:fast`, `test:fast`, bridge
  tests) last, as a separate user without sudo, on its own copy of the tree.
  That code therefore cannot rewrite the runner's or the actions' files, and
  cannot reach the post steps that hold the Actions runtime token (and with it
  the cache; CodeQL `actions/cache-poisoning`). `publish` (contents write only) re-applies the hashed patch, makes one
  GitHub-verified commit on `automation/rea-release` with
  `.github/scripts/publish_signed_pr.py --pr-opener ring-0`, and checks the
  published tree is exactly the built one (else resets the branch). The
  catylist-ring-0 sweep then opens or keeps the one pull request into
  `dev-daily` (Catylist ADR-0012); the owner merges it (ADR-0016, ADR-0017).
  Any other outcome (conflict, too large, checks failed) opens or updates one
  issue (issues write only), marked `<!-- evo:rea-release-watch -->`, with
  the release, its changelog link, each row's status and reason, and the next
  steps.
- **Before the first publication** AEMS `config/ring0.json` needs an
  `automation_publishing` entry for `dlworrell/evo`:
  `{"branch": "automation/rea-release", "paths": ["rea/"], "authors":
  ["github-actions[bot]"], "base": "dev-daily"}`. ring-0 matches branch names
  exactly, so the branch is fixed rather than one per version. The schedule
  runs from the default branch, so the job starts once this workflow reaches
  `main`.
- **Size limit.** `createCommitOnBranch` sends every changed file base64 in
  one request and cannot set the executable bit, and ring-0 accepts exactly one
  commit. `payload-check` refuses a change over 40 MiB, a new executable file or
  a mode change; the outcome is then `too-large` and the issue points at the
  run's hashed patch artifact for a signed commit by hand. REA's releases are
  large (6.8.0 to 7.0.0 changes about 9,100 files and 113 MiB; 6.10.1 to 7.0.0
  about 5,600 files and 87 MiB), so expect the issue path for most releases
  until ADR-0012 allows a multi-commit or tree-based publication.

### Proposed record-format change: per-row patches

Attribution is per file, so rows that share a file share its result: the three
`package.json`/`package-lock.json` rows (cross-spawn, isomorphic-git, ws) are
retired or conflicted together, even when upstream took only one of them.
Two additions to `LOCAL-CHANGES.md` would make re-application exact:

1. **A patch per row.** Store each row's change as
   `rea/local-patches/<NNNN>-<slug>.patch` (EVO-owned, outside the digest),
   generated with `git diff <before>..<after> -- <paths>` when the row is
   added, with a `Patch` column naming it. The watch then applies rows in order
   with `git apply --3way`; `git apply --reverse --check` against the new
   upstream proves a row retired, per row rather than per file.
2. **A machine-readable pin for dependency rows.** A `Pins` column such as
   `cross-spawn>=7.1.2 (GHSA-ghv9-86vm-4v8m)` lets the watch retire a lockfile
   row when the new upstream lockfile already resolves every pin, and re-apply
   it as an `overrides` entry plus `npm install --package-lock-only` when not,
   instead of reporting every changed lockfile as a conflict.

## REA history in Dropbox (ADR-0046 Amendment 1)

`rea_history.py` keeps REA's full upstream git history in `Dropbox:/repo/Rea/`
as git bundles. The owner runs it on their own machine (decision of
2026-11-06). It uses the Python standard library and `git`.

```sh
python3 tools/rea_recovery/rea_history.py            # add any new upstream history
python3 tools/rea_recovery/rea_history.py --dry-run  # report only, write nothing
python3 tools/rea_recovery/rea_history.py --verify   # re-hash every bundle
```

- **Where things go.** Bundles and `MANIFEST.json` go to
  `~/Dropbox/repo/Rea` (`--dropbox` changes it). A bare mirror of upstream
  branches and tags is kept in `~/.cache/evo/rea-history.git` (`--cache`). The
  mirror stays outside Dropbox, because file sync corrupts a live `.git`.
- **First run.** Writes one full bundle, `rea-full-<date>-<sha>.bundle`, with
  every upstream branch and tag. The full history is several hundred MB, so the
  first run takes a while and needs that much free space twice: once for the
  mirror and once for the bundle.
- **Later runs.** Write `rea-incr-<date>-<from>-<to>.bundle` with only the new
  history. If upstream hasn't changed, nothing is written. If a branch only moved
  to history that is already bundled, the move is recorded in the manifest
  without a bundle.
- **Safety.** Each bundle passes `git bundle verify` before it is published.
  Files are written under a `.partial` name and renamed into place, so Dropbox
  never syncs half a file. An existing bundle is never overwritten. The manifest
  records each bundle's SHA-256, size, refs and prerequisites.
- **Restoring.** `git clone rea-full-….bundle rea`, then for each incremental
  bundle in manifest order:
  `git -C rea fetch ../rea-incr-….bundle 'refs/heads/*:refs/remotes/bundle/*'`.
