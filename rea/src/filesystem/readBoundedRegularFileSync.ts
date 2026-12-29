import { closeSync, constants, fstatSync, openSync, readSync } from "node:fs";

/**
 * Read a small regular file through one descriptor. Follow selected symlinks
 * as normal discovery does, but check type and extent after opening. Return
 * undefined for an inadmissible file; propagate missing, read or change errors.
 */
export const readBoundedRegularFileSync = (
  path: string,
  maximumBytes: number,
): Buffer | undefined => {
  if (!Number.isSafeInteger(maximumBytes) || maximumBytes < 0)
    throw new RangeError(
      "Maximum file bytes must be a nonnegative safe integer",
    );
  let fd: number;
  try {
    fd = openSync(
      path,
      constants.O_RDONLY |
        (constants.O_NONBLOCK ?? 0) |
        (constants.O_NOCTTY ?? 0),
    );
  } catch (cause) {
    if (cause instanceof Error && "code" in cause && cause.code === "EISDIR")
      return undefined;
    throw cause;
  }
  try {
    const before = fstatSync(fd, { bigint: true });
    if (!before.isFile() || before.size > BigInt(maximumBytes))
      return undefined;
    const bytes = Buffer.alloc(Number(before.size));
    let offset = 0;
    while (offset < bytes.length) {
      const read = readSync(fd, bytes, offset, bytes.length - offset, offset);
      if (read === 0) throw new Error("Selected file changed while being read");
      offset += read;
    }
    // Even a file that grew after admission is never read beyond the bound
    // plus this one-byte extent probe.
    if (readSync(fd, Buffer.alloc(1), 0, 1, offset) !== 0)
      throw new Error("Selected file changed while being read");
    const after = fstatSync(fd, { bigint: true });
    if (
      before.size !== after.size ||
      before.mtimeNs !== after.mtimeNs ||
      before.ctimeNs !== after.ctimeNs
    )
      throw new Error("Selected file changed while being read");
    return bytes;
  } finally {
    closeSync(fd);
  }
};
