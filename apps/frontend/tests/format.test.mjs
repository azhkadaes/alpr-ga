import { test } from "node:test";
import assert from "node:assert/strict";
import { rowRange } from "../src/lib/format.ts";

test("a paged list counts the rows on screen, not all loaded rows", () => {
  assert.equal(rowRange(1, 10, 75, "kendaraan"), "1–10 dari 75 kendaraan");
  assert.equal(rowRange(8, 10, 75, "kendaraan"), "71–75 dari 75 kendaraan");
  assert.equal(rowRange(1, 10, 3, "hasil"), "1–3 dari 3 hasil");
  assert.equal(rowRange(1, 10, 0, "hasil"), "0 hasil");
});
