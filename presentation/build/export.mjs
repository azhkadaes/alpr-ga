// Renders deck/index.html to deck/sidang-deck.pdf and deck/sidang-deck.pptx (one image per slide).
import { chromium } from 'playwright-core';
import PptxGenJS from 'pptxgenjs';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const deck = path.resolve(here, '../deck');
const shots = path.resolve(here, '../build/shots');
mkdirSync(shots, { recursive: true });

const chrome = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const browser = await chromium.launch({ executablePath: chrome });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2 });
await page.goto(pathToFileURL(path.join(deck, 'index.html')).href + '?export');
await page.evaluate(() => document.fonts.ready);
await page.waitForLoadState('networkidle');

await page.pdf({ path: path.join(deck, 'sidang-deck.pdf'), width: '1600px', height: '900px', printBackground: true });

const slides = await page.$$('.slide');
const files = [];
for (const [k, el] of slides.entries()) {
  const f = path.join(shots, `slide-${String(k + 1).padStart(2, '0')}.png`);
  await el.screenshot({ path: f });
  files.push({ f, box: await el.evaluate((n) => {
    const v = n.querySelector('.video-frame');
    if (!v) return null;
    const a = n.getBoundingClientRect(), b = v.getBoundingClientRect();
    return { x: (b.left - a.left) / 160, y: (b.top - a.top) / 160, w: b.width / 160, h: b.height / 160 };
  }) });
}
await browser.close();

const pptx = new PptxGenJS();
pptx.layout = 'LAYOUT_16x9';
pptx.title = 'Final Thesis Defense · ALPR for Vehicle Access Automation at OIKN';
const video = path.join(deck, 'media/demo.mp4');
const poster = path.join(deck, 'img/demo-poster.jpg');
for (const { f, box } of files) {
  const s = pptx.addSlide();
  s.addImage({ path: f, x: 0, y: 0, w: 10, h: 5.625 });
  if (box && existsSync(video)) {
    // Placed over the .video-frame box (1600 px canvas = 10 in, so 160 px per inch).
    const cover = existsSync(poster) ? 'image/jpeg;base64,' + readFileSync(poster).toString('base64') : undefined;
    s.addMedia({ type: 'video', path: video, ...box, cover });
  }
}
await pptx.writeFile({ fileName: path.join(deck, 'sidang-deck.pptx') });
console.log(`exported ${files.length} slides`);
