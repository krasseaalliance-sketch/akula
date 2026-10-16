import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const widget = readFileSync(join(root, "deploy", "yakhta-enisey", "booking-widget.js"), "utf8");
const styles = readFileSync(join(root, "deploy", "yakhta-enisey", "booking-widget.css"), "utf8");

test("yacht widget submits an idempotent public booking request", () => {
  assert.match(widget, /Idempotency-Key/);
  assert.match(widget, /\/api\/yacht-booking\/public\/requests/);
  assert.match(widget, /data-booking-submit/);
  assert.match(widget, /disabled/);
});

test("yacht widget renders safe booking states and contains no internal cost field", () => {
  assert.match(widget, /PENDING_CAPTAIN|Ожидает ответа капитана/);
  assert.match(widget, /CONFIRMED|Подтверждена/);
  assert.match(widget, /PAYMENT_NOT_CONFIGURED|Оплата пока недоступна/);
  assert.doesNotMatch(widget, /internal_cost|себестоимость|чистая маржа/i);
});

test("yacht widget shows prepayment and exposes payment action only after confirmation", () => {
  assert.match(widget, /prepayment_amount/);
  assert.match(widget, /data-booking-payment/);
  assert.match(widget, /\/payment/);
});

test("yacht widget is mobile-friendly and keyboard-labelled", () => {
  assert.match(widget, /aria-live/);
  assert.match(widget, /label/);
  assert.match(styles, /@media\s*\(max-width:\s*640px\)/);
});
