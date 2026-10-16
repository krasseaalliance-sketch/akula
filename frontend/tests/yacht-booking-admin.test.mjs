import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const page = readFileSync(join(root, "frontend", "app", "yacht-booking-admin", "page.tsx"), "utf8");
const styles = readFileSync(join(root, "frontend", "app", "yacht-booking-admin", "yacht-booking-admin.css"), "utf8");

test("yacht admin reads owner-scoped booking data and exposes transfer action", () => {
  assert.match(page, /yacht-booking\/admin\/requests/);
  assert.match(page, /internal_cost_amount/);
  assert.match(page, /public_price_amount/);
  assert.match(page, /yacht-booking\/admin\/requests\/.*transfer/);
});

test("yacht admin has mobile calendar/list layout", () => {
  assert.match(page, /Фильтр|Дата|Статус/);
  assert.match(styles, /@media\s*\(max-width:\s*720px\)/);
});
