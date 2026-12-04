// Read the pinned SecLists corpus for EVO's report-only hostile-input checks
// (AES-SEC-003, AEMS-ADR-003). Each list is verified against its SHA-256 in
// tools/ci_security/seclists.json before use. A missing or mismatched corpus
// is indeterminate (exit 2), never a pass.
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const PASS = 0;
export const VIOLATION = 1;
export const INDETERMINATE = 2;

const here = dirname(fileURLToPath(import.meta.url));
export const repositoryRoot = resolve(here, "../../..");
const manifest = JSON.parse(
  readFileSync(join(here, "..", "seclists.json"), "utf8"),
);

export const corpusDirectory =
  process.env.SECLISTS_DIR ??
  join(repositoryRoot, ".cache", "seclists", manifest.source.commit);

/** The manifest entries a check read, for its report. */
export const used = new Map();

/** Lines of a pinned list (blank lines dropped; `#` lines kept as payloads). */
export function readList(use) {
  const entry = manifest.lists.find((item) => item.use === use);
  if (entry === undefined) indeterminate(`no SecLists list is pinned for ${use}`);
  let data;
  try {
    data = readFileSync(join(corpusDirectory, entry.path));
  } catch {
    indeterminate(
      `${entry.path} is not fetched; run python3 tools/ci_security/seclists.py fetch`,
    );
  }
  if (createHash("sha256").update(data).digest("hex") !== entry.sha256)
    indeterminate(`${entry.path} does not match its pinned SHA-256`);
  used.set(entry.path, entry.sha256);
  return data
    .toString("utf8")
    .split(/\r?\n/u)
    .filter((line) => line.trim() !== "");
}

/** Expand SkullSecurity's `"A" x 65536` notation into the string it names. */
export function expandRepeat(line) {
  const match = /^"(.*)" x (\d+)$/u.exec(line);
  if (match === null) return line;
  return match[1].repeat(Math.min(Number(match[2]), 1_000_000));
}

/** A deterministic sample, so a failure reproduces with the same payloads. */
export function sample(items, limit, seed) {
  if (items.length <= limit) return [...items];
  let state = [...seed].reduce((value, character) => (value * 31 + character.charCodeAt(0)) >>> 0, 7);
  const pool = [...items];
  const chosen = [];
  while (chosen.length < limit) {
    state = (Math.imul(state, 1_664_525) + 1_013_904_223) >>> 0;
    chosen.push(pool.splice(state % pool.length, 1)[0]);
  }
  return chosen;
}

export function indeterminate(message) {
  console.error(`indeterminate: ${message}`);
  process.exit(INDETERMINATE);
}

/** Print the outcome and the lists read, then exit with its status. */
export function finish(label, cases, findings) {
  console.log(`${label}: ${String(cases)} cases`);
  for (const [path, digest] of used) console.log(`  SecLists ${path} sha256=${digest}`);
  if (findings.length === 0) {
    console.log(`pass: ${label}`);
    process.exit(PASS);
  }
  const limit = Number(process.env.SECLISTS_REPORT_LIMIT ?? 50);
  for (const finding of findings.slice(0, limit)) console.log(`violation: ${finding}`);
  if (findings.length > limit)
    console.log(`... ${String(findings.length - limit)} more (SECLISTS_REPORT_LIMIT)`);
  process.exit(VIOLATION);
}
