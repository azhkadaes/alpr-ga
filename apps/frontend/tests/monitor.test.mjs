import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { AnprProvider, useAnpr } from "../src/lib/anpr/store.tsx";

let root, dom, state, tick, clock, calls, respond, hidden;
const original = {
  fetch: globalThis.fetch,
  setInterval: globalThis.setInterval,
  clearInterval: globalThis.clearInterval,
  now: Date.now,
};
const monitor = (id = 1) => ({
  checked_at: new Date().toISOString(),
  current_passage: {
    id,
    status: "failed",
    camera_id: "CAM-01",
    started_at: new Date().toISOString(),
    confirmation_count: 0,
    recognition_context: null,
  },
  last_result: null,
  devices: [],
});
const json = (value, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { "Content-Type": "application/json" } });
function Consumer() {
  state = useAnpr();
  return React.createElement("span", null, String(state.currentPassage?.id));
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
    if (url.includes("/logs") || url.includes("/whitelist")) return json({ items: [], total: 0 });
    if (url.includes("/stats")) return json({ total: 0, accepted: 0, rejected: 0 });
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
});

test("monitor refreshes at 500 ms while secondary and whitelist reads keep their slower cadence", async () => {
  await mount();
  assert.equal(state.currentPassage.id, 1);
  const count = (part) => calls.filter(({ url }) => url.includes(part)).length;
  await advance();
  assert.equal(count("/monitor/current"), 2);
  assert.equal(count("/logs"), 1);
  assert.equal(count("/whitelist"), 1);
  await advance(4500);
  assert.equal(count("/logs"), 2);
  assert.equal(count("/whitelist"), 1);
  await advance(25000);
  assert.equal(count("/whitelist"), 2);
});

test("slow secondary data and a partial error do not hold up the current passage", async () => {
  const base = respond;
  let release;
  respond = (url) =>
    url.includes("/logs")
      ? new Promise((resolve) => {
          release = resolve;
        })
      : base(url);
  await mount();
  assert.equal(state.hydrated, true);
  assert.equal(state.currentPassage.id, 1);
  await advance();
  assert.equal(calls.filter(({ url }) => url.includes("/monitor/current")).length, 2);
  await flush(() =>
    release(json({ error: { code: "INTERNAL_ERROR", message: "unavailable" } }, 503)),
  );
  assert.ok(state.sectionErrors.logs);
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
  assert.equal(state.currentPassage.id, 1);
  await flush(() => release(json(monitor(999))));
  assert.equal(state.currentPassage.id, 1);
});

test("an expired session clears cached passage and late section results", async () => {
  const base = respond;
  let release;
  respond = (url) =>
    url.includes("/logs")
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
  await flush(() => release(json({ items: [{ id: 999 }], total: 1 })));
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
    if (url.includes("/logs"))
      return json({ error: { code: "INTERNAL_ERROR", message: "unavailable" } }, 503);
    return base(url);
  };
  await mount();
  assert.ok(state.sectionErrors.logs);
  await advance();
  await advance();
  assert.equal(calls.filter(({ url }) => url.includes("/monitor/current")).length, 1);
  await flush(() => release(json(monitor())));
  respond = base;
  await flush(() => state.retrySections());
  assert.equal(state.sectionErrors.logs, undefined);
  assert.equal(state.currentPassage.id, 1);
});
