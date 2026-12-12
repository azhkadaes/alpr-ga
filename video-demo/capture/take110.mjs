// The 110% recording session for storyboard v3.1 (gate clip only). Records the dashboard
// as one video while the real worker plays the gate clip three times:
//   run 1  B 1639 TAD active       -> Diterima; monitor scrolled while approach 2 is read
//   W1     toggle it to Nonaktif   (whitelist page)
//   run 2                          -> Ditolak, inactive
//   W2     edit plate to B 1639 TAX (whitelist page)
//   run 3                          -> Ditolak, not registered
//   L      access log: today's passages, one row's detail, the manual-verification filter
// then puts the whitelist entry back exactly as it was. The application is not changed.
//
//   node video-demo/capture/take110.mjs
//
// Needs the stack running and an admin session in the capture profile (the script waits
// for you to sign in as admin if the profile holds another user).
// Outputs in video-demo/capture/session-110/: dashboard.webm, annotated-run{1,2,3}.mp4,
// worker.log, controller.log, actions.json (every action with its time and on-screen box).
import { createRequire } from 'node:module';
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../..');
const require = createRequire(path.join(repo, 'presentation/package.json'));
const { chromium } = require('playwright-core');

const out = path.join(here, 'session-110b');
fs.mkdirSync(out, { recursive: true });
const base = 'http://localhost:5173';
const clip = 'data/gate/clip.mp4';
// 110% browser zoom on a 1920x1080 screen gives a 1745x982 CSS page. It is recorded at that
// size and 1x (Playwright's recorder crops the frame when the device scale is not 1), then
// scaled by 1.1 to 1920x1080 when converted. Boxes in actions.json are in 1920x1080 pixels.
const ZOOM = 1.1;
const viewport = { width: 1745, height: 982 };
const videoSize = viewport;
const pyEnv = { ...process.env, PYTHONPATH: 'apps/backend', PYTHONUNBUFFERED: '1' };
const compose = ['compose', '--env-file', 'docker/.env', '-f', 'docker/docker-compose.yml'];
const cli = (...args) => execFileSync('docker', [...compose, 'exec', '-T', 'backend', 'python', '-m', 'app.cli', ...args],
  { cwd: repo, stdio: 'inherit' });
const sql = (q) => execFileSync('docker', ['exec', 'alpr-ga-database-1', 'sh', '-c',
  `mysql -uroot -p"$MYSQL_ROOT_PASSWORD" alpr -N -e '${q}' 2>/dev/null`], { encoding: 'utf8' }).trim();

const ENTRY = 79;
const before = sql(`select nomor_pelat, nama_pemilik, status, coalesce(catatan,"") from whitelist_entries where id=${ENTRY}`);
fs.writeFileSync(path.join(out, 'entry-before.txt'), before + '\n');
if (!before.startsWith('B 1639 TAD\tPemilik Demo Klip Uji\t1')) throw new Error(`entry ${ENTRY} is not in its expected state: ${before}`);

// Approach line for the gate clip (restored to the stand-in line at the end).
cli('camera-config', '--camera-id', 'CAM-01', '--line', '0.2', '0.57', '0.9', '0.57', '--direction', 'negative_to_positive');

const actions = [];
let recordStartMs = 0;
const t = () => Date.now() - recordStartMs;
async function boxOf(locator) {
  const b = await locator.boundingBox().catch(() => null);
  return b && { x: b.x * ZOOM, y: b.y * ZOOM, w: b.width * ZOOM, h: b.height * ZOOM };
}
async function act(name, locator, fn) {
  await locator.waitFor({ state: 'visible', timeout: 20_000 });
  await locator.scrollIntoViewIfNeeded();
  const box = await boxOf(locator);
  actions.push({ name, t: t(), box });
  console.log(`${(t() / 1000).toFixed(2)}s ${name}`);
  await fn(locator);
  actions.push({ name: `${name}:done`, t: t() });
}
function mark(name, extra = {}) {
  actions.push({ name, t: t(), ...extra });
  console.log(`${(t() / 1000).toFixed(2)}s ${name}`);
}

const logs = {};
function run(exe, args, logFile, extraEnv = {}, onLine = () => {}) {
  const log = logs[logFile] ??= fs.createWriteStream(path.join(out, logFile), { flags: 'a' });
  const p = spawn(path.join(repo, exe), args, { cwd: repo, env: { ...pyEnv, ...extraEnv } });
  const stamp = (d) => d.toString().split(/\r?\n/).filter(Boolean).forEach((l) => {
    log.write(`${new Date().toISOString()} ${l}\n`);
    onLine(l);
  });
  p.stdout.on('data', stamp);
  p.stderr.on('data', stamp);
  return p;
}

const ctx = await chromium.launchPersistentContext(path.join(here, '.chrome-profile'), {
  executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: false, viewport, deviceScaleFactor: 1,
  recordVideo: { dir: out, size: videoSize },
});
recordStartMs = Date.now();
const page = ctx.pages()[0] ?? await ctx.newPage();
await page.goto(base);

const role = () => page.evaluate(async () => {
  const r = await fetch('/api/v1/auth/me', { credentials: 'include' });
  return r.ok ? (await r.json()).role : null;
}).catch(() => null);
if ((await role()) !== 'admin') {
  console.log('\n>>> Sign in as an admin account in the Chrome window (sign out first if needed). Waiting...\n');
  while ((await role()) !== 'admin') await page.waitForTimeout(2000);
  await page.goto(base);
}
await page.waitForSelector('text=Video kamera langsung', { timeout: 60_000 });
const expand = page.getByRole('button', { name: 'Perluas sidebar' });
if (await expand.isVisible().catch(() => false)) await expand.click();
mark('session:admin-ready');

const nav = (title) => page.getByRole('link', { name: title }).first();
async function smoothScroll(dy, ms) {
  const steps = Math.max(1, Math.round(ms / 50));
  for (let i = 0; i < steps; i++) { await page.mouse.wheel(0, dy / steps); await page.waitForTimeout(50); }
}
async function gotoPage(title, ready) {
  await act(`nav:${title}`, nav(title), (l) => l.click());
  await page.waitForSelector(ready, { timeout: 20_000 });
}
async function runClip(n, { onFirstPassage, onSecondPassage } = {}) {
  let created = 0;
  mark(`run${n}:start`);
  const worker = run('.venv-worker/Scripts/python.exe',
    ['-m', 'app.worker.run', '--adapter', 'real', '--play-once', '--record', path.join(out, `annotated-run${n}.mp4`)],
    'worker.log', { CCTV_SOURCE: clip }, (line) => {
      if (/POST \S+\/api\/v1\/passages "HTTP/.test(line)) {
        created += 1;
        mark(`run${n}:passage-created-${created}`);
        if (created === 1 && onFirstPassage) onFirstPassage();
        if (created === 2 && onSecondPassage) onSecondPassage();
      }
    });
  await new Promise((r) => worker.on('exit', r));
  mark(`run${n}:end`);
}
async function whitelistDemo() {
  await gotoPage('Whitelist Kendaraan', 'text=Daftar Whitelist');
  // Only the demo entries are ever shown: the whitelist also holds real people's plates.
  const search = page.getByPlaceholder('Cari pelat atau pemilik...');
  await search.fill('Demo');
  await page.waitForTimeout(1200);
  mark('whitelist:filtered');
}

const controller = run('.venv/Scripts/python.exe', ['-m', 'app.worker.controller'], 'controller.log');
let restored = false;
try {
  await page.waitForTimeout(3000);
  mark('monitor:top');

  // Run 1: the decided passage at the top; 6.5 s later (before approach 2, about 9.4 s after
  // approach 1) scroll down, so "Perlintasan sebelumnya" pops in when approach 2 is created.
  let scrolled;
  await runClip(1, {
    onFirstPassage: () => {
      scrolled = (async () => {
        await page.waitForTimeout(6500);
        mark('monitor:scroll-down:start');
        await smoothScroll(700, 1600);
        mark('monitor:scroll-down:end');
      })();
    },
  });
  await scrolled;
  await page.waitForTimeout(4000);
  mark('monitor:scroll-bottom:start');
  await smoothScroll(600, 1000);
  mark('monitor:scroll-bottom:end');
  await page.waitForTimeout(2500);
  await smoothScroll(-2000, 900);
  await page.waitForTimeout(800);

  // W1: deactivate.
  await whitelistDemo();
  await page.waitForTimeout(1500);
  await act('whitelist:toggle-nonaktif', page.getByRole('button', { name: 'Nonaktifkan B 1639 TAD' }), (l) => l.click());
  await page.waitForTimeout(3000);

  // Run 2.
  await gotoPage('Monitor Perlintasan', 'text=Video kamera langsung');
  await page.waitForTimeout(1500);
  await runClip(2);
  await page.waitForTimeout(4000);

  // W2: edit the plate so B 1639 TAD is no longer registered.
  await whitelistDemo();
  await page.waitForTimeout(1500);
  await act('whitelist:edit-open', page.getByRole('button', { name: 'Ubah data B 1639 TAD' }), (l) => l.click());
  await page.waitForTimeout(800);
  await act('whitelist:edit-plate', page.locator('#nomorPelat'), async (l) => {
    await l.click({ clickCount: 3 });
    await l.pressSequentially('B 1639 TAX', { delay: 110 });
  });
  await page.waitForTimeout(600);
  await act('whitelist:edit-save', page.getByRole('button', { name: 'Simpan Perubahan' }), (l) => l.click());
  await page.waitForTimeout(3000);

  // Run 3.
  await gotoPage('Monitor Perlintasan', 'text=Video kamera langsung');
  await page.waitForTimeout(1500);
  await runClip(3);
  await page.waitForTimeout(4000);

  // L: access log, today's passages first (only frames after this filter are used).
  await gotoPage('Log Akses', 'text=Rentang tanggal');
  await page.waitForTimeout(2500);
  mark('log:list');
  const run2Row = page.locator('[aria-haspopup="dialog"][role="button"]')
    .filter({ hasText: 'Pemilik Demo Klip Uji' }).filter({ hasText: 'Ditolak' }).first();
  await act('log:open-run2', run2Row, (l) => l.click());
  await page.waitForTimeout(4500);
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1200);

  await act('log:decision-open', page.locator('#access-log-decision'), (l) => l.click());
  await act('log:decision-manual', page.getByRole('option', { name: 'Perlu verifikasi manual' }), (l) => l.click());
  await page.waitForTimeout(2000);
  mark('log:manual', { rows: await page.locator('[aria-haspopup="dialog"][role="button"]').count() });
  // #1497 is a genuine real-model failure on the gate clip (8 Dec 2026).
  await act('log:open-1497', page.locator('[aria-haspopup="dialog"][role="button"]').filter({ hasText: '1497' }).first(), (l) => l.click());
  await page.waitForTimeout(5500);
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1000);
  mark('session:recorded');
} finally {
  // Put the entry back exactly as it was, through the app (admin session), then verify in the DB.
  try {
    await whitelistDemo();
    const editBtn = page.getByRole('button', { name: /^Ubah data B 1639 TA[DX]$/ }).first();
    await editBtn.click();
    await page.locator('#nomorPelat').fill('B 1639 TAD');
    const sw = page.locator('#status');
    if ((await sw.getAttribute('aria-checked')) !== 'true') await sw.click();
    await page.getByRole('button', { name: 'Simpan Perubahan' }).click();
    await page.waitForTimeout(2000);
  } catch (e) { console.log('UI restore failed:', e.message); }
  let after = sql(`select nomor_pelat, nama_pemilik, status, coalesce(catatan,"") from whitelist_entries where id=${ENTRY}`);
  if (after !== before) {
    // Fallback: write the saved values straight back (only this demo entry, only these fields).
    sql(`update whitelist_entries set nomor_pelat="B 1639 TAD", plate_key="B1639TAD", nama_pemilik="Pemilik Demo Klip Uji", status=1, catatan=NULL where id=${ENTRY}`);
    after = sql(`select nomor_pelat, nama_pemilik, status, coalesce(catatan,"") from whitelist_entries where id=${ENTRY}`);
  }
  restored = after === before;
  fs.writeFileSync(path.join(out, 'entry-after.txt'), after + '\n');
  console.log(restored ? 'whitelist entry restored' : `!!! entry differs: before=${before} after=${after}`);
  cli('camera-config', '--camera-id', 'CAM-01', '--line', '0.1', '0.65', '0.85', '0.65', '--direction', 'negative_to_positive');
  controller.kill();
  fs.writeFileSync(path.join(out, 'actions.json'), JSON.stringify({ zoom: ZOOM, recordStartMs, actions, restored }, null, 1));
  const video = page.video();
  await ctx.close();
  fs.renameSync(await video.path(), path.join(out, 'dashboard.webm'));
  console.log('saved', out);
}
