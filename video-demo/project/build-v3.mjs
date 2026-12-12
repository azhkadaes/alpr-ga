// Builds storyboard v3.1: compositions/v3/*.html for both cuts, index.html (standalone,
// with sound) and deck.html (45 s, muted). Run from video-demo/project:
//   node build-v3.mjs
// Footage: assets/capture110/ (the 9 Dec 2026 110% session). Times below are video
// seconds in assets/capture110/dashboard.mp4 (= action-log time − 0.48 s) and screen
// boxes are in its 1920×1080 pixels (= action-log box × 1.1).
import fs from "node:fs";

const OUT = "compositions/v3";
fs.mkdirSync(OUT, { recursive: true });

const C = { accent: "#5B8FE0", ok: "#22C55E", bad: "#EF4444", warn: "#F59E0B", cyan: "#22D3EE" };
const DASH = "assets/capture110/dashboard.mp4";
const TAG_DASH = "LIVE DASHBOARD CAPTURE · 110% zoom";

// ---------- shared markup ----------
const FONTS = ["400", "500", "600"].map((w) => `
  @font-face { font-family: "Space Grotesk"; font-weight: ${w}; src: url(assets/fonts/space-grotesk-latin-${w}-normal.woff2) format("woff2"); }
  @font-face { font-family: "DM Sans"; font-weight: ${w}; src: url(assets/fonts/dm-sans-latin-${w}-normal.woff2) format("woff2"); }`).join("");

const COMMON = `
  .v3 { position: absolute; inset: 0; overflow: hidden; background: #0A0D12; }
  .v3 .shot { position: absolute; inset: 0; overflow: hidden; }
  .v3 .cam { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; transform-origin: 0 0; }
  .v3 .cam video, .v3 .cam img { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; }
  .v3 .neon { position: absolute; overflow: visible; pointer-events: none; opacity: 0; }
  .v3 .neon rect { fill: none; stroke-linecap: round; }
  .v3 .neon .nb { stroke-width: 2.5; }
  .v3 .neon .nh { stroke-width: 3.5; stroke: #fff; }
  .v3 .cursor { position: absolute; left: -3px; top: -2px; width: 26px; height: 26px; opacity: 0; }
  .v3 .cursor svg { display: block; transform-origin: 3px 2px; }
  .v3 .ripple { position: absolute; left: -22px; top: -22px; width: 44px; height: 44px; border-radius: 50%;
    border: 2.5px solid #fff; opacity: 0; }
  .v3 .cap { position: absolute; left: 64px; bottom: 104px; max-width: 860px; padding: 18px 26px 20px 24px;
    background: rgba(10,13,18,.9); border: 1px solid #263040; border-left: 3px solid ${C.accent}; border-radius: 10px; opacity: 0; }
  .v3 .cap .k { font: 500 21px/1.3 "JetBrains Mono", monospace; color: ${C.accent}; letter-spacing: .01em; }
  .v3 .cap .t { font: 500 33px/1.28 "DM Sans", sans-serif; color: #E6E9EE; margin-top: 6px; }
  .v3 .cap .t b { font-weight: 600; }
  .v3 .tag { position: absolute; left: 64px; bottom: 40px; font: 500 20px/1 "JetBrains Mono", monospace; color: #A7AFBD;
    letter-spacing: .06em; background: rgba(10,13,18,.8); padding: 9px 12px; border-radius: 6px; border: 1px solid #263040; }
  .v3 .log { position: absolute; left: 64px; bottom: 104px; width: 900px; padding: 16px 22px; opacity: 0;
    background: rgba(10,13,18,.92); border: 1px solid #263040; border-radius: 10px; font: 400 22px/1.6 "JetBrains Mono", monospace; color: #8A93A3; }
  .v3 .log .lh { font: 500 18px/1 "JetBrains Mono", monospace; letter-spacing: .12em; text-transform: uppercase; color: #8A93A3; margin-bottom: 10px; }
  .v3 .log .l { white-space: nowrap; opacity: 0; }
  .v3 .log b { font-weight: 500; color: #E6E9EE; }
  .v3 .log .ok b { color: ${C.ok}; } .v3 .log .bad b { color: ${C.bad}; }
  .v3 .log .note { color: #8A93A3; font-style: italic; }
`;

const HELPERS = `
  function neon(sel, at, lap, hold) {
    tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.08, ease: "none" }, at);
    tl.fromTo(sel + " .nb", { strokeDasharray: "100 100", strokeDashoffset: 100 }, { strokeDashoffset: 0, duration: 0.5, ease: "power2.out" }, at);
    tl.fromTo(sel + " .nh", { strokeDasharray: "14 86", strokeDashoffset: 0, opacity: 1 }, { strokeDashoffset: -100, duration: lap, ease: "none" }, at);
    tl.to(sel + " .nh", { opacity: 0, duration: 0.3, ease: "none" }, at + lap - 0.3);
    if (hold != null) tl.to(sel, { opacity: 0, duration: 0.25, ease: "none" }, at + hold);
  }
  function cap(sel, at, end) {
    tl.fromTo(sel, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out" }, at);
    if (end != null) tl.to(sel, { opacity: 0, y: -8, duration: 0.22, ease: "power2.in" }, end - 0.22);
  }
  function camTo(sel, at, dur, s, x, y, ease) { tl.to(sel, { scale: s, x: x, y: y, duration: dur, ease: ease || "power2.inOut" }, at); }
  function curShow(sel, at, x, y) { tl.set(sel, { x: x, y: y }, at); tl.fromTo(sel, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "none" }, at); }
  function curHide(sel, at) { tl.to(sel, { opacity: 0, duration: 0.2, ease: "none" }, at); }
  function curMove(sel, at, dur, x, y) { tl.to(sel, { x: x, y: y, duration: dur, ease: "power2.inOut" }, at); }
  function click(sel, rip, at, x, y) {
    tl.to(sel + " svg", { scale: 0.8, duration: 0.07, ease: "power1.in" }, at - 0.07);
    tl.to(sel + " svg", { scale: 1, duration: 0.12, ease: "power1.out" }, at);
    tl.set(rip, { x: x, y: y }, at);
    tl.fromTo(rip, { scale: 0.3, opacity: 0.85 }, { scale: 1.5, opacity: 0, duration: 0.45, ease: "power2.out" }, at);
  }
`;

const CURSOR = (id) => `
      <div class="ripple" id="${id}-rip"></div>
      <div class="cursor" id="${id}-cur"><svg width="26" height="26" viewBox="0 0 26 26"><path d="M3 2 L3 21 L8.2 16.2 L11.8 24 L15 22.6 L11.5 15 L18.6 15 Z" fill="#fff" stroke="#0A0D12" stroke-width="1.6" stroke-linejoin="round"/></svg></div>`;

function neonSvg(id, [x, y, w, h], color, pad = 6, r = 9) {
  const W = w + 2 * pad, H = h + 2 * pad;
  return `<svg class="neon" id="${id}" width="${W}" height="${H}" style="left:${x - pad}px;top:${y - pad}px;filter:drop-shadow(0 0 3px ${color}) drop-shadow(0 0 10px ${color});"><rect class="nb" x="1.5" y="1.5" width="${W - 3}" height="${H - 3}" rx="${r}" pathLength="100" stroke="${color}"/><rect class="nh" x="1.5" y="1.5" width="${W - 3}" height="${H - 3}" rx="${r}" pathLength="100"/></svg>`;
}
const capDiv = (id, k, t, style = "") => `<div class="cap" id="${id}"${style ? ` style="${style}"` : ""}>${k ? `<div class="k">${k}</div>` : ""}<div class="t">${t}</div></div>`;

// Camera framing: scale s about the top-left corner, putting source point (cx, cy) at
// screen point (sx, sy), clamped so no edge of the frame shows.
function camXY(cx, cy, s, sx = 960, sy = 540) {
  const clamp = (v, lo) => Math.round(Math.min(0, Math.max(lo, v)));
  return { s, x: clamp(sx - s * cx, 1920 * (1 - s)), y: clamp(sy - s * cy, 1080 * (1 - s)) };
}
const center = ([x, y, w, h]) => [x + w / 2, y + h / 2];
const f = (n) => +n.toFixed(3);

function template(id, css, html, js) {
  return `<template>
  <style>${FONTS}${COMMON}${css}
  </style>
  <div id="${id}-root" data-composition-id="${id}" data-width="1920" data-height="1080">
  <div class="v3">
${html}
  </div>
  </div>
  <script>
    (function () {
    const tl = gsap.timeline({ paused: true });
    ${HELPERS}
${js}
    window.__timelines["${id}"] = tl;
    })();
  </script>
</template>
`;
}

// Entry and exit moves on the untimed .shot wrapper.
function entry(sel, kind) {
  switch (kind) {
    case "land": return `tl.fromTo("${sel}", { scale: 1.12, opacity: 0, filter: "blur(10px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: 0.6, ease: "expo.out" }, 0);`;
    case "page": return `tl.fromTo("${sel}", { scale: 1.04, opacity: 0.2 }, { scale: 1, opacity: 1, duration: 0.45, ease: "power3.out" }, 0);`;
    case "whipIn": return `tl.fromTo("${sel}", { x: 1100, filter: "blur(14px)" }, { x: 0, filter: "blur(0px)", duration: 0.45, ease: "power3.out" }, 0);`;
    case "dipIn": return `tl.fromTo("${sel}", { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "none" }, 0);`;
    case "fadeIn": return `tl.fromTo("${sel}", { opacity: 0 }, { opacity: 1, duration: 0.6, ease: "none" }, 0);`;
    default: return "";
  }
}
function exit(sel, kind, dur, origin) {
  switch (kind) {
    case "zoom": return `tl.set("${sel}", { transformOrigin: "${origin}" }, 0);
      tl.to("${sel}", { scale: 7, opacity: 0, filter: "blur(6px)", duration: 0.5, ease: "power3.in" }, ${f(dur - 0.5)});`;
    case "whipLeft": return `tl.to("${sel}", { x: -1100, filter: "blur(14px)", duration: 0.35, ease: "power3.in" }, ${f(dur - 0.35)});`;
    case "dipOut": return `tl.to("${sel}", { opacity: 0, duration: 0.3, ease: "none" }, ${f(dur - 0.3)});`;
    case "clickOut": return `tl.to("${sel}", { scale: 1.03, opacity: 0, duration: 0.25, ease: "power2.in" }, ${f(dur - 0.25)});`;
    case "fadeOut": return `tl.to("${sel}", { opacity: 0, duration: 0.45, ease: "none" }, ${f(dur - 0.45)});`;
    default: return "";
  }
}

// A dashboard clip: media seconds -> local seconds.
const dclip = (start, dur, media, rate = 1, src = DASH) => ({ start, dur, media, rate, src });
const at = (clip, v) => f(clip.start + (v - clip.media) / clip.rate);
const videoTags = (id, clips) => clips.map((c, i) => c.still
  ? `        <img id="${id}-v${i}" class="clip" src="${c.still}" alt="" data-start="${c.start}" data-duration="${c.dur}" data-track-index="0">`
  : `        <video id="${id}-v${i}" class="clip" src="${c.src}" muted playsinline data-start="${c.start}" data-duration="${c.dur}" data-media-start="${c.media}"${c.rate !== 1 ? ` data-playback-rate="${c.rate}"` : ""} data-track-index="0"></video>`).join("\n");

// ---------- dashboard geometry (video px) ----------
const M = {
  camCard: [296, 108, 1128, 708],
  card: [1444, 108, 435, 454],
  plate: [1459, 179, 404, 59],
  bars: [1452, 250, 420, 44],
  cocok: [1452, 300, 200, 44],
  eksekusi: [1662, 300, 200, 44],
  pemilik: [1452, 350, 200, 44],
  latensi: [1662, 350, 200, 44],
  diperbarui: [1452, 401, 250, 22],
  decision: [1444, 452, 435, 110],
  // after the 700 px scroll
  counters: [296, 235, 1582, 131],
  manual: [296, 387, 514, 304],
  health: [830, 387, 514, 194],
  activity: [1364, 387, 514, 668],
  prev: [296, 387, 514, 625],
  navWL: [135, 307], navLog: [135, 254], navMon: [135, 200],
};
const ACT = (x, y, w, h) => [x * 1.1, y * 1.1, w * 1.1, h * 1.1]; // action-log box -> video px
const WL = {
  row79: [300, 528, 1590, 38],
  chip79: [1414, 529, 116, 38],
  toggle: center(ACT(1285.54, 479.0, 105.6, 39.6)),
  editBtn: center(ACT(1604.0, 474.6, 48.4, 48.4)),
  plateField: ACT(653.6, 372.01, 438.4, 39.6),
  save: center(ACT(920.63, 671.99, 171.38, 48.4)),
  dialog: [690, 258, 542, 566],
};
const LOG = {
  decisionCol: [1412, 350, 166, 725],
  rowRun2: ACT(269.2, 454.8, 1438.4, 66.8),
  row1497: ACT(269.2, 388.0, 1438.4, 66.8),
  select: ACT(1157.6, 138.0, 242.0, 39.6), // cursor target (chevron)
  selectBox: [1161, 152, 268, 44], // measured in the 110% footage
  option: ACT(1162.2, 293.2, 233.2, 35.2),
  sheet: [1380, 0, 540, 1080],
  sheetReason: [1424, 362, 452, 82],
  sheetReason1497: [1427, 364, 445, 153],
};

// ================= scenes =================

// 1 · Title (motion graphics). k scales every time.
function sceneTitle(id, dur, k) {
  const css = `
    #${id}-plate { position: absolute; left: 690px; top: 300px; overflow: visible; }
    #${id}-words { position: absolute; left: 0; right: 0; top: 560px; text-align: center; font: 600 78px/1.1 "Space Grotesk", sans-serif; color: #E6E9EE; letter-spacing: -.01em; }
    #${id}-words span { display: inline-block; opacity: 0; margin: 0 .14em; }
    #${id}-sub { position: absolute; left: 0; right: 0; top: 680px; text-align: center; font: 500 32px/1.2 "DM Sans", sans-serif; color: #8A93A3; opacity: 0; }
    #${id}-sub em { font-style: normal; color: ${C.accent}; }
    #${id}-grid { position: absolute; inset: 0; opacity: .5;
      background-image: linear-gradient(#121821 1px, transparent 1px), linear-gradient(90deg, #121821 1px, transparent 1px); background-size: 64px 64px; }`;
  const words = "Automatic License Plate Recognition".split(" ").map((w) => `<span class="${id}-w">${w}</span>`).join(" ");
  const html = `
    <div class="shot" id="${id}-shot">
      <div id="${id}-grid"></div>
      <svg id="${id}-plate" width="540" height="170" viewBox="0 0 540 170">
        <rect id="${id}-po" x="20" y="20" width="500" height="130" rx="14" fill="none" stroke="${C.accent}" stroke-width="3" pathLength="100"/>
        <rect id="${id}-pi" x="34" y="34" width="472" height="102" rx="8" fill="none" stroke="#263040" stroke-width="1.5"/>
        <g id="${id}-br" fill="none" stroke="#E6E9EE" stroke-width="4" stroke-linecap="round">
          <path d="M2 30 V2 H30"/><path d="M510 2 H538 V30"/><path d="M538 140 V168 H510"/><path d="M30 168 H2 V140"/>
        </g>
      </svg>
      <div id="${id}-words">${words}</div>
      <div id="${id}-sub">Camera-based gate access <em>·</em> prototype</div>
    </div>`;
  const T = (t) => f(t * k);
  const js = `
    ${entry(`#${id}-shot`, "fadeIn")}
    tl.fromTo("#${id}-po", { strokeDasharray: "100 100", strokeDashoffset: 100 }, { strokeDashoffset: 0, duration: ${T(0.9)}, ease: "power2.inOut" }, ${T(0.15)});
    tl.fromTo("#${id}-br", { scale: 1.35, opacity: 0, transformOrigin: "270px 85px" }, { scale: 1, opacity: 1, duration: ${T(0.45)}, ease: "back.out(2)" }, ${T(0.95)});
    tl.fromTo(".${id}-w", { opacity: 0, y: 24, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: ${T(0.5)}, ease: "power3.out", stagger: ${T(0.16)} }, ${T(1.2)});
    tl.fromTo("#${id}-sub", { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: ${T(0.5)}, ease: "power2.out" }, ${T(2.1)});
    ${exit(`#${id}-shot`, "zoom", dur, "960px 385px")}`;
  return template(id, css, html, js);
}

// 2 · How it works (motion graphics diagram).
function sceneDiagram(id, dur, k) {
  const T = (t) => f(t * k);
  const nodes = [
    { t: 0.3, title: "Camera frame", sub: "Gate camera, 5 fps", art: "cam" },
    { t: 2.6, title: "Vehicle detection", sub: "YOLOv11m", art: "veh" },
    { t: 4.8, title: "Plate detection", sub: "YOLOv11s", art: "plate" },
    { t: 6.8, title: "Plate reading", sub: "PaddleOCR", art: "ocr" },
    { t: 7.9, title: "Whitelist check", sub: "Access server", art: "wl" },
  ];
  const X0 = 90, NW = 300, GAP = 60, TOP = 300;
  const car = `<path d="M60 112 L72 84 Q78 72 92 72 H148 Q162 72 168 84 L180 112 Q190 114 190 124 V138 H50 V124 Q50 114 60 112 Z" fill="#1B2330" stroke="#8A93A3" stroke-width="2"/><circle cx="82" cy="140" r="11" fill="#0A0D12" stroke="#8A93A3" stroke-width="2"/><circle cx="158" cy="140" r="11" fill="#0A0D12" stroke="#8A93A3" stroke-width="2"/><rect x="100" y="118" width="40" height="12" rx="2" fill="#E6E9EE"/>`;
  const arts = {
    cam: `<rect x="20" y="20" width="200" height="140" rx="6" fill="none" stroke="#263040" stroke-width="2"/>${car}<path d="M20 44 V20 H44 M196 20 H220 V44 M220 136 V160 H196 M44 160 H20 V136" fill="none" stroke="#E6E9EE" stroke-width="3"/>`,
    veh: `${car}<rect class="${id}-draw" x="40" y="58" width="160" height="96" rx="4" fill="none" stroke="${C.accent}" stroke-width="3" pathLength="100"/><text x="40" y="50" font-family="JetBrains Mono" font-size="14" fill="${C.accent}">mobil</text>`,
    plate: `<rect x="40" y="60" width="160" height="56" rx="6" fill="#E6E9EE"/><text x="120" y="97" text-anchor="middle" font-family="JetBrains Mono" font-weight="700" font-size="24" fill="#0A0D12">B 1639 TAD</text><rect class="${id}-draw" x="30" y="50" width="180" height="76" rx="6" fill="none" stroke="#E879F9" stroke-width="3" pathLength="100"/>`,
    ocr: `<text id="${id}-ocr" x="120" y="100" text-anchor="middle" font-family="JetBrains Mono" font-weight="700" font-size="34" fill="#E6E9EE">B 1639 TAD</text><text x="120" y="134" text-anchor="middle" font-family="JetBrains Mono" font-size="15" fill="#8A93A3">several matching readings</text>`,
    wl: `<rect x="24" y="66" width="192" height="44" rx="6" fill="#121821" stroke="#263040" stroke-width="2"/><text x="40" y="94" font-family="JetBrains Mono" font-size="17" fill="#E6E9EE">B 1639 TAD</text><circle id="${id}-tick" cx="192" cy="88" r="12" fill="${C.ok}"/><path d="M186 88 L190.5 92.5 L198 84" fill="none" stroke="#0A0D12" stroke-width="3"/>`,
  };
  const css = `
    #${id}-kick { position: absolute; left: ${X0}px; top: 150px; font: 500 22px/1 "JetBrains Mono", monospace; letter-spacing: .14em; color: ${C.accent}; }
    #${id}-head { position: absolute; left: ${X0}px; top: 190px; font: 600 48px/1.1 "Space Grotesk", sans-serif; color: #E6E9EE; }
    .${id}-node { position: absolute; top: ${TOP}px; width: ${NW}px; height: 330px; border: 1px solid #263040; border-radius: 14px; background: #121821; opacity: 0; }
    .${id}-node svg { position: absolute; left: 30px; top: 24px; }
    .${id}-node .nt { position: absolute; left: 24px; top: 222px; font: 600 27px/1.15 "Space Grotesk", sans-serif; color: #E6E9EE; }
    .${id}-node .ns { position: absolute; left: 24px; top: 262px; font: 500 21px/1.2 "JetBrains Mono", monospace; color: ${C.accent}; }
    .${id}-link { position: absolute; top: ${TOP + 165}px; height: 2px; width: ${GAP}px; background: ${C.accent}; transform-origin: 0 50%; transform: scaleX(0); }
    #${id}-out { position: absolute; left: 0; right: 0; top: 720px; text-align: center; }
    .${id}-chip { display: inline-block; margin: 0 14px; padding: 12px 22px; border-radius: 999px; font: 600 26px/1 "DM Sans", sans-serif; opacity: 0; }`;
  const nodeHtml = nodes.map((n, i) => `
      <div class="${id}-node" id="${id}-n${i}" style="left:${X0 + i * (NW + GAP)}px"><svg width="240" height="180" viewBox="0 0 240 180">${arts[n.art]}</svg><div class="nt">${n.title}</div><div class="ns">${n.sub}</div></div>`).join("")
    + nodes.slice(1).map((n, i) => `<div class="${id}-link" id="${id}-k${i}" style="left:${X0 + (i + 1) * NW + i * GAP}px"></div>`).join("");
  const html = `
    <div class="shot" id="${id}-shot">
      <div id="${id}-kick">HOW IT WORKS</div>
      <div id="${id}-head">Each frame, three models, then the whitelist</div>
      ${nodeHtml}
      <div id="${id}-out">
        <span class="${id}-chip" id="${id}-o0" style="background:rgba(34,197,94,.14);color:${C.ok};border:1px solid ${C.ok}">Diterima</span>
        <span class="${id}-chip" id="${id}-o1" style="background:rgba(239,68,68,.14);color:${C.bad};border:1px solid ${C.bad}">Ditolak</span>
        <span class="${id}-chip" id="${id}-o2" style="background:rgba(245,158,11,.14);color:${C.warn};border:1px solid ${C.warn}">Perlu verifikasi manual</span>
      </div>
    </div>`;
  let js = `
    ${entry(`#${id}-shot`, "land")}
    tl.fromTo("#${id}-kick, #${id}-head", { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: ${T(0.4)}, ease: "power2.out", stagger: ${T(0.1)} }, ${T(0.1)});`;
  nodes.forEach((n, i) => {
    js += `
    tl.fromTo("#${id}-n${i}", { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: ${T(0.45)}, ease: "power3.out" }, ${T(n.t)});`;
    if (i > 0) js += `
    tl.to("#${id}-k${i - 1}", { scaleX: 1, duration: ${T(0.3)}, ease: "power2.out" }, ${T(n.t - 0.25)});`;
  });
  js += `
    tl.fromTo("#${id}-n1 .${id}-draw", { strokeDasharray: "100 100", strokeDashoffset: 100 }, { strokeDashoffset: 0, duration: ${T(0.6)}, ease: "power2.out" }, ${T(2.9)});
    tl.fromTo("#${id}-n2 .${id}-draw", { strokeDasharray: "100 100", strokeDashoffset: 100 }, { strokeDashoffset: 0, duration: ${T(0.6)}, ease: "power2.out" }, ${T(5.1)});
    tl.fromTo("#${id}-ocr", { opacity: 0, scaleX: 1.25, transformOrigin: "120px 90px" }, { opacity: 1, scaleX: 1, duration: ${T(0.7)}, ease: "power3.out" }, ${T(7.0)});
    tl.fromTo("#${id}-tick", { scale: 0, transformOrigin: "192px 88px" }, { scale: 1, duration: ${T(0.3)}, ease: "back.out(2.5)" }, ${T(8.2)});
    tl.fromTo(".${id}-chip", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: ${T(0.35)}, ease: "power2.out", stagger: ${T(0.12)} }, ${T(8.4)});
    ${exit(`#${id}-shot`, "zoom", dur, `${X0 + 2 * (NW + GAP) + NW / 2}px ${TOP + 110}px`)}`;
  return template(id, css, html, js);
}

// 3 · Real output: plate confirmed. m0 = media start in annotated-run1 (5 fps, upscaled to 30 fps).
function scenePlate(id, dur, m0) {
  const L = (src) => f(src - m0);
  // Magenta OCR box (plate box and its label) tracked in annotated-run1, ×1.25 for the 1280 px panel.
  const track = [[12.9, 400, 300, 145, 53], [14.3, 400, 300, 145, 51], [14.9, 406, 306, 145, 51], [15.3, 412, 312, 143, 51],
    [15.7, 420, 320, 143, 55], [16.3, 446, 346, 145, 57], [16.7, 472, 366, 143, 61], [17.1, 500, 388, 143, 67],
    [17.5, 530, 412, 143, 71], [17.9, 572, 442, 147, 79]].filter((p) => p[0] >= m0 - 0.01 || p === undefined);
  const first = [[12.9, 400, 300, 145, 53], ...track].filter((p) => p[0] <= m0 + 0.01).pop();
  const pts = [[m0, first[1], first[2]], ...track.filter((p) => p[0] > m0)].map((p) => ({ t: L(p[0]), x: p[1] * 1.25, y: p[2] * 1.25 }));
  const css = `
    #${id}-frame { position: absolute; left: 80px; top: 150px; width: 1280px; height: 720px; overflow: hidden; border-radius: 14px; border: 1px solid #263040; background: #000; }
    #${id}-pf { position: absolute; left: 0; top: 0; width: 1280px; height: 720px; transform-origin: 0 0; }
    #${id}-pf video { position: absolute; left: 0; top: 0; width: 1280px; height: 720px; }
    #${id}-lock { left: 0; top: 0; }
    #${id}-kick { position: absolute; left: 80px; top: 92px; font: 500 22px/1 "JetBrains Mono", monospace; letter-spacing: .14em; color: ${C.accent}; }
    #${id}-panel { position: absolute; left: 1410px; top: 150px; width: 440px; }
    #${id}-p1 { font: 500 24px/1.3 "DM Sans", sans-serif; color: #8A93A3; opacity: 0; }
    #${id}-plate { margin-top: 14px; padding: 18px 0; border-radius: 12px; border: 1px solid #263040; background: #121821; text-align: center;
      font: 700 54px/1 "JetBrains Mono", monospace; color: #E6E9EE; letter-spacing: .06em; opacity: 0; position: relative; }
    #${id}-plate span { opacity: 0; }
    .${id}-row { display: flex; justify-content: space-between; margin-top: 18px; padding-bottom: 14px; border-bottom: 1px solid #263040;
      font: 500 26px/1.2 "DM Sans", sans-serif; color: #8A93A3; opacity: 0; }
    .${id}-row b { font: 600 28px/1.2 "JetBrains Mono", monospace; color: #E6E9EE; }
    #${id}-pn { left: -10px; top: 40px; }
    #${id}-t1 { position: absolute; left: 1410px; top: 690px; width: 440px; font: 500 22px/1.45 "DM Sans", sans-serif; color: #8A93A3; opacity: 0; }`;
  const chars = "B 1639 TAD".split("").map((c) => `<span>${c === " " ? "&nbsp;" : c}</span>`).join("");
  const html = `
    <div class="shot" id="${id}-shot">
      <div id="${id}-kick">REAL OUTPUT · ALPR WORKER</div>
      <div id="${id}-frame"><div id="${id}-pf">
        <video id="${id}-v" class="clip" src="assets/capture110/annotated-run1.mp4" muted playsinline data-start="0" data-duration="${dur}" data-media-start="${m0}" data-track-index="0"></video>
        ${neonSvg(`${id}-lock`, [0, 0, 186, 74], C.cyan, 6, 6)}
      </div></div>
      <div id="${id}-panel">
        <div id="${id}-p1">Confirmed plate · passage #1751</div>
        <div id="${id}-plate">${chars}</div>
        <div class="${id}-row" id="${id}-r1">Matching readings <b>5</b></div>
        <div class="${id}-row" id="${id}-r2">OCR confidence <b>99%</b></div>
        <div class="${id}-row" id="${id}-r3">Detection confidence <b>77%</b></div>
      </div>
      <div id="${id}-t1">Confirmed when the car crosses the yellow approach line.</div>
      <div class="tag">TEST CLIP · phone recording at a parking gate · not live NVR &nbsp;|&nbsp; SYSTEM CAPTURE · ALPR worker output, 5 fps</div>
    </div>`;
  const punch = L(14.5), cross = L(18.1);
  const pc = (p) => ({ cx: p.x + 93, cy: p.y + 40 });
  const camAt = (p, s = 2) => { const { cx, cy } = pc(p); return { x: Math.round(Math.min(0, Math.max(1280 * (1 - s), 640 - s * cx))), y: Math.round(Math.min(0, Math.max(720 * (1 - s), 360 - s * cy))) }; };
  let js = `
    ${entry(`#${id}-shot`, "land")}
    tl.fromTo("#${id}-kick", { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "none" }, 0.2);
    tl.set("#${id}-lock", { x: ${pts[0].x}, y: ${pts[0].y} }, 0);`;
  pts.slice(1).forEach((p, i) => {
    js += `
    tl.to("#${id}-lock", { x: ${p.x}, y: ${p.y}, duration: ${f(p.t - pts[i].t)}, ease: "none" }, ${pts[i].t});`;
  });
  // Slow push, then a hard punch-in that follows the plate.
  const p0 = pts.find((p) => p.t >= punch) || pts[0];
  const c0 = camAt(p0);
  js += `
    tl.fromTo("#${id}-pf", { scale: 1 }, { scale: 1.06, x: -38, y: -22, duration: ${f(Math.max(0.3, punch - 0.1))}, ease: "none" }, 0);
    tl.to("#${id}-pf", { scale: 2, x: ${c0.x}, y: ${c0.y}, duration: 0.22, ease: "power4.out" }, ${punch});
    neon("#${id}-lock", ${f(punch + 0.1)}, 1.2);`;
  const follow = pts.filter((p) => p.t > punch + 0.25 && p.t <= cross - 0.3);
  let prev = punch + 0.22;
  follow.forEach((p) => { const c = camAt(p); js += `
    tl.to("#${id}-pf", { x: ${c.x}, y: ${c.y}, duration: ${f(p.t - prev)}, ease: "none" }, ${f(prev)});`; prev = p.t; });
  js += `
    tl.to("#${id}-pf", { scale: 1, x: 0, y: 0, duration: 0.7, ease: "power3.inOut" }, ${f(cross - 0.3)});
    tl.to("#${id}-lock", { opacity: 0, duration: 0.2, ease: "none" }, ${f(cross - 0.1)});
    tl.fromTo("#${id}-p1", { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }, ${f(cross)});
    tl.fromTo("#${id}-plate", { opacity: 0 }, { opacity: 1, duration: 0.15, ease: "none" }, ${f(cross + 0.1)});
    tl.fromTo("#${id}-plate span", { opacity: 0 }, { opacity: 1, duration: 0.01, ease: "none", stagger: 0.05 }, ${f(cross + 0.2)});
    tl.fromTo(".${id}-row", { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", stagger: 0.18 }, ${f(cross + 0.7)});
    tl.fromTo("#${id}-t1", { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "none" }, ${f(Math.min(cross + 1.4, dur - 1.0))});
    ${exit(`#${id}-shot`, "whipLeft", dur)}`;
  return template(id, css, html, js);
}

// Generic dashboard scene: clips, camera keys, neons, captions, cursor, logs.
// spec: { clips, cams: [{t, d, s, x, y, ease}], neons: [{box, color, t, lap, hold}], caps: [{k, t, at, end, style}],
//         cursor: [{op: 'show'|'move'|'click'|'hide', t, x, y, d}], log: {head, lines:[{t, html, cls}], at, end}, tag, entry, exit }
function sceneDash(id, dur, spec) {
  const css = spec.css || "";
  const neons = (spec.neons || []).map((n, i) => neonSvg(`${id}-n${i}`, n.box, n.color || C.accent, n.pad ?? 6, n.r ?? 9)).join("\n        ");
  const caps = (spec.caps || []).map((c, i) => capDiv(`${id}-c${i}`, c.k, c.t, c.style)).join("\n      ");
  const log = spec.log ? `<div class="log" id="${id}-log"${spec.log.style ? ` style="${spec.log.style}"` : ""}><div class="lh">${spec.log.head}</div>${spec.log.lines.map((l, i) => `<div class="l ${l.cls || ""}" id="${id}-l${i}">${l.html}</div>`).join("")}</div>` : "";
  const html = `
    <div class="shot" id="${id}-shot">
      <div class="cam" id="${id}-cam">
${videoTags(id, spec.clips)}
        ${neons}${spec.cursor ? CURSOR(id) : ""}
      </div>
      ${caps}
      ${log}
      <div class="tag">${spec.tag || TAG_DASH}</div>
    </div>`;
  let js = `
    ${entry(`#${id}-shot`, spec.entry)}
    tl.set("#${id}-cam", { scale: ${spec.cam0?.s ?? 1}, x: ${spec.cam0?.x ?? 0}, y: ${spec.cam0?.y ?? 0} }, 0);`;
  for (const c of spec.cams || []) js += `
    ${c.cut ? `tl.set("#${id}-cam", { scale: ${c.s}, x: ${c.x}, y: ${c.y} }, ${f(c.t)});` : `camTo("#${id}-cam", ${f(c.t)}, ${f(c.d)}, ${c.s}, ${c.x}, ${c.y}${c.ease ? `, "${c.ease}"` : ""});`}`;
  (spec.neons || []).forEach((n, i) => { js += `
    neon("#${id}-n${i}", ${f(n.t)}, ${n.lap ?? 1.1}, ${n.hold != null ? f(n.hold) : "null"});`; });
  (spec.caps || []).forEach((c, i) => { js += `
    cap("#${id}-c${i}", ${f(c.at)}, ${c.end != null ? f(c.end) : "null"});`; });
  for (const c of spec.cursor || []) {
    const cur = `#${id}-cur`, rip = `#${id}-rip`;
    if (c.op === "show") js += `\n    curShow("${cur}", ${f(c.t)}, ${Math.round(c.x)}, ${Math.round(c.y)});`;
    if (c.op === "move") js += `\n    curMove("${cur}", ${f(c.t)}, ${f(c.d)}, ${Math.round(c.x)}, ${Math.round(c.y)});`;
    if (c.op === "click") js += `\n    click("${cur}", "${rip}", ${f(c.t)}, ${Math.round(c.x)}, ${Math.round(c.y)});`;
    if (c.op === "hide") js += `\n    curHide("${cur}", ${f(c.t)});`;
  }
  if (spec.log) {
    js += `
    tl.fromTo("#${id}-log", { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }, ${f(spec.log.at)});`;
    spec.log.lines.forEach((l, i) => { js += `
    tl.fromTo("#${id}-l${i}", { opacity: 0 }, { opacity: 1, duration: 0.08, ease: "none" }, ${f(l.t)});`; });
    if (spec.log.end != null) js += `
    tl.to("#${id}-log", { opacity: 0, duration: 0.25, ease: "none" }, ${f(spec.log.end - 0.25)});`;
  }
  js += `
    ${exit(`#${id}-shot`, spec.exit, dur)}`;
  return template(id, css, html, js);
}

// Click a point with a cursor that arrives `lead` seconds earlier from `from`.
function clickPath(from, to, tClick, lead = 0.7) {
  return [{ op: "move", t: tClick - lead, d: lead - 0.1, x: to[0], y: to[1] }, { op: "click", t: tClick, x: to[0], y: to[1] }];
}
const CAMS = (box, s, sx, sy) => camXY(...center(box), s, sx, sy);
const chipCam = (box) => CAMS(box, 2.05, 1360, 560);
const logLines = (rows) => rows.map(([tm, txt, cls]) => ({ tm, txt, cls }));

// Real log lines (worker.log, controller.log of capture/session-110b; local time UTC+8).
const LOGS = {
  1750: [["03:38:34.551", "POST /api/v1/passages/1750/snapshot <b>201 Created</b>"], ["03:38:34.566", "POST /api/v1/passages/1750/confirmed-plate <b>200 OK</b>"],
    ["03:38:35.539", "SIMULATED display: <b>B 1639 TAD / DITERIMA</b>", "ok"], ["03:38:35.621", "<b>SIMULATED opening for passage 1750</b>", "ok"]],
  1752: [["03:39:30.764", "POST /api/v1/passages/1752/snapshot <b>201 Created</b>"], ["03:39:30.778", "POST /api/v1/passages/1752/confirmed-plate <b>200 OK</b>"],
    ["03:39:31.524", "SIMULATED display: <b>B 1639 TAD / DITOLAK</b>", "bad"]],
  1754: [["03:40:22.355", "POST /api/v1/passages/1754/snapshot <b>201 Created</b>"], ["03:40:22.371", "POST /api/v1/passages/1754/confirmed-plate <b>200 OK</b>"],
    ["03:40:22.901", "SIMULATED display: <b>B 1639 TAD / DITOLAK</b>", "bad"]],
};
function logSpec(pid, at, gaps, noGate, end) {
  const rows = LOGS[pid];
  const lines = rows.map(([tm, txt, cls], i) => ({ t: at + 0.25 + gaps[i], html: `${tm} ${txt}`, cls }));
  if (noGate) lines.push({ t: at + 0.25 + gaps[rows.length], html: `<span class="note">no gate command for passage ${pid}</span>` });
  return { head: `Worker and gate controller log · passage ${pid}`, lines, at, end, style: "left:64px;bottom:104px;" };
}

// 4 · Monitor tour (standalone, 25.4 s).
function sceneTour(id) {
  const dur = 25.4;
  const a = dclip(0, 3.4, 21.8), b = dclip(3.4, 14.5, 25.2, 0.36), c = dclip(17.9, 2.7, 30.2);
  // Perlintasan sebelumnya is on screen only 33.17-33.67 s (while passage 1751 is read): slowed to stay readable.
  const c2 = dclip(20.6, 3.0, 33.1, 0.17), c3 = dclip(23.6, 1.8, 33.7);
  const dec = at(a, 23.94); // decision appears
  const chips = [
    { box: M.plate, t: 3.6, k: "Perlintasan saat ini · B 1639 TAD", tx: "Current passage · the confirmed plate" },
    { box: M.bars, t: 4.6, k: "OCR · Deteksi", tx: "Reading and detection confidence" },
    { box: M.cocok, t: 6.0, k: "Pembacaan cocok · 6 frame", tx: "Matching readings before the plate is confirmed" },
    { box: M.pemilik, t: 7.4, k: "Pemilik terdaftar", tx: "Owner from the whitelist" },
    { box: M.eksekusi, t: 8.5, k: "Eksekusi gerbang · Dilaksanakan", tx: "Gate command status" },
    { box: [1452, 350, 420, 74], t: 9.7, k: "Latensi perlintasan · Diperbarui", tx: "Time from line crossing to decision · last update" },
  ];
  const cams = [{ t: 0, d: 0.01, cut: true, ...CAMS(M.camCard, 1.08, 900, 520) }];
  const capStyle = "left:64px;bottom:auto;top:330px;max-width:720px;";
  const caps = [{ k: "Video kamera langsung", t: "Live camera view · approach line and tracked vehicle", at: 0.5, end: 3.4, style: "left:64px;bottom:104px;" }];
  const neons = [{ box: M.camCard, t: 0.5, lap: 1.4, hold: 3.1 }];
  chips.forEach((ch, i) => {
    const end = i < chips.length - 1 ? chips[i + 1].t : 11.4;
    cams.push({ t: ch.t - 0.35, d: 0.6, ...chipCam(ch.box) });
    neons.push({ box: ch.box, t: ch.t, lap: 0.9, hold: end - ch.t - 0.05, pad: 4, r: 6 });
    caps.push({ k: ch.k, t: ch.tx, at: ch.t, end, style: capStyle });
  });
  // Decision card (vo-5 at 34.0 = local 11.4).
  cams.push({ t: 11.1, d: 0.6, ...CAMS(M.card, 1.75, 1350, 470) });
  neons.push({ box: M.decision, color: C.ok, t: 11.5, lap: 1.3, hold: 6.2 });
  caps.push({ k: "Keputusan akses · Akses Diterima", t: "Registered and active → <b style=\"color:#22C55E\">Diterima</b>", at: 11.5, end: 17.8, style: "left:64px;bottom:auto;top:150px;max-width:760px;" });
  const log = logSpec(1750, 12.4, [0, 0.015, 0.99, 1.07], false, 17.8);
  // Scroll down (17.9 on): counters, Kesehatan Sistem, Aktivitas Terkini.
  cams.push({ t: 17.75, d: 0.5, s: 1, x: 0, y: 0 });
  const low = [
    { box: M.counters, t: 19.5, end: 21.3, k: "Perlintasan hari ini · Akses ditolak · Latensi", tx: "Live counters for today", kk: 1, st: "left:64px;bottom:auto;top:470px;max-width:780px;" },
    { box: M.prev, t: 21.3, end: 23.6, k: "Perlintasan sebelumnya · #1750", tx: "Previous passage, kept while the next one is read", st: "left:860px;bottom:auto;top:560px;max-width:620px;" },
    { box: M.activity, t: 23.6, end: dur - 0.6, k: "Kesehatan Sistem · Aktivitas Terkini", tx: "Worker status · earlier passages and decisions", st: "left:64px;bottom:auto;top:720px;max-width:760px;" },
  ];
  low.forEach((l) => { neons.push({ box: l.box, t: l.t, lap: 1.0, hold: l.end - l.t - 0.05 }); caps.push({ k: l.k, t: l.tx, at: l.t, end: l.end, style: l.st }); });
  const cursor = [{ op: "show", t: 17.95, x: 1120, y: 760 }, { op: "move", t: at(c, 30.45), d: 1.9, x: 1120, y: 790 },
    ...clickPath([1120, 790], M.navWL, dur - 0.4, 0.9)];
  return sceneDash(id, dur, { clips: [a, b, c, c2, c3], cams, neons, caps, cursor, log, entry: "whipIn", exit: "clickOut",
    css: `#${id}-log { bottom: 104px; }` });
}

// 4 (deck) · Quick monitor tour, 8 s.
function sceneTourDeck(id) {
  const dur = 8;
  const a = dclip(0, 1.2, 22.8), b = dclip(1.2, 4.4, 24.2), c = dclip(5.6, 1.2, 30.4, 1.6), c2 = dclip(6.8, 1.2, 33.15, 0.25);
  const capStyle = "left:64px;bottom:auto;top:330px;max-width:720px;";
  const chips = [
    { box: M.plate, t: 1.4, k: "Perlintasan saat ini", tx: "The confirmed plate" },
    { box: M.bars, t: 2.15, k: "OCR · Deteksi", tx: "Reading and detection confidence" },
    { box: M.cocok, t: 2.9, k: "Pembacaan cocok", tx: "Matching readings" },
    { box: [1452, 350, 420, 74], t: 3.65, k: "Latensi perlintasan", tx: "Line crossing to decision" },
  ];
  const cams = [{ t: 0, d: 0.01, cut: true, s: 1, x: 0, y: 0 }];
  const neons = [], caps = [];
  chips.forEach((ch, i) => {
    const end = i < chips.length - 1 ? chips[i + 1].t : 4.4;
    cams.push({ t: ch.t - 0.3, d: 0.4, ...chipCam(ch.box) });
    neons.push({ box: ch.box, t: ch.t, lap: 0.7, hold: end - ch.t - 0.05, pad: 4, r: 6 });
    caps.push({ k: ch.k, t: ch.tx, at: ch.t, end, style: capStyle });
  });
  cams.push({ t: 4.2, d: 0.4, ...CAMS(M.card, 1.75, 1350, 470) });
  neons.push({ box: M.decision, color: C.ok, t: 4.45, lap: 0.9, hold: 1.1 });
  caps.push({ k: "Akses Diterima", t: "Registered and active → <b style=\"color:#22C55E\">Diterima</b>", at: 4.45, end: 5.6, style: "left:64px;bottom:auto;top:150px;max-width:760px;" });
  cams.push({ t: 5.6, d: 0.01, cut: true, s: 1, x: 0, y: 0 });
  neons.push({ box: M.prev, t: 6.85, lap: 0.8, hold: dur - 6.95 });
  caps.push({ k: "Perlintasan sebelumnya · Aktivitas Terkini", t: "The previous passage and recent activity", at: 6.85, end: dur - 0.05, style: "left:860px;bottom:auto;top:560px;max-width:620px;" });
  const cursor = [{ op: "show", t: 5.65, x: 1120, y: 760 }, { op: "move", t: at(c, 30.45), d: 1.2, x: 1120, y: 790 }];
  return sceneDash(id, dur, { clips: [a, b, c, c2], cams, neons, caps, cursor, entry: "whipIn", exit: "dipOut" });
}

// 5 · Whitelist: Aktif -> Nonaktif. Still frame first (the page is static), then the live clip.
function sceneWhitelistOff(id, dur, stillDur) {
  const still = { still: "assets/capture110/stills/wl-52.9.jpg", start: 0, dur: stillDur };
  const v = dclip(stillDur, dur - stillDur, 52.9);
  const tClick = at(v, 54.14), tFlip = at(v, 54.2);
  const rowCam = CAMS(WL.row79, 1.55, 900, 560);
  const short = dur < 6;
  return sceneDash(id, dur, {
    clips: [still, v],
    cams: short ? [{ t: 0.15, d: 0.6, ...rowCam }] : [{ t: 1.7, d: 0.9, ...rowCam }],
    neons: [{ box: WL.chip79, color: C.ok, t: tClick - (short ? 0.7 : 1.0), lap: 0.8, hold: (short ? 0.7 : 1.0) - 0.05, pad: 5, r: 8 },
      { box: WL.chip79, color: C.bad, t: tFlip + 0.12, lap: 0.9, hold: dur - tFlip - 0.5, pad: 5, r: 8 }],
    caps: short
      ? [{ k: "Whitelist Kendaraan · Aktif → Nonaktif", t: "Deactivate the plate, then run the clip again", at: 0.3, end: dur }]
      : [{ k: "Whitelist Kendaraan", t: "Registered plates and their status", at: 0.5, end: 2.6 },
        { k: "#79 · B 1639 TAD · Aktif → Nonaktif", t: "Deactivate the plate · then run the clip again", at: 2.8, end: dur }],
    cursor: [{ op: "show", t: tClick - 1.3, x: 1150, y: 760 }, ...clickPath([1150, 760], WL.toggle, tClick, 1.1), { op: "move", t: tClick + 0.4, d: 0.6, x: 1560, y: 640 }],
    entry: "page", exit: "dipOut",
  });
}

// 6 / 8 · A rejected run on the monitor.
function sceneReject(id, dur, o) {
  const v = dclip(0, dur, o.media);
  const dec = at(v, o.decisionAt);
  const cardCam = CAMS([1444, 300, 435, 262], 1.9, 1340, 560);
  const cursor = o.exitClick ? [{ op: "show", t: dur - 1.5, x: 1100, y: 760 }, ...clickPath([1100, 760], M.navLog, dur - 0.35, 1.1)] : null;
  const cams = [{ t: 0.25, d: 0.7, ...cardCam }];
  if (o.exitClick) cams.push({ t: dur - 1.9, d: 0.6, s: 1, x: 0, y: 0 });
  return sceneDash(id, dur, {
    clips: [v], cams,
    neons: [{ box: M.decision, color: C.bad, t: dec + 0.7, lap: 1.2, hold: (o.exitClick ? dur - 2.0 : dur - 0.5) - dec - 0.7 },
      { box: M.pemilik, color: C.accent, t: dec + 1.3, lap: 0.9, hold: (o.exitClick ? dur - 2.0 : dur - 0.5) - dec - 1.3, pad: 4, r: 6 }],
    caps: [{ k: o.k, t: o.t, at: dec + 0.7, end: o.exitClick ? dur - 1.9 : dur, style: "left:64px;bottom:auto;top:150px;max-width:780px;" },
      ...(o.extra ? [{ k: null, t: o.extra, at: o.extraAt, end: dur, style: "left:64px;bottom:auto;top:420px;max-width:780px;" }] : [])],
    log: o.log ? logSpec(o.pid, dec + 1.2, o.gaps, true, o.exitClick ? dur - 1.9 : null) : null,
    cursor, entry: o.entry, exit: o.exit,
  });
}

// 7 · Whitelist: plate edited (standalone).
function sceneEdit(id) {
  const dur = 6.5;
  const v = dclip(0, dur, 103.2);
  const tOpen = at(v, 104.70), tField = at(v, 105.59), tSave = at(v, 107.55);
  return sceneDash(id, dur, {
    clips: [v],
    cams: [{ t: tOpen + 0.15, d: 0.6, ...CAMS(WL.dialog, 1.45, 960, 560) }, { t: tSave + 0.5, d: 0.7, s: 1, x: 0, y: 0 }],
    neons: [{ box: WL.plateField, color: C.accent, t: tField + 0.1, lap: 1.0, hold: tSave - tField - 0.2, pad: 5, r: 8 }],
    caps: [{ k: "Ubah Kendaraan · Nomor Pelat", t: "B 1639 TAD → <b>B 1639 TAX</b> · the clip's plate is no longer listed", at: tField + 0.2, end: dur, style: "left:1380px;bottom:auto;top:150px;max-width:480px;" }],
    cursor: [{ op: "show", t: 0.4, x: 1500, y: 700 }, ...clickPath([1500, 700], WL.editBtn, tOpen, 0.9), ...clickPath(WL.editBtn, center(WL.plateField), tField, 0.7),
      ...clickPath(center(WL.plateField), WL.save, tSave, 0.8)],
    entry: "whipIn", exit: "dipOut",
  });
}

// 9 · Access log and manual verification.
function sceneLog(id, dur, o) {
  const A = dclip(0, o.splitAt, o.mediaA), B = dclip(o.splitAt, dur - o.splitAt, 160.9 + (o.mediaBShift || 0));
  const tRow = at(A, 155.55), tSheet = at(A, 156.0), tSel = at(B, 161.37), tOpt = at(B, 161.63), t1497 = at(B, 163.70), tS2 = at(B, 164.2);
  const sheetCam = { s: 1.45, x: Math.round(1920 * (1 - 1.45)), y: 0 };
  const full = o.full;
  const caps = [];
  if (full) caps.push({ k: "Log Akses · Keputusan akses", t: "Every passage stored · snapshot, decision, latency", at: 0.5, end: tSheet + 0.2 });
  caps.push({ k: "#1753 · Ditolak · Pelat terdaftar tetapi status nonaktif", t: full ? "Snapshot, decision, reason, confidence, owner and latency" : "Every passage stored · snapshot, decision, latency", at: tSheet + 0.4, end: o.splitAt, style: "max-width:820px;" });
  caps.push({ k: "Keputusan akses · Perlu verifikasi manual", t: "Passages the system did not decide", at: tOpt + 0.25, end: tS2 });
  caps.push({ k: "#1497 · Pembacaan pelat saling bertentangan", t: "Conflicting plate readings → no automatic decision · flagged for an officer to check", at: tS2 + 0.3, end: dur, style: "max-width:820px;" });
  return sceneDash(id, dur, {
    clips: [A, B],
    cams: [{ t: tSheet - 0.05, d: 0.6, ...sheetCam }, { t: o.splitAt, d: 0.01, cut: true, s: 1, x: 0, y: 0 }, { t: tS2 - 0.05, d: 0.6, ...sheetCam }],
    neons: [
      ...(full ? [{ box: LOG.decisionCol, color: C.accent, t: 0.6, lap: 1.2, hold: tRow - 0.75 }] : []),
      { box: LOG.sheetReason, color: C.bad, t: tSheet + 0.6, lap: 1.0, hold: o.splitAt - tSheet - 0.7 },
      { box: LOG.selectBox, color: C.accent, t: tOpt + 0.2, lap: 0.8, hold: t1497 - tOpt - 0.3, pad: 5, r: 8 },
      { box: LOG.sheetReason1497, color: C.warn, t: tS2 + 0.6, lap: 1.3, hold: dur - tS2 - 0.9 },
    ],
    caps,
    cursor: [{ op: "show", t: Math.max(0.2, tRow - 1.0), x: 700, y: 760 }, ...clickPath([700, 760], [820, center(LOG.rowRun2)[1]], tRow, Math.min(0.8, tRow - Math.max(0.2, tRow - 1.0) - 0.05)), { op: "hide", t: tRow + 0.3 },
      { op: "show", t: o.splitAt, x: 1100, y: 420 }, ...clickPath([1100, 420], center(LOG.select), tSel, Math.min(0.35, tSel - o.splitAt - 0.05)), ...clickPath(center(LOG.select), center(LOG.option), tOpt, 0.22),
      ...clickPath(center(LOG.option), [820, center(LOG.row1497)[1]], t1497, 0.9), { op: "hide", t: t1497 + 0.3 }],
    entry: "page", exit: "fadeOut",
  });
}

// 10 · Results (motion graphics). Figures from the scored run of 19 Nov 2026.
function sceneResults(id, dur, k) {
  const T = (t) => f(t * k);
  const css = `
    #${id}-kick { position: absolute; left: 140px; top: 170px; font: 500 22px/1 "JetBrains Mono", monospace; letter-spacing: .14em; color: ${C.accent}; }
    #${id}-head { position: absolute; left: 140px; top: 210px; font: 600 52px/1.1 "Space Grotesk", sans-serif; color: #E6E9EE; }
    .${id}-fig { position: absolute; top: 330px; width: 520px; padding: 34px 36px; border: 1px solid #263040; border-radius: 16px; background: #121821; opacity: 0; }
    .${id}-fig .num { font: 600 96px/1 "Space Grotesk", sans-serif; color: #E6E9EE; }
    .${id}-fig .num small { font-size: 48px; color: #8A93A3; }
    .${id}-fig .lab { margin-top: 18px; font: 500 28px/1.3 "DM Sans", sans-serif; color: #E6E9EE; }
    .${id}-fig .sub { margin-top: 8px; font: 500 24px/1.3 "JetBrains Mono", monospace; color: #8A93A3; }
    #${id}-foot { position: absolute; left: 140px; top: 640px; font: 500 22px/1.4 "JetBrains Mono", monospace; color: #8A93A3; opacity: 0; }
    #${id}-close { position: absolute; left: 140px; top: 760px; opacity: 0; }
    #${id}-close .a { font: 600 44px/1.2 "Space Grotesk", sans-serif; color: #E6E9EE; }
    #${id}-close .b { margin-top: 12px; font: 500 28px/1.3 "DM Sans", sans-serif; color: ${C.accent}; }`;
  const html = `
    <div class="shot" id="${id}-shot">
      <div id="${id}-kick">RESULTS · SCORED TEST CLIP</div>
      <div id="${id}-head">Every decision correct</div>
      <div class="${id}-fig" id="${id}-f0" style="left:140px"><div class="num"><span id="${id}-n0">0</span><small> / 3</small></div><div class="lab">Access decisions correct</div><div class="sub">Diterima / Ditolak as expected</div></div>
      <div class="${id}-fig" id="${id}-f1" style="left:700px"><div class="num"><span id="${id}-n1">0</span><small> / 3</small></div><div class="lab">Plates read exactly</div><div class="sub">CER 0%</div></div>
      <div class="${id}-fig" id="${id}-f2" style="left:1260px"><div class="num"><span id="${id}-n2">0</span><small> ms</small></div><div class="lab">Slowest decision</div><div class="sub">Target ≤ 2,000 ms</div></div>
      <div id="${id}-foot">Scored test clip (stand-in footage) · run of 19 Nov 2026 · prototype tested on recorded footage</div>
      <div id="${id}-close"><div class="a">Camera-based gate access, ready for on-site validation</div><div class="b">Next: live NVR footage and on-site gate integration</div></div>
    </div>`;
  const js = `
    ${entry(`#${id}-shot`, "fadeIn")}
    tl.fromTo("#${id}-kick, #${id}-head", { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: ${T(0.45)}, ease: "power2.out", stagger: ${T(0.12)} }, ${T(0.3)});
    tl.fromTo(".${id}-fig", { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: ${T(0.5)}, ease: "power3.out", stagger: ${T(0.25)} }, ${T(0.8)});
    const cnt = [{ v: 0 }, { v: 0 }, { v: 0 }];
    [[3, 1.0], [3, 1.25], [856, 1.5]].forEach(function (p, i) {
      tl.to(cnt[i], { v: p[0], duration: ${T(1.0)}, ease: "power2.out", onUpdate: function () { document.getElementById("${id}-n" + i).textContent = Math.round(cnt[i].v); } }, p[1] * ${k});
    });
    tl.fromTo("#${id}-foot", { opacity: 0 }, { opacity: 1, duration: ${T(0.5)}, ease: "none" }, ${T(3.0)});
    tl.fromTo("#${id}-close", { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: ${T(0.6)}, ease: "power2.out" }, ${T(5.6)});
    tl.to("#${id}-shot", { opacity: 0, duration: 0.8, ease: "none" }, ${f(dur - 0.8)});`;
  return template(id, css, html, js);
}

// ================= cuts =================
const standalone = [
  ["s-title", 5.0, () => sceneTitle("s-title", 5.0, 1)],
  ["s-how", 9.5, () => sceneDiagram("s-how", 9.5, 1)],
  ["s-plate", 8.1, () => scenePlate("s-plate", 8.1, 12.9)],
  ["s-tour", 25.4, () => sceneTour("s-tour")],
  ["s-wloff", 7.5, () => sceneWhitelistOff("s-wloff", 7.5, 3.25)],
  ["s-run2", 7.0, () => sceneReject("s-run2", 7.0, { media: 79.7, decisionAt: 80.16, pid: 1752, gaps: [0, 0.014, 0.76, 1.3],
    k: "Akses Ditolak · Pelat terdaftar tetapi status nonaktif", t: "Registered but <b>Nonaktif</b> → <b style=\"color:#EF4444\">Ditolak</b>", log: true, entry: "dipIn", exit: "whipLeft" })],
  ["s-edit", 6.5, () => sceneEdit("s-edit")],
  ["s-run3", 5.5, () => sceneReject("s-run3", 5.5, { media: 131.5, decisionAt: 131.76, pid: 1754, gaps: [0, 0.016, 0.55, 0.9],
    k: "Akses Ditolak · Pelat tidak terdaftar di whitelist", t: "Not registered → <b style=\"color:#EF4444\">Ditolak</b> · Pemilik terdaftar: Tidak ditemukan", log: true, exitClick: true, entry: "dipIn", exit: "clickOut" })],
  ["s-log", 14.0, () => sceneLog("s-log", 14.0, { splitAt: 6.3, mediaA: 153.6, full: true })],
  ["s-results", 11.0, () => sceneResults("s-results", 11.0, 1)],
];
const deck = [
  ["d-title", 3.0, () => sceneTitle("d-title", 3.0, 0.6)],
  ["d-how", 5.0, () => sceneDiagram("d-how", 5.0, 5 / 9.5)],
  ["d-plate", 6.0, () => scenePlate("d-plate", 6.0, 13.9)],
  ["d-tour", 8.0, () => sceneTourDeck("d-tour")],
  ["d-wloff", 3.0, () => sceneWhitelistOff("d-wloff", 3.0, 0.8)],
  ["d-run2", 3.0, () => sceneReject("d-run2", 3.0, { media: 79.95, decisionAt: 80.16, pid: 1752,
    k: "Akses Ditolak · Pelat terdaftar tetapi status nonaktif", t: "Registered but <b>Nonaktif</b> → <b style=\"color:#EF4444\">Ditolak</b>",
    extra: "Unregistered plates → <b style=\"color:#EF4444\">Ditolak</b>", extraAt: 1.6, entry: "dipIn", exit: "clickOut" })],
  ["d-log", 9.0, () => sceneLog("d-log", 9.0, { splitAt: 3.0, mediaA: 154.9, mediaBShift: 0.1, full: false })],
  ["d-results", 8.0, () => sceneResults("d-results", 8.0, 0.727)],
];

function hosts(list) {
  let t = 0;
  return list.map(([id, d, make]) => {
    fs.writeFileSync(`${OUT}/${id}.html`, make());
    const h = `      <div id="${id}" data-composition-id="${id}" data-composition-src="${OUT}/${id}.html"
        data-start="${f(t)}" data-duration="${d}" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>`;
    t += d;
    return h;
  }).join("\n") + `\n<!-- total ${f(t)} -->`;
}

function root(id, total, hostHtml, audio) {
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <!-- Generated by build-v3.mjs (storyboard v3.1). Edit the generator, not this file. -->
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: 1920px; height: 1080px; overflow: hidden; background: #0A0D12; }
      #${id}-bg { position: absolute; inset: 0; background: #0A0D12; }
    </style>
  </head>
  <body>
    <div id="${id}-rootc" data-composition-id="${id}" data-start="0" data-duration="${total}" data-width="1920" data-height="1080">
      <div id="${id}-bg"></div>
${hostHtml}
${audio}
    </div>
    <script>
      window.__timelines = window.__timelines || {};
      window.__timelines["${id}"] = gsap.timeline({ paused: true });
    </script>
  </body>
</html>
`;
}

// Narration placement (standalone). Durations are read from the files.
const VO = [["vo-1", 0.4], ["vo-2", 5.3], ["vo-3", 14.8], ["vo-4", 23.3], ["vo-5", 34.0], ["vo-6", 40.8], ["vo-7", 48.4],
  ["vo-8", 56.0], ["vo-9", 62.9], ["vo-10", 69.6], ["vo-11", 74.9], ["vo-12", 89.2]];
const voDur = JSON.parse(fs.readFileSync("assets/voice-v3/durations.json", "utf8"));
const sTotal = standalone.reduce((a, s) => a + s[1], 0), dTotal = deck.reduce((a, s) => a + s[1], 0);
VO.forEach(([v, t], i) => { if (i + 1 < VO.length && t + voDur[v] > VO[i + 1][1] - 0.15) throw new Error(`${v} overlaps the next line`); });
const audio = `
      <!-- Narration: the user's cloned voice (OpenVoice V2 on Kokoro af_heart), ../voice/script.json -->
${VO.map(([v, t]) => `      <audio id="a-${v}" class="clip" src="assets/voice-v3/${v}.wav" data-start="${t}" data-duration="${f(voDur[v])}" data-volume="2" data-track-index="3"></audio>`).join("\n")}
      <!-- Music bed and sound effects, pre-mixed under the voice by ../voice/mix-v3.mjs -->
      <audio id="a-bgm" class="clip" src="assets/bgm/bed-v3-ducked.wav" data-start="0" data-duration="${f(sTotal)}" data-volume="2" data-track-index="2"></audio>
      <audio id="a-sfx" class="clip" src="assets/sfx/sfx-v3-bus.wav" data-start="0" data-duration="${f(sTotal)}" data-volume="2" data-track-index="4"></audio>`;

// Only one root may sit in the project folder, so index.html holds the cut being worked on:
//   node build-v3.mjs        -> standalone (default)
//   node build-v3.mjs deck   -> deck cut
const cut = process.argv[2] === "deck" ? "deck" : "standalone";
const sHtml = root("standalone", f(sTotal), hosts(standalone), audio);
const dHtml = root("deck", f(dTotal), hosts(deck), "      <!-- The deck cut is muted: no audio. -->");
fs.writeFileSync("index.html", cut === "deck" ? dHtml : sHtml);
fs.writeFileSync("assets/voice-v3/placement.json", JSON.stringify({ total: f(sTotal), lines: VO.map(([v, t]) => ({ id: v, at: t, dur: voDur[v] })) }, null, 2));
console.log("index.html =", cut, "· standalone", f(sTotal), "s · deck", f(dTotal), "s");
