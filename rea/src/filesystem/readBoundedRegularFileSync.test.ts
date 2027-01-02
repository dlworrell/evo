import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { createTestTempDirectory } from "../../tests/fixtures/temporaryDirectory.js";
import { readBoundedRegularFileSync } from "./readBoundedRegularFileSync.js";

describe("bounded synchronous regular-file reads", () => {
  it("reads a regular file at the limit and refuses a larger one", async () => {
    const directory = await createTestTempDirectory("rea-bounded-sync-");
    const path = join(directory, "manifest");
    await writeFile(path, "1234");
    expect(readBoundedRegularFileSync(path, 4)).toEqual(Buffer.from("1234"));
    expect(readBoundedRegularFileSync(path, 3)).toBeUndefined();
  });

  it("allows an empty regular file", async () => {
    const directory = await createTestTempDirectory("rea-bounded-sync-empty-");
    const path = join(directory, "manifest");
    await writeFile(path, "");
    expect(readBoundedRegularFileSync(path, 0)).toEqual(Buffer.alloc(0));
  });

  it("refuses non-regular inputs and preserves missing-file errors", async () => {
    const directory = await createTestTempDirectory("rea-bounded-sync-type-");
    const path = join(directory, "folder");
    await mkdir(path);
    expect(readBoundedRegularFileSync(path, 4)).toBeUndefined();
    expect(() =>
      readBoundedRegularFileSync(join(directory, "missing"), 4),
    ).toThrow();
  });

  it("rejects invalid byte limits before opening a file", () => {
    expect(() => readBoundedRegularFileSync("unused", -1)).toThrow(RangeError);
  });
});
