// One capture take for the demo video: records the dashboard at 1920x1080 while the
// real ALPR worker plays a clip once and writes its own annotated video, then records
// the access-log detail and the whitelist. Nothing in the application is changed.
//
//   node video-demo/capture/take.mjs <name> <clip>
//   e.g. node video-demo/capture/take.mjs gate data/gate/clip.mp4
//
// Outputs in video-demo/capture/<name>/: dashboard.webm, annotated.mp4, worker.log, controller.log
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../..');
const require = createRequire(path.join(repo, 'presentation/package.json'));
const { chromium } = require('playwright-core');

const [name, clip, searchPlate] = process.argv.slice(2);
if (!name || !clip) throw new Error('usage: take.mjs <name> <clip>');
const out = path.join(here, name);
fs.mkdirSync(out, { recursive: true });
const base = 'http://localhost:5173';
const size = { width: 1920, height: 1080 };
const pyEnv = { ...process.env, PYTHONPATH: 'apps/backend', PYTHONUNBUFFERED: '1' };

function run(exe, args, logFile, extraEnv = {}) {
  const log = fs.createWriteStream(path.join(out, logFile));
  const p = spawn(path.join(repo, exe), args, { cwd: repo, env: { ...pyEnv, ...extraEnv } });
  const stamp = (d) => d.toString().split(/\r?\n/).filter(Boolean)
    .forEach((l) => log.write(`${new Date().toISOString()} ${l}\n`));
  p.stdout.on('data', stamp);
  p.stderr.on('data', stamp);
  return p;
}

const recordStartMs = Date.now();
const ctx = await chromium.launchPersistentContext(path.join(here, '.chrome-profile'), {
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: false, viewport: size, deviceScaleFactor: 1,
  recordVideo: { dir: out, size },
});
const page = ctx.pages()[0] ?? await ctx.newPage();
await page.goto(base);
console.log('Sign in in the Chrome window if asked...');
await page.waitForSelector('text=Video kamera langsung', { timeout: 15 * 60_000 });
await page.waitForTimeout(3000);

const controller = run('.venv/Scripts/python.exe', ['-m', 'app.worker.controller'], 'controller.log');
const t0 = Date.now();
console.log('worker started');
const worker = run('.venv-worker/Scripts/python.exe',
  ['-m', 'app.worker.run', '--adapter', 'real', '--play-once',
   '--record', path.join(out, 'annotated.mp4')],
  'worker.log', { CCTV_SOURCE: clip });
await new Promise((r) => worker.on('exit', r));
fs.writeFileSync(path.join(out, 'timing.json'), JSON.stringify({ recordStartMs, workerStartMs: t0, workerEndMs: Date.now() }));
console.log('worker finished');
await page.waitForTimeout(5000);

await page.goto(`${base}/access-log`);
await page.waitForTimeout(2500);
await page.locator('[aria-haspopup="dialog"][role="button"]').first().click();
await page.waitForTimeout(4000);
await page.keyboard.press('Escape');
if (searchPlate) {
  // Only the demo entry is shown: the whitelist also holds real people's plates.
  await page.goto(`${base}/whitelist`);
  await page.waitForTimeout(1500);
  await page.getByPlaceholder('Cari pelat atau pemilik...').pressSequentially(searchPlate, { delay: 90 });
  await page.waitForTimeout(3000);
}

controller.kill();
const video = page.video();
await ctx.close();
fs.renameSync(await video.path(), path.join(out, 'dashboard.webm'));
console.log('saved', out);
