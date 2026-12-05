#!/usr/bin/env node
// SecLists hostile-input check: the Ghidra bridge's bounded regex search
// (rea/bridge/ghidra/ReaGhidraBridge.java, regexMatcher and BoundedRegexInput).
//
// Every case must end as a match, a no-match, invalid_regex_pattern,
// regex_stack_exhausted or regex_search_timed_out, within the time limit plus
// a small allowance; it must never crash or hang, and a match that finishes
// must equal plain java.util.regex matching. The shipped 10-second limit is
// checked on the classic catastrophic cases; the corpus runs with a 250 ms
// limit (a system property spliced in for this check only) so it finishes.
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import {
  expandRepeat,
  finish,
  indeterminate,
  readList,
  repositoryRoot,
  sample,
} from "./corpus.mjs";

const bridge = readFileSync(
  join(repositoryRoot, "rea/bridge/ghidra/ReaGhidraBridge.java"),
  "utf8",
);
const between = (start, end) => {
  const from = bridge.indexOf(start);
  const to = bridge.indexOf(end, from);
  if (from < 0 || to < 0) indeterminate(`bridge source has no ${start.trim()}`);
  return bridge.slice(from, to + end.length);
};
const SHIPPED_LIMIT = "REGEX_MATCH_TIME_LIMIT_NANOS = 10_000_000_000L;";
const matcherSource = between(
  "    private static ValueMatcher regexMatcher(",
  "    // END BoundedRegexInput",
);
if (!matcherSource.includes(SHIPPED_LIMIT))
  indeterminate("the bridge's regex time limit is no longer 10 seconds");
const snippets = [
  matcherSource.replace(
    SHIPPED_LIMIT,
    'REGEX_MATCH_TIME_LIMIT_NANOS = Long.getLong("rea.regexLimitNanos", 10_000_000_000L);',
  ),
  between("    private static RequestFailure regexStackExhausted(", "\n    }\n"),
].join("\n");

const work = mkdtempSync(join(tmpdir(), "evo-seclists-regex-"));
process.on("exit", () => rmSync(work, { recursive: true, force: true }));
writeFileSync(
  join(work, "RegexProbe.java"),
  readFileSync(new URL("./RegexProbe.java", import.meta.url), "utf8").replace(
    "/*BRIDGE_SNIPPETS*/",
    snippets,
  ),
);
const compiled = spawnSync("javac", ["-d", work, join(work, "RegexProbe.java")], {
  encoding: "utf8",
});
if (compiled.status !== 0)
  indeterminate(`javac failed: ${compiled.stderr ?? compiled.error}`);

const ALLOWED = new Set([
  "match",
  "no-match",
  "invalid_regex_pattern",
  "regex_stack_exhausted",
  "regex_search_timed_out",
]);

function probe(cases, limitNanos, slackMs) {
  const valueIndex = new Map();
  for (const [, value] of cases)
    if (!valueIndex.has(value)) valueIndex.set(value, valueIndex.size);
  const input = [
    String(valueIndex.size),
    ...[...valueIndex.keys()].map((value) => Buffer.from(value).toString("base64")),
    ...cases.map(
      ([pattern, value]) =>
        `${Buffer.from(pattern).toString("base64")}\t${String(valueIndex.get(value))}`,
    ),
  ].join("\n");
  const run = spawnSync(
    "java",
    [
      "-Xss1m",
      ...(limitNanos === undefined ? [] : [`-Drea.regexLimitNanos=${String(limitNanos)}`]),
      "-cp",
      work,
      "RegexProbe",
    ],
    {
      input: `${input}\n`,
      encoding: "utf8",
      maxBuffer: 1 << 28,
      timeout: 30 * 60 * 1000,
    },
  );
  const findings = [];
  if (run.status !== 0)
    findings.push(
      `probe process ended with ${String(run.status ?? run.signal)} (${String(run.error ?? "")}): ${run.stderr.split("\n").filter((l) => !l.startsWith("Picked up")).join(" ").slice(0, 400)}`,
    );
  const limitMs = (limitNanos ?? 10_000_000_000) / 1e6;
  const lines = run.stdout.split("\n").filter((line) => line !== "");
  if (lines.length !== cases.length)
    findings.push(`probe answered ${String(lines.length)} of ${String(cases.length)} cases`);
  const outcomes = new Map();
  for (const line of lines) {
    const [index, outcome, elapsed, detail] = line.split("\t");
    const [pattern, value] = cases[Number(index)];
    outcomes.set(outcome, (outcomes.get(outcome) ?? 0) + 1);
    const where = `pattern ${JSON.stringify(pattern.slice(0, 80))} value ${JSON.stringify(value.slice(0, 40))}${value.length > 40 ? `... (${String(value.length)} chars)` : ""}`;
    if (!ALLOWED.has(outcome) || detail !== undefined)
      findings.push(`${outcome}${detail === undefined ? "" : ` (${detail})`}: ${where}`);
    else if (Number(elapsed) > limitMs + slackMs)
      findings.push(`took ${elapsed} ms (limit ${String(limitMs)} ms): ${where}`);
  }
  return { findings, outcomes };
}

// Catastrophic patterns: the owner's three classics plus ones that stay
// super-linear on JDK 9+ (which memoizes simple nested quantifiers).
const catastrophic = [
  "(a+)+$",
  "(a|aa)+$",
  "(.*a){20}",
  "(.*a){12}x",
  "(.*.*)*b",
  "^(\\w+\\s?)*$",
  "(x+x+)+y",
];
const longValues = [
  `${"a".repeat(19)}${"b".repeat(2000)}`,
  `${"a".repeat(64)}!`,
  `${"a".repeat(2048)}!`,
  `${"a ".repeat(64)}!`,
  `${"x".repeat(64)}`,
];

const metacharacters = readList("metacharacters");
const naughty = readList("naughty-strings");
const overflow = readList("overflow-strings").map(expandRepeat);
const special = readList("special-chars");
const formats = readList("format-strings");
const unicode = sample(readList("unicode"), 2000, "unicode");
const patterns = [
  ...metacharacters,
  ...naughty,
  ...special,
  ...formats,
  ...unicode,
  ...overflow.filter((value) => value.length <= 4096),
];
// Values a search meets in Ghidra: names and strings, hostile ones included.
const values = [
  "",
  "main",
  "FUN_00401000",
  ...sample(naughty, 12, "values"),
  ...sample(metacharacters, 6, "values"),
  ...overflow.filter((value) => value.length >= 65_530),
  ...longValues,
];

const cases = [];
for (const pattern of patterns) for (const value of values) cases.push([pattern, value]);
// Corpus values against the catastrophic patterns, plain and padded so the
// backtracking engine has work to do.
for (const value of [...naughty, ...metacharacters, ...overflow])
  for (const pattern of catastrophic)
    cases.push([pattern, value], [pattern, `${"a".repeat(40)}${value}`]);
// Corpus payloads as alternation branches inside a nested quantifier.
for (const payload of sample([...metacharacters, ...naughty], 200, "nested"))
  cases.push([`(?:a|${payload})*+(a+)+$`, `${"a".repeat(64)}!`], [`((?:${payload})|a)*(.*a){12}x`, "a".repeat(64)]);

const corpus = probe(cases, 250_000_000, 2_000);
// The shipped limit, on the classic catastrophic cases against long non-matching input.
const shipped = probe(
  [
    ["(.*a){12}x", "a".repeat(64)],
    ["(.*a){20}", `${"a".repeat(19)}${"b".repeat(5000)}`],
    ["(a|aa)+$", `${"a".repeat(100_000)}!`],
    ["(a+)+$", `${"a".repeat(100_000)}!`],
  ],
  undefined,
  3_000,
);
console.log(`corpus outcomes: ${JSON.stringify(Object.fromEntries(corpus.outcomes))}`);
console.log(`shipped-limit outcomes: ${JSON.stringify(Object.fromEntries(shipped.outcomes))}`);
const findings = [...corpus.findings, ...shipped.findings];
if ((corpus.outcomes.get("regex_search_timed_out") ?? 0) === 0)
  findings.push("no corpus case reached the time limit; the check exercised nothing");
if ((shipped.outcomes.get("regex_search_timed_out") ?? 0) < 3)
  findings.push("the shipped 10-second limit did not stop the catastrophic cases");
finish("rea Ghidra regex time limit", cases.length + 4, findings);
