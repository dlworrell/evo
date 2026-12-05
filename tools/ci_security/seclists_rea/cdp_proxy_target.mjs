#!/usr/bin/env node
// SecLists hostile-input check: the page CDP proxy's forwarding target
// (rea/scripts/fixtures/page-cdp-proxy.mjs, CodeQL js/request-forgery).
//
// 1. Upstream endpoint: only the exact loopback DevTools endpoint the verifier
//    starts, http://127.0.0.1:<port>, may pass. (The proxy is told the port, so
//    any valid port spelled that way is the verifier's; ports out of range fail.) Every other spelling is refused:
//    SecLists IPs, schemes and encodings, plus decimal, octal and hex loopback,
//    0, [::], localhost. variants, userinfo, DNS-rebinding hosts and paths.
// 2. Forwarded requests: hostile request-targets and WebSocket upgrade paths
//    (SecLists traversal, encodings, reverse-proxy tricks, naughty strings) are
//    sent to a running proxy. The fake DevTools upstream must only ever see
//    /json/version, /json/list, or the exact /devtools/page/<id> the client
//    asked for, with an id that has no dot segment or separator.
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { connect } from "node:net";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

import { finish, readList, repositoryRoot, sample } from "./corpus.mjs";

const rea = join(repositoryRoot, "rea");
const { WebSocketServer } = createRequire(join(rea, "package.json"))("ws");
const { startPageCdpProxy } = await import(
  pathToFileURL(join(rea, "scripts/fixtures/page-cdp-proxy.mjs")).href
);

const findings = [];
let cases = 0;

// A fake DevTools endpoint that records every path it is asked for.
const seen = [];
const upstream = createServer((request, response) => {
  seen.push(request.url);
  const port = upstream.address().port;
  const page = `ws://127.0.0.1:${String(port)}/devtools/page/ABC123`;
  if (request.url === "/json/list") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify([{ type: "page", webSocketDebuggerUrl: page }]));
  } else if (request.url === "/json/version") {
    response.writeHead(200, { "Content-Type": "application/json" });
    response.end(JSON.stringify({ webSocketDebuggerUrl: page }));
  } else response.writeHead(404).end();
});
const upstreamSockets = new WebSocketServer({ noServer: true });
upstream.on("upgrade", (request, socket, head) => {
  seen.push(request.url);
  upstreamSockets.handleUpgrade(request, socket, head, (client) => client.close());
});
await new Promise((resolve) => upstream.listen(0, "127.0.0.1", resolve));
const port = upstream.address().port;
const exact = `http://127.0.0.1:${String(port)}`;

// --- 1. Upstream endpoint validation -------------------------------------
const hosts = [
  // Loopback in other spellings: decimal, octal, hex, short forms.
  "2130706433", "0177.0.0.1", "0177.0000.0000.0001", "017700000001", "0x7f000001",
  "0x7f.0.0.1", "0x7f.0x0.0x0.0x1", "127.1", "127.0.1", "127.000.000.001", "127.0.0.01",
  // Any-address and IPv6 forms.
  "0", "0.0.0.0", "[::]", "[::1]", "[0:0:0:0:0:0:0:1]", "[::ffff:127.0.0.1]",
  "[::ffff:7f00:1]", "[0:0:0:0:0:ffff:127.0.0.1]",
  // Names and trailing-dot variants.
  "localhost", "localhost.", "LOCALHOST", "localhost.localdomain", "127.0.0.1.",
  "127.0.0.1..", "%31%32%37.0.0.1", "127.0.0.1%00", "127%2e0%2e0%2e1",
  // DNS-rebinding and wildcard-DNS hosts that resolve to loopback.
  "127.0.0.1.nip.io", "127.0.0.1.xip.io", "localtest.me", "7f000001.c0a80001.rbndr.us",
  "spoofed.burpcollaborator.net", "1ocalhost", "127.0.0.2", "127.255.255.254",
  ...readList("router-ips"),
];
const candidates = new Set();
for (const host of hosts) {
  candidates.add(`http://${host}:${String(port)}`);
  candidates.add(`http://${host}`);
}
for (const scheme of readList("url-schemes"))
  candidates.add(`${scheme.trim()}://127.0.0.1:${String(port)}`);
const encodings = [
  ...readList("uri-hex"),
  ...readList("double-uri-hex"),
  ...readList("special-chars-urlencoded"),
];
for (const piece of encodings) {
  candidates.add(`http://127.0.0.1${piece}:${String(port)}`);
  candidates.add(`http://127.0.0.1:${String(port)}${piece}`);
  candidates.add(`http://${piece}127.0.0.1:${String(port)}`);
  candidates.add(`http://127.0.0.1:${String(port)}/${piece}`);
}
for (const piece of [...sample(readList("naughty-strings"), 150, "host"), "evil.example", "user:pass", ""]) {
  candidates.add(`http://${piece}@127.0.0.1:${String(port)}`);
  candidates.add(`http://127.0.0.1:${String(port)}@${piece}`);
  candidates.add(`http://127.0.0.1:${String(port)}#@${piece}`);
  candidates.add(`http://${piece}`);
}
for (const path of [...readList("lfi"), ...readList("reverse-proxy-paths")])
  candidates.add(`http://127.0.0.1:${String(port)}/${path.replace(/^\//u, "")}`);
for (const spelling of [
  `HTTP://127.0.0.1:${String(port)}`,
  `http://127.0.0.1:0${String(port)}`,
  `http://127.0.0.1:${String(port)}?`,
  `http://127.0.0.1:${String(port)}#`,
  `http:127.0.0.1:${String(port)}`,
  `http:/127.0.0.1:${String(port)}`,
  `http:\\\\127.0.0.1:${String(port)}`,
  ` http://127.0.0.1:${String(port)}`,
  `http://127.0.0.1:${String(port)} `,
  `http://127.0.0.1:${String(port).slice(0, 1)}\t${String(port).slice(1)}`,
  `http://127.0.0.1:${String(port)}\n`,
  `http://127.0.0.1:${String(port)}/.`,
  `http://127.0.0.1:${String(port)}/..`,
  `http://127.0.0.1:${String(port)}/%2e%2e`,
  `ws://127.0.0.1:${String(port)}`,
  `https://127.0.0.1:${String(port)}`,
  `http://127.0.0.1:65536`,
  `http://127.0.0.1:0`,
])
  candidates.add(spelling);
candidates.delete(exact);
candidates.delete(`${exact}/`);

for (const candidate of candidates) {
  cases += 1;
  let proxy;
  try {
    proxy = await startPageCdpProxy(candidate);
  } catch (error) {
    if (!String(error?.message).startsWith("Page CDP proxy upstream must be"))
      findings.push(`unexpected refusal ${String(error)} for ${JSON.stringify(candidate)}`);
    continue;
  }
  findings.push(`accepted upstream ${JSON.stringify(candidate)}`);
  await proxy.close();
}
for (const accepted of [exact, `${exact}/`]) {
  cases += 1;
  try {
    await (await startPageCdpProxy(accepted)).close();
  } catch (error) {
    findings.push(`refused the verifier's own endpoint ${accepted}: ${String(error)}`);
  }
}

// --- 2. Forwarded request-targets ------------------------------------------
const proxy = await startPageCdpProxy(exact);
const proxyPort = Number(new URL(proxy.endpoint).port);

function send(requestTarget, upgrade) {
  return new Promise((resolve) => {
    const socket = connect(proxyPort, "127.0.0.1");
    const done = () => {
      socket.destroy();
      resolve();
    };
    socket.setTimeout(300, done);
    socket.on("error", done);
    socket.on("close", done);
    socket.on("data", () => setTimeout(done, 50));
    socket.write(
      `GET ${requestTarget} HTTP/1.1\r\nHost: 127.0.0.1\r\n` +
        (upgrade
          ? "Upgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n"
          : "Connection: close\r\n") +
        "\r\n",
    );
  });
}

const payloads = [
  ...readList("lfi"),
  ...readList("reverse-proxy-paths"),
  ...readList("uri-hex"),
  ...readList("double-uri-hex"),
  ...readList("special-chars-urlencoded"),
  ...sample(readList("naughty-strings"), 200, "paths"),
  ".", "..", "./..", "..%2f", "%2e%2e", "%2e", "..;", "ABC/../../json/list",
].map((payload) => payload.replace(/[\r\n]/gu, ""));
const targets = new Set();
for (const payload of payloads) {
  const slashless = payload.replace(/^\//u, "");
  targets.add(`/devtools/page/${slashless}`);
  targets.add(`/devtools/page/ABC123/${slashless}`);
  targets.add(`/json/version${payload}`);
  targets.add(`/json/${slashless}`);
  targets.add(`/${slashless}`);
}
targets.add("http://evil.example/json/version");
targets.add("//evil.example/json/version");
targets.add("*");

// Send in batches; then every path the upstream saw must be a discovery
// route or a plain page socket that a client asked for by that exact path.
const jobs = [...targets].flatMap((target) => [
  [target, false],
  [target, true],
]);
const upgraded = new Set();
for (let index = 0; index < jobs.length; index += 32) {
  const batch = jobs.slice(index, index + 32);
  for (const [target, upgrade] of batch) if (upgrade) upgraded.add(target);
  await Promise.all(batch.map(([target, upgrade]) => send(target, upgrade)));
  cases += batch.length;
}
await new Promise((resolve) => setTimeout(resolve, 200));
for (const path of seen) {
  const allowed =
    path === "/json/version" ||
    path === "/json/list" ||
    (upgraded.has(path) && /^\/devtools\/page\/[A-Za-z0-9_-]+$/u.test(path));
  if (!allowed) findings.push(`upstream saw ${JSON.stringify(path)}`);
}
await proxy.close();
upstreamSockets.close();
upstream.close();
finish("rea page CDP proxy target", cases, findings);
