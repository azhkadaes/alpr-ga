// Takes one light-mode screenshot of the running app for the UAT evidence.
//
//   node shoot.mjs <username> <password-file> <path> <out-name> [wait-for-text] [row-to-open]
//
// <path> is the page route (/, /access-log, /whitelist). [wait-for-text] waits until that text is on the
// page; [row-to-open] clicks the access-log row holding that text to open its detail panel. Writes
// <out-name>.png into this folder at 1440 x 900 CSS px, device scale factor 2. Run with the variables of env.sh.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const [username, passwordFile, path, name, waitText, rowText] = process.argv.slice(2);
const BASE = `http://127.0.0.1:${process.env.FRONTEND_PORT}`;

const browser = await chromium.launch();
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 2,
  timezoneId: "Asia/Makassar",
  locale: "id-ID",
  colorScheme: "light",
});
// theme.tsx reads this key before the first paint; "light" keeps every capture in light mode.
await context.addInitScript(() => localStorage.setItem("gerbang-oikn:theme", "light"));
const page = await context.newPage();
await page.goto(BASE + "/");
await page.fill("#username", username);
await page.fill("#password", readFileSync(`${process.env.ITEM1_SCRATCH}/${passwordFile}`, "utf8").trim());
await page.click('button[type="submit"]');
await page.waitForSelector("header nav");
if (path !== "/") {
  await page.click(`nav a[href="${path}"]`);
}
if (waitText) {
  await page.waitForSelector(`text=${waitText}`, { timeout: 15000 });
}
if (rowText) {
  await page.click(`tbody tr[role=button]:has-text("${rowText}")`);
  await page.waitForSelector('aside[aria-label="Detail perlintasan"]');
}
// Lets the polling views settle before the capture.
await page.waitForTimeout(1500);
await page.screenshot({ path: `${process.env.UAT_OUT}/${name}.png` });
await browser.close();
