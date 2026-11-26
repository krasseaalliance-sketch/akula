import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const frontendRoot = join(dirname(fileURLToPath(import.meta.url)), "..");
const loginPage = readFileSync(join(frontendRoot, "app", "login", "page.tsx"), "utf8");
const logoPath = "/brand/scout-master-1254.png";

test("Scout login references an existing public logo asset", () => {
  assert.ok(loginPage.includes(logoPath));
  assert.ok(existsSync(join(frontendRoot, "public", logoPath.slice(1))));
});
