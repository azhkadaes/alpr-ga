import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { AnprProvider, useAnpr } from "../src/lib/anpr/store.tsx";
import { RecentPassages } from "../src/components/anpr/recent-passages.tsx";
import { failureLabel, gateLabel, ownerOrFailureLabel } from "../src/lib/anpr/monitor-labels.ts";

let root, dom, state, tick, clock, calls, respond, hidden;
const original = {
  fetch: globalThis.fetch,
  setInterval: globalThis.setInterval,
  clearInterval: globalThis.clearInterval,
  now: Date.now,
};
const passage = (id, values = {}) => ({
  id,
  camera_id: "CAM-01",
  status: "failed",
  crossed_at: new Date().toISOString(),
  snapshot_url: null,
  confirmed_plate: null,
  confidence_ocr: null,
  confidence_detection: null,
  access_decision: null,
  reason: null,
  owner_name: null,
  failure_type: "PLATE_UNREADABLE",
  unconfirmed_reason: "insufficient_confirmation",
  source: "real",
  confirmation_count: 1,
  gate_command_status: null,
  passage_latency_ms: null,
  ...values,
});
const decided = (id) =>
  passage(id, {
    status: "decided",
    confirmed_plate: "KT 1234 US",
    confidence_ocr: 0.95,
    confidence_detection: 0.98,
    access_decision: "Diterima",
    reason: "WHITELIST_MATCH",
    owner_name: "Owner",
    failure_type: null,
    unconfirmed_reason: null,
    confirmation_count: 2,
    gate_command_status: "executed",
    passage_latency_ms: 640,
  });
const monitor = (...recent) => ({
  checked_at: new Date().toISOString(),
  recent_passages: recent.length ? recent : [passage(1)],
  devices: [],
});
const json = (value, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
function Consumer() {
  state = useAnpr();
  return React.createElement("span", null, String(state.recentPassages[0]?.id));
}
async function flush(action = () => {}) {
  await act(async () => {
    await action();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}
async function mount() {
  await flush(() =>
    root.render(React.createElement(AnprProvider, null, React.createElement(Consumer))),
  );
}
async function advance(milliseconds = 500) {
  clock += milliseconds;
  await flush(() => tick());
}

beforeEach(() => {
  dom = new JSDOM("<div id='app'></div>", { url: "http://localhost:5173" });
  globalThis.window = dom.window;
  globalThis.document = dom.window.document;
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  hidden = false;
  Object.defineProperty(document, "visibilityState", {
    get: () => (hidden ? "hidden" : "visible"),
  });
  clock = 100000;
  Date.now = () => clock;
  globalThis.setInterval = (callback, interval) => {
    assert.equal(interval, 500);
    tick = callback;
    return 1;
  };
  globalThis.clearInterval = () => {
    tick = null;
  };
  calls = [];
  respond = (url) => {
    if (url.endsWith("/auth/me")) return json({ id: 1, username: "test", role: "admin" });
    if (url.endsWith("/monitor/current")) return json(monitor());
    if (url.includes("/whitelist")) return json({ items: [], total: 0 });
    if (url.includes("/stats"))
      return json({
        date: "2026-11-18",
        passages: 0,
        accepted: 0,
        rejected: 0,
        average_passage_latency_ms: null,
      });
    return json([]);
  };
  globalThis.fetch = (url, init) => {
    calls.push({ url, signal: init?.signal });
    return Promise.resolve(respond(url, init));
  };
  root = createRoot(document.getElementById("app"));
});
afterEach(async () => {
  await flush(() => root.unmount());
  dom.window.close();
  Object.assign(globalThis, {
    fetch: original.fetch,
    setInterval: original.setInterval,
    clearInterval: original.clearInterval,
  });
  Date.now = original.now;
  delete globalThis.window;
  delete globalThis.document;
  delete globalThis.requestAnimationFrame;
  delete globalThis.cancelAnimationFrame;
});

test("monitor refreshes at 500 ms while secondary and whitelist reads keep their slower cadence", async () => {
  await mount();
  assert.equal(state.recentPassages[0].id, 1);
  const count = (part) => calls.filter(({ url }) => url.includes(part)).length;
  await advance();
  assert.equal(count("/monitor/current"), 2);
  for (const secondary of ["/stats/daily", "/recognition-failures"])
    assert.equal(count(secondary), 1, secondary);
  assert.equal(count("/whitelist"), 1);
  await advance(4500);
  for (const secondary of ["/stats/daily", "/recognition-failures"])
    assert.equal(count(secondary), 2, secondary);
  assert.equal(count("/whitelist"), 1);
  await advance(25000);
  assert.equal(count("/whitelist"), 2);
});

test("a new recognition failure is the current passage while the last access decision stays separate", async () => {
  const base = respond;
  respond = (url) => {
    if (url.endsWith("/monitor/current")) return json(monitor(passage(2), decided(1)));
    if (url.endsWith("/recognition-failures")) return json([passage(2)]);
    if (url.includes("/stats"))
      return json({
        date: "2026-11-18",
        passages: 2,
        accepted: 1,
        rejected: 0,
        average_passage_latency_ms: 640,
      });
    return base(url);
  };
  await mount();
  assert.equal(state.recentPassages[0].id, 2);
  assert.equal(state.recentPassages[0].failureType, "PLATE_UNREADABLE");
  assert.equal(state.recentPassages[0].unconfirmedReason, "insufficient_confirmation");
  assert.equal(state.recentPassages[0].accessDecision, null);
  assert.equal(state.recentPassages[1].id, 1);
  assert.equal(state.recentPassages[1].accessDecision, "Diterima");
  assert.equal(state.recentPassages[1].passageLatencyMs, 640);
  assert.deepEqual(
    state.recognitionFailures.map((failure) => failure.id),
    [2],
  );
  assert.equal(gateLabel(state.recentPassages[0]), "Gerbang tidak dibuka");
  assert.equal(gateLabel(state.recentPassages[1]), "Gerbang dibuka");
  assert.equal(state.stats.averagePassageLatencyMs, 640);
});

test("a plate read below the confidence threshold reaches the officer as a recognition failure", async () => {
  const lowConfidence = passage(3, {
    confirmed_plate: "KT 1234 US",
    confidence_ocr: 0.699,
    confidence_detection: 0.98,
    failure_type: "LOW_CONFIDENCE",
    unconfirmed_reason: null,
    confirmation_count: 2,
  });
  const base = respond;
  respond = (url) => {
    if (url.endsWith("/monitor/current")) return json(monitor(lowConfidence, decided(1)));
    if (url.endsWith("/recognition-failures")) return json([lowConfidence]);
    return base(url);
  };
  await mount();
  const current = state.recentPassages[0];
  assert.equal(current.accessDecision, null);
  assert.equal(current.gateCommandStatus, null);
  const message = "Keyakinan pembacaan pelat KT 1234 US (69%) di bawah ambang batas.";
  assert.equal(failureLabel(current), message);
  assert.equal(ownerOrFailureLabel(state.recognitionFailures[0]), message);
  assert.equal(state.recentPassages[1].id, 1);
});

test("slow secondary data and a partial error do not hold up the current passage", async () => {
  const base = respond;
  let release;
  respond = (url) =>
    url.endsWith("/recognition-failures")
      ? new Promise((resolve) => {
          release = resolve;
        })
      : base(url);
  await mount();
  assert.equal(state.hydrated, true);
  assert.equal(state.recentPassages[0].id, 1);
  await advance();
  assert.equal(calls.filter(({ url }) => url.includes("/monitor/current")).length, 2);
  await flush(() =>
    release(json({ error: { code: "INTERNAL_ERROR", message: "unavailable" } }, 503)),
  );
  assert.ok(state.sectionErrors.recognitionFailures);
  assert.equal(state.online, true);
});

test("hiding the page aborts reads and ignores an obsolete response after resuming", async () => {
  const base = respond;
  let release;
  respond = (url) =>
    url.includes("/monitor/current")
      ? new Promise((resolve) => {
          release = resolve;
        })
      : base(url);
  await mount();
  const request = calls.find(({ url }) => url.includes("/monitor/current"));
  hidden = true;
  await flush(() => document.dispatchEvent(new dom.window.Event("visibilitychange")));
  assert.equal(request.signal.aborted, true);
  respond = base;
  hidden = false;
  await flush(() => document.dispatchEvent(new dom.window.Event("visibilitychange")));
  assert.equal(state.recentPassages[0].id, 1);
  await flush(() => release(json(monitor(passage(999)))));
  assert.equal(state.recentPassages[0].id, 1);
});

test("an expired session clears cached passage and late section results", async () => {
  const base = respond;
  let release;
  respond = (url) =>
    url.endsWith("/recognition-failures")
      ? new Promise((resolve) => {
          release = resolve;
        })
      : base(url);
  await mount();
  respond = (url) =>
    url.includes("/monitor/current")
      ? json({ error: { code: "UNAUTHORIZED", message: "expired" } }, 401)
      : base(url);
  await advance();
  assert.match(document.body.textContent, /Masuk/);
  await flush(() => release(json([passage(999)])));
  assert.match(document.body.textContent, /Masuk/);
  assert.equal(tick, null);
});

test("an in-flight monitor is not overlapped and a section retry clears its error", async () => {
  const base = respond;
  let release;
  respond = (url) => {
    if (url.includes("/monitor/current"))
      return new Promise((resolve) => {
        release = resolve;
      });
    if (url.endsWith("/recognition-failures"))
      return json({ error: { code: "INTERNAL_ERROR", message: "unavailable" } }, 503);
    return base(url);
  };
  await mount();
  assert.ok(state.sectionErrors.recognitionFailures);
  await advance();
  await advance();
  assert.equal(calls.filter(({ url }) => url.includes("/monitor/current")).length, 1);
  await flush(() => release(json(monitor())));
  respond = base;
  await flush(() => state.retrySections());
  assert.equal(state.sectionErrors.recognitionFailures, undefined);
  assert.equal(state.recentPassages[0].id, 1);
});

test("every decision of a queue is reported displayed once, and nothing else is", async () => {
  const frames = [];
  globalThis.requestAnimationFrame = (callback) => frames.push(callback);
  globalThis.cancelAnimationFrame = (id) => {
    frames[id - 1] = null;
  };
  const undisplayed = (id, access_decision = "Diterima") => ({
    ...decided(id),
    access_decision,
    passage_latency_ms: null,
  });
  const show = async (...recent) => {
    respond = (url) => (url.endsWith("/monitor/current") ? json(monitor(...recent)) : base(url));
    await advance();
    await flush(() => frames.splice(0).forEach((callback) => callback?.()));
  };
  const base = respond;
  const reported = () =>
    calls.filter(({ url }) => url.endsWith("/displayed")).map(({ url }) => url.split("/").at(-2));
  const List = () => {
    state = useAnpr();
    return React.createElement(RecentPassages, { passages: state.recentPassages, onOpen() {} });
  };
  await flush(() =>
    root.render(React.createElement(AnprProvider, null, React.createElement(List))),
  );
  // Two vehicles decided between two polls, behind a failure and a passage that was displayed before.
  await show(undisplayed(5, "Ditolak"), undisplayed(4), passage(3), decided(2));
  assert.deepEqual(reported(), ["5", "4"]);
  await show(undisplayed(6), undisplayed(5, "Ditolak"), decided(4), passage(3), decided(2));
  assert.deepEqual(reported(), ["5", "4", "6"]);
});

test("a failed display report retries on the next poll without duplicating an in-flight or successful report", async () => {
  const frames = [];
  globalThis.requestAnimationFrame = (callback) => frames.push(callback);
  globalThis.cancelAnimationFrame = (id) => {
    frames[id - 1] = null;
  };
  const base = respond;
  let attempts = 0;
  let release;
  const unchangedPassage = { ...decided(7), passage_latency_ms: null };
  respond = (url) => {
    if (url.endsWith("/monitor/current")) return json(monitor(unchangedPassage));
    if (url.endsWith("/displayed")) {
      attempts++;
      if (attempts === 1) return json({ error: { message: "Unavailable" } }, 503);
      return new Promise((resolve) => {
        release = resolve;
      });
    }
    return base(url);
  };
  const List = () => {
    state = useAnpr();
    return React.createElement(RecentPassages, { passages: state.recentPassages, onOpen() {} });
  };
  const paint = () => flush(() => frames.splice(0).forEach((callback) => callback?.()));
  await flush(() =>
    root.render(React.createElement(AnprProvider, null, React.createElement(List))),
  );
  await paint();
  assert.equal(attempts, 1);
  await advance();
  await paint();
  assert.equal(attempts, 2);
  await advance();
  await paint();
  assert.equal(attempts, 2);
  await flush(() => release(new Response(null, { status: 204 })));
  await advance();
  await paint();
  assert.equal(attempts, 2);
});
