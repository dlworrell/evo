/** Shell command that reads a saved REA Evidence file and prints the fixture facts. */
export function evidenceReadCommand(
  artifactPath: string,
  options?: { readonly execPath?: string; readonly platform?: string },
): string;
