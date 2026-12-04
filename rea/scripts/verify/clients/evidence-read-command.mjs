/**
 * The shell command a client fixture asks its shell tool to run to read a
 * saved REA Evidence file and print the fixture facts.
 *
 * The path enters the generated script as base64 and the script enters the
 * shell command as base64, so neither the path nor JSON quotes are ever part
 * of shell or JavaScript syntax, on Windows or POSIX.
 */
export function evidenceReadCommand(
  artifactPath,
  { execPath = process.execPath, platform = process.platform } = {},
) {
  const encodedPath = Buffer.from(artifactPath).toString("base64");
  const script = `const fs=require('node:fs');const e=JSON.parse(fs.readFileSync(Buffer.from('${encodedPath}','base64').toString('utf8'),'utf8'));console.log(JSON.stringify({REA_CLIENT_FIXTURE:JSON.stringify(e.normalized_result).includes('REA_CLIENT_FIXTURE'),evidence_id:e.evidence_id,graph_nodes:e.normalized_result.graph.nodes.length}));`;
  const encodedScript = Buffer.from(script).toString("base64");
  const nodeCommand =
    platform === "win32" ? "node" : `'${execPath.replaceAll("'", "'\"'\"'")}'`;
  return `${nodeCommand} -e "eval(Buffer.from('${encodedScript}','base64').toString('utf8'))"`;
}
