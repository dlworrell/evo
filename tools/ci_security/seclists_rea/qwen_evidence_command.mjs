#!/usr/bin/env node
// SecLists hostile-input check: the Qwen client verifier's Evidence read
// command (rea/scripts/verify/clients/evidence-read-command.mjs; CodeQL
// js/bad-code-sanitization on verify-qwen-client.mjs).
//
// The Evidence path comes from the client's own output. Every SecLists
// command-injection, metacharacter and naughty string that can be a file name
// is used as one; the generated command, run by /bin/sh, must read exactly
// that file, print its facts, and run nothing else (no file appears in the
// working directory). Hostile names for the node executable test the shell
// quoting of execPath the same way.
import { spawnSync } from "node:child_process";
import {
  mkdirSync,
  mkdtempSync,
  readdirSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { finish, readList, repositoryRoot, sample } from "./corpus.mjs";

const { evidenceReadCommand } = await import(
  pathToFileURL(
    join(repositoryRoot, "rea/scripts/verify/clients/evidence-read-command.mjs"),
  ).href
);

const work = mkdtempSync(join(tmpdir(), "evo-seclists-qwen-"));
process.on("exit", () => rmSync(work, { recursive: true, force: true }));
const evidenceDirectory = join(work, "evidence");
const cwd = join(work, "cwd");
const binaries = join(work, "bin");
mkdirSync(evidenceDirectory);
mkdirSync(cwd);
mkdirSync(binaries);

const usableName = (name) =>
  name !== "" &&
  name !== "." &&
  name !== ".." &&
  !name.includes("/") &&
  !name.includes("\0") &&
  Buffer.byteLength(name) <= 200;

const payloads = [
  ...new Set(
    [
      ...sample(readList("command-injection"), 600, "qwen"),
      ...readList("metacharacters"),
      ...readList("naughty-strings"),
    ].filter(usableName),
  ),
];

const findings = [];
let cases = 0;
const expected = (index) =>
  JSON.stringify({ REA_CLIENT_FIXTURE: true, evidence_id: `ev-${String(index)}`, graph_nodes: 2 });

function run(command, index, label) {
  cases += 1;
  const result = spawnSync("/bin/sh", ["-c", command], {
    cwd,
    encoding: "utf8",
    timeout: 20_000,
  });
  const created = readdirSync(cwd);
  if (created.length > 0) {
    findings.push(`${label}: the command created ${JSON.stringify(created)}`);
    for (const name of created) rmSync(join(cwd, name), { recursive: true, force: true });
  }
  if (result.status !== 0 || result.stdout.trim() !== expected(index))
    findings.push(
      `${label}: exit ${String(result.status ?? result.signal)} stdout ${JSON.stringify(result.stdout.slice(0, 120))} stderr ${JSON.stringify(result.stderr.slice(0, 160))}`,
    );
}

payloads.forEach((payload, index) => {
  const path = join(evidenceDirectory, `${String(index)}-${payload}`);
  try {
    writeFileSync(
      path,
      JSON.stringify({
        evidence_id: `ev-${String(index)}`,
        normalized_result: { graph: { nodes: [1, 2] }, marker: "REA_CLIENT_FIXTURE" },
      }),
    );
  } catch {
    return; // the file system refuses this name
  }
  run(evidenceReadCommand(path), index, `path ${JSON.stringify(payload)}`);
});

// Hostile names for the node executable itself (single-quoted on POSIX).
const evidence = join(evidenceDirectory, "plain.json");
writeFileSync(
  evidence,
  JSON.stringify({
    evidence_id: "ev-0",
    normalized_result: { graph: { nodes: [1, 2] }, marker: "REA_CLIENT_FIXTURE" },
  }),
);
for (const [index, payload] of sample(payloads, 80, "exec").entries()) {
  const link = join(binaries, `${String(index)}-${payload}`);
  try {
    symlinkSync(process.execPath, link);
  } catch {
    continue;
  }
  run(
    evidenceReadCommand(evidence, { execPath: link, platform: "linux" }),
    0,
    `execPath ${JSON.stringify(payload)}`,
  );
}
finish("rea Qwen Evidence read command", cases, findings);
