// Takes the item 1 screenshots in light mode and records the bounding box of every annotated component.
//
//   node shoot.mjs figures   Fig 4.19 (monitor), 4.20 (access log), 4.21 (whitelist)
//   node shoot.mjs evidence  the access log with one passage per whitelist outcome
//
// Each shot writes <name>-raw.png and <name>.json (the boxes, in CSS pixels of the full page);
// annotate.py then draws the numbered boxes. Run with the variables of env.sh.
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const OUT = `${process.env.REPO}/docs/thesis-revisi/item1`;
const SCRATCH = process.env.ITEM1_SCRATCH;
const BASE = `http://127.0.0.1:${process.env.FRONTEND_PORT}`;
// The browser's clock follows the API's fake clock, so the header clock and "today" read 23 Nov 2026.
const OFFSET_MS = Number(process.env.ITEM1_OFFSET) * 1000;

const HEADER = [
  ["Brand", "header a.font-display"],
  ["Navigation", 'nav[aria-label="Navigasi utama"]'],
  ["System status", 'header p[role="status"]'],
  ["Clock", "header span.tabular"],
  ["Signed-in account", "header span.border-l"],
  ["Theme toggle", 'header button[title^="Mode"]'],
  ["Sign out", 'header button[aria-label="Keluar"]'],
];
const PAGE_HEADER = ["Page title", "main h1", (el) => el.parentElement];

async function session(browser, username, passwordFile) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 2,
    timezoneId: "Asia/Makassar",
    locale: "id-ID",
    colorScheme: "light",
  });
  // theme.tsx reads this key before the first paint; "light" keeps the page in light mode.
  await context.addInitScript(() => localStorage.setItem("gerbang-oikn:theme", "light"));
  const page = await context.newPage();
  await page.clock.install({ time: new Date(Date.now() + OFFSET_MS) });
  await page.goto(BASE + "/");
  await page.fill("#username", username);
  await page.fill("#password", readFileSync(`${SCRATCH}/${passwordFile}`, "utf8").trim());
  await page.click('button[type="submit"]');
  await page.waitForSelector("header nav");
  return { context, page };
}

async function boxes(page, items) {
  const found = [];
  for (const [label, selector, pick, options = {}] of items) {
    const handle = await page.$(selector);
    if (!handle) {
      console.warn(`not on the page: ${label} (${selector})`);
      continue;
    }
    const target = pick ? await handle.evaluateHandle(pick) : handle;
    const rect = await target.evaluate((el) => {
      const r = el.getBoundingClientRect();
      return { x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height };
    });
    found.push({ label, ...rect, ...options });
  }
  return found;
}

async function shoot(page, name, items, extra = {}) {
  await page.mouse.move(0, 0);
  await page.waitForTimeout(800);
  const dark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
  if (dark) throw new Error("page is in dark mode");
  await page.screenshot({ path: `${OUT}/${name}-raw.png`, fullPage: true });
  const found = await boxes(page, items);
  writeFileSync(`${OUT}/${name}.json`, JSON.stringify({ scale: 2, boxes: found, ...extra }, null, 2));
  console.log(name, found.map((b) => b.label).join(" | "));
}

async function figures(browser) {
  const officer = await session(browser, "petugas", "officer.pw");
  const { page } = officer;
  await page.waitForSelector('section[aria-label="Video kamera langsung"] img');
  await page.waitForSelector('section[aria-label="Perlintasan terbaru"] ol li');
  await shoot(page, "fig-4-19-monitor", [
    ...HEADER,
    ["Live camera view", 'section[aria-label="Video kamera langsung"]'],
    ["Live indicator", 'section[aria-label="Video kamera langsung"] > div.absolute'],
    ["Current passage", 'section[aria-label="Perlintasan saat ini"]'],
    ["Daily summary", 'section[aria-labelledby="daily-summary"]'],
    ["Recent passages", 'section[aria-label="Perlintasan terbaru"]'],
  ]);

  await page.click('nav a[href="/access-log"]');
  await page.waitForSelector("tbody tr[role=button]");
  await page.click('tbody tr[role=button]:has-text("B 1020 ZFN")');
  await page.waitForSelector('aside[aria-label="Detail perlintasan"] img');
  await shoot(page, "fig-4-20-access-log", [
    ...HEADER,
    PAGE_HEADER,
    ["Search", "#access-log-search", (el) => el.closest(".flex-col")],
    ["Access decision filter", "#access-log-decision", (el) => el.closest(".flex-col")],
    ["Date range filter", "#access-log-date-range", (el) => el.closest(".flex-col")],
    ["Sortable column headers", "thead"],
    ["Passage rows", "tbody"],
    ["Row count", 'main p.tabular[role="status"]'],
    ["Passage detail", 'aside[aria-label="Detail perlintasan"]'],
    ["Passage snapshot", 'aside[aria-label="Detail perlintasan"] img'],
  ]);
  await officer.context.close();

  const admin = await session(browser, "admin", "admin.pw");
  const ap = admin.page;
  await ap.click('nav a[href="/whitelist"]');
  await ap.waitForSelector("tbody tr");
  await ap.click('button[aria-label="Halaman 8"]');
  await ap.waitForSelector('tbody tr:has-text("B 1020 ZFN")');
  await shoot(ap, "fig-4-21-whitelist", [
    ...HEADER,
    PAGE_HEADER,
    ["Add vehicle button", 'main button:has-text("Tambah Kendaraan")'],
    ["Search", 'input[aria-label="Cari kendaraan"]'],
    ["Whitelist table header", "thead"],
    ["Whitelist rows", "tbody"],
    ["Status toggle", 'button[aria-label="Nonaktifkan B 1020 ZFN"]'],
    // The buttons' own cell is wider than the buttons, so box the two buttons together.
    ["Edit and delete actions", 'button[aria-label="Ubah data B 1020 ZFN"]', (el) => {
      const a = el.getBoundingClientRect();
      const b = el.parentElement.lastElementChild.getBoundingClientRect();
      const span = document.createElement("div");
      Object.assign(span.style, { position: "absolute", left: `${a.left + scrollX}px`, top: `${a.top + scrollY}px`,
        width: `${b.right - a.left}px`, height: `${a.height}px`, pointerEvents: "none" });
      document.body.append(span);
      return span;
    }],
    ["Row count", 'main p.tabular[role="status"]'],
    ["Pagination", 'nav[aria-label="Navigasi halaman"]'],
  ]);
  await admin.context.close();
}

async function evidence(browser) {
  const officer = await session(browser, "petugas", "officer.pw");
  const { page } = officer;
  await page.click('nav a[href="/access-log"]');
  await page.waitForSelector("tbody tr[role=button]");
  const rows = await page.$$eval("tbody tr[role=button]", (trs) => trs.length);
  const items = [];
  for (let i = 1; i <= rows; i++) {
    // The plate cell carries the owner or the failure reason; the decision cell the access decision.
    items.push([`Row ${i} outcome`, `tbody tr[role=button]:nth-child(${i})`, (tr) => {
      const [, plate, , decision] = tr.children;
      const a = plate.getBoundingClientRect();
      const b = decision.getBoundingClientRect();
      // A stand-in element spanning both cells, so boxes() can measure it like any other.
      const span = document.createElement("div");
      Object.assign(span.style, { position: "absolute", left: `${a.left + scrollX}px`, top: `${a.top + scrollY}px`,
        width: `${b.right - a.left}px`, height: `${a.height}px`, pointerEvents: "none" });
      document.body.append(span);
      return span;
    }, { pad: -6, anchor: "left-middle" }]);
  }
  // The table has no gate column, so the stale crossing's detail shows that it got no gate command.
  await page.click('tbody tr[role=button]:has-text("KT 1621 DA")');
  await page.waitForSelector('aside[aria-label="Detail perlintasan"] dd:has-text("Tanpa perintah gerbang")');
  items.push(["Detail: access decision reason", 'aside[aria-label="Detail perlintasan"] h2 ~ p']);
  items.push(["Detail: gate", 'aside[aria-label="Detail perlintasan"] dd:has-text("Tanpa perintah gerbang")',
    (dd) => dd.parentElement]);
  items.push(["Detail: passage latency", 'aside[aria-label="Detail perlintasan"] dt:has-text("Latensi perlintasan")',
    (dt) => dt.parentElement]);
  await shoot(page, "evidence-whitelist-outcomes", items, {
    rows: await page.$$eval("tbody tr[role=button]", (trs) => trs.map((tr) => tr.innerText.replace(/\s+/g, " "))),
  });
  await officer.context.close();
}

const browser = await chromium.launch();
try {
  await { figures, evidence }[process.argv[2]](browser);
} finally {
  await browser.close();
}
