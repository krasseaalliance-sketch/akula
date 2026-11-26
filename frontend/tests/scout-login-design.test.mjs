import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const page = readFileSync(join(root, "app", "login", "page.tsx"), "utf8");

assert.match(page, /isScout \? "constructive-login" : "lead-hunter-auth"/);
assert.match(page, /className="constructive-auth-logo"/);
assert.match(page, /<Link href=\{registerPath\}>Регистрация<\/Link>/);
assert.match(page, /<Link href="\/forgot-password">Забыли пароль\?<\/Link>/);
assert.doesNotMatch(page, /<Link[^>]+href=\{appPath\(/);
console.log("Scout login reuses Constructive design and resolves links under the app base path");
