import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { api } from "../src/lib/anpr/api.ts";

let requested;
const originalFetch = globalThis.fetch;
const failure = {
  id: 7,
  camera_id: "CAM-01",
  status: "failed",
  crossed_at: "2026-11-18T02:00:00Z",
  snapshot_url: "/api/v1/snapshots/abc",
  confirmed_plate: null,
  confidence_ocr: null,
  confidence_detection: null,
  access_decision: null,
  reason: null,
  owner_name: null,
  failure_type: "NO_PLATE_FOUND",
  unconfirmed_reason: null,
  source: "real",
  confirmation_count: null,
  gate_command_status: null,
  passage_latency_ms: null,
};

beforeEach(() => {
  requested = [];
  globalThis.fetch = (url) => {
    requested.push(url);
    const body = /\/passages\/\d+$/.test(url)
      ? failure
      : { items: [failure], total: 1, page: 2, page_size: 5 };
    return Promise.resolve(
      new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } }),
    );
  };
});
afterEach(() => {
  globalThis.fetch = originalFetch;
});

test("the access log asks for passages by access decision, plate, crossing date and sort order", async () => {
  const page = await api.accessLog({
    q: "KT 12",
    accessDecision: "none",
    dateFrom: "2026-11-17",
    dateTo: "2026-11-18",
    sort: "passage_latency_ms",
    order: "asc",
    page: 2,
    pageSize: 5,
  });
  const url = new URL(requested[0], "http://localhost");
  assert.equal(url.pathname, "/api/v1/passages");
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    q: "KT 12",
    access_decision: "none",
    date_from: "2026-11-17",
    date_to: "2026-11-18",
    sort: "passage_latency_ms",
    order: "asc",
    page: "2",
    page_size: "5",
  });
  assert.deepEqual(
    { total: page.total, page: page.page, pageSize: page.pageSize },
    { total: 1, page: 2, pageSize: 5 },
  );
  const [passage] = page.items;
  assert.equal(passage.id, 7);
  assert.equal(passage.crossedAt, "2026-11-18T02:00:00Z");
  assert.equal(passage.confirmedPlate, null);
  assert.equal(passage.accessDecision, null);
  assert.equal(passage.failureType, "NO_PLATE_FOUND");
  assert.equal(passage.snapshotUrl, "/api/v1/snapshots/abc");
});

test("an unfiltered access log sends no empty filters, and one passage is read by its id", async () => {
  await api.accessLog();
  assert.equal(requested[0], "/api/v1/passages");
  const passage = await api.passage(7);
  assert.equal(requested[1], "/api/v1/passages/7");
  assert.equal(passage.failureType, "NO_PLATE_FOUND");
});
