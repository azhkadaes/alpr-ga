import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { plateError, plateKey } from "../src/lib/anpr/plate.ts";

const cases = JSON.parse(
  await readFile(new URL("../../backend/app/tests/plate_cases.json", import.meta.url), "utf8"),
);

test("the whitelist form accepts the same plates as the backend", () => {
  for (const plate of cases.valid) assert.equal(plateError(plate), null, plate);
  for (const plate of cases.invalid) assert.ok(plateError(plate), plate);
});

test("the form says what is wrong with a plate", () => {
  assert.match(plateError(" "), /wajib diisi/);
  assert.match(plateError("B 1"), /minimal 3 karakter/);
  assert.match(plateError("KT 0123 US"), /diawali 0/);
  assert.match(plateError("KT 12345 US"), /Format pelat/);
});

test("spacing and case do not change a plate key", () => {
  assert.equal(plateKey(" kt  1234 us "), plateKey("KT1234US"));
});
