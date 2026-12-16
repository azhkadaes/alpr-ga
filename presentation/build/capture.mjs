// Opens a visible Chrome on the local dashboard. Sign in there; the script then
// captures the monitor, failure, access log and whitelist screenshots into deck/img.
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const img = path.resolve(here, '../deck/img');
const repo = path.resolve(here, '../..');
const base = 'http://localhost:5173';

const ctx = await chromium.launchPersistentContext(path.join(here, '.chrome-profile'), {
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  // Match a maximized Chrome on a 1920x1080 screen at 125% scaling, in dark mode.
  headless: false, viewport: { width: 1536, height: 730 }, deviceScaleFactor: 1.25,
});
await ctx.addInitScript(() => localStorage.setItem('gerbang-oikn:theme', 'dark'));
const page = ctx.pages()[0] ?? await ctx.newPage();
await page.goto(base);
console.log('Waiting for sign-in in the Chrome window...');
await page.waitForSelector('text=Video kamera langsung', { timeout: 15 * 60_000 });
console.log('Signed in.');

// 1. A decided, accepted passage on the monitor page with the live view.
await page.waitForSelector('text=Akses Diterima', { timeout: 120_000 });
await page.waitForTimeout(1500);
await page.screenshot({ path: path.join(img, 'monitor-test-decided.png') });
await page.screenshot({ path: path.join(img, 'monitor-test-final.png') });
console.log('monitor captured');

// 2. An unreadable plate, published by the simulated worker.
await new Promise((resolve) => {
  const p = spawn(path.join(repo, '.venv/Scripts/python.exe'),
    ['-m', 'app.worker.run', '--adapter', 'simulated', '--failure', 'PLATE_UNREADABLE', '--once'],
    { cwd: repo, env: { ...process.env, PYTHONPATH: 'apps/backend' }, stdio: 'ignore' });
  p.on('exit', resolve);
});
await page.waitForSelector('text=Perlu verifikasi manual', { timeout: 30_000 }).catch(() => {});
await page.waitForTimeout(800);
await page.screenshot({ path: path.join(img, 'monitor-test-failed.png') });
console.log('failure captured');

// 3. Access log and whitelist.
await page.goto(`${base}/access-log`);
await page.waitForLoadState('networkidle').catch(() => {});
await page.waitForTimeout(1500);
await page.screenshot({ path: path.join(img, 'access-log-test.png') });
await page.goto(`${base}/whitelist`);
await page.waitForLoadState('networkidle').catch(() => {});
await page.waitForTimeout(1500);
await page.screenshot({ path: path.join(img, 'whitelist-test.png') });
console.log('done');
await ctx.close();
