// Pre-mixes the standalone cut's music bed and sound effects so both stay under the narration.
// Run from video-demo/voice after project/build-v3.mjs (which writes placement.json):
//   node mix-v3.mjs
// Writes project/assets/bgm/bed-v3-ducked.wav and project/assets/sfx/sfx-v3-bus.wav, then
// prints loudness and peak checks against the voice stem.
import { execFileSync } from "node:child_process";
import fs from "node:fs";

const P = "../project/assets";
const TMP = "tmp/mix-v3";
fs.mkdirSync(TMP, { recursive: true });
const ff = (args) => execFileSync("ffmpeg", ["-v", "error", "-y", ...args], { stdio: ["ignore", "pipe", "pipe"] });
import { spawnSync } from "node:child_process";
function require_spawn(cmd, args) { return spawnSync(cmd, args, { encoding: "utf8" }).stderr; }

const place = JSON.parse(fs.readFileSync(`${P}/voice-v3/placement.json`, "utf8"));
const TOTAL = place.total;

// 1. Voice stem, placed as in index.html.
{
  const inputs = place.lines.flatMap((l) => ["-i", `${P}/voice-v3/${l.id}.wav`]);
  const chains = place.lines.map((l, i) => `[${i}]aresample=48000,aformat=channel_layouts=stereo,adelay=${Math.round(l.at * 1000)}:all=1[v${i}]`).join(";");
  const mix = place.lines.map((_, i) => `[v${i}]`).join("") + `amix=inputs=${place.lines.length}:normalize=0,apad,atrim=0:${TOTAL}[o]`;
  ff([...inputs, "-filter_complex", `${chains};${mix}`, "-map", "[o]", "-c:a", "pcm_s16le", `${TMP}/voice-stem.wav`]);
}

function stats(file, extra = []) {
  const e = require_spawn("ffmpeg", ["-hide_banner", "-nostats", ...extra, "-i", file, "-af", "ebur128=peak=true", "-f", "null", "-"]);
  const I = +e.match(/I:\s+(-?[\d.]+) LUFS/g).pop().match(/-?[\d.]+/)[0];
  const pk = +e.match(/Peak:\s+(-?[\d.]+|-inf) dBFS/g).pop().match(/-?[\d.]+|-inf/)[0];
  return { I, pk };
}
const voice = stats(`${TMP}/voice-stem.wav`);
console.log("voice stem", voice);

// 2. Music: loop the 30 s MusicGen clip to the cut's length, level it ~20 LU under the voice,
//    then duck it a further ~8 dB whenever the voice speaks.
{
  const raw = `${P}/bgm/musicgen-raw.wav`;
  const loops = Math.ceil(TOTAL / 27) + 2;
  const ins = Array.from({ length: loops }, () => ["-i", raw]).flat();
  let chain = "[0]aresample=48000[a0]";
  for (let i = 1; i < loops; i++) chain += `;[a${i - 1}][${i}]acrossfade=d=2:c1=tri:c2=tri[a${i}]`;
  chain += `;[a${loops - 1}]atrim=0:${TOTAL},asetpts=PTS-STARTPTS,afade=t=in:d=1.5,afade=t=out:st=${TOTAL - 3}:d=3,aformat=channel_layouts=stereo[o]`;
  ff([...ins, "-filter_complex", chain, "-map", "[o]", "-c:a", "pcm_s16le", `${TMP}/bed-raw.wav`]);
  const bed = stats(`${TMP}/bed-raw.wav`);
  const gain = (voice.I - 20) - bed.I; // dB
  ff(["-i", `${TMP}/bed-raw.wav`, "-i", `${TMP}/voice-stem.wav`, "-filter_complex",
    `[0]volume=${gain.toFixed(2)}dB[m];[1]aformat=channel_layouts=stereo[sc];[m][sc]sidechaincompress=threshold=0.015:ratio=8:attack=60:release=700:makeup=1:knee=4[o]`,
    "-map", "[o]", "-c:a", "pcm_s16le", `${P}/bgm/bed-v3-ducked.wav`]);
}

// 3. Sound effects. Each cue's peak lands on its time; each peak sits `rel` dB under the voice peak.
function peakTime(file) {
  const buf = execFileSync("ffmpeg", ["-v", "error", "-i", file, "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], { maxBuffer: 1 << 28 });
  const a = new Float32Array(buf.buffer, buf.byteOffset, buf.length / 4);
  let m = 0, at = 0;
  for (let i = 0; i < a.length; i++) if (Math.abs(a[i]) > m) { m = Math.abs(a[i]); at = i; }
  return { t: at / 48000, peakDb: 20 * Math.log10(m) };
}
// A soft two-note alert for "Perlu verifikasi manual", synthesised here (no licence needed).
ff(["-f", "lavfi", "-i", "aevalsrc=0.5*sin(2*PI*659*t)*exp(-7*t)+0.5*sin(2*PI*880*(t-0.16))*exp(-7*(t-0.16))*gte(t\\,0.16):s=48000:d=0.9",
  "-af", "aformat=channel_layouts=stereo,afade=t=in:d=0.005", `${P}/sfx/soft-alert-mix.wav`]);

const S = (f) => `${P}/sfx/${f}`;
const CUES = [
  // transitions
  ["whoosh-mix.wav", 4.75, -16], ["whoosh-mix.wav", 14.25, -16], ["whoosh-mix.wav", 22.45, -16], ["whoosh-mix.wav", 62.35, -16],
  // punch-in on the plate
  ["bass-impact-mix.wav", 16.1, -14],
  // cursor clicks (scene start + local click time)
  ...[47.6, 52.49, 64.0, 64.89, 66.85, 74.15, 76.45, 81.27, 81.53, 83.6].map((t) => ["ui-click-mix.wav", t, -16]),
  // decisions
  ["success-chime-mix.wav", 24.74, -12], ["error-beep-mix.wav", 55.96, -14], ["error-beep-mix.wav", 69.26, -14],
  ["soft-alert-mix.wav", 84.1, -13],
];
{
  const files = [...new Set(CUES.map((c) => c[0]))];
  const info = Object.fromEntries(files.map((f) => [f, peakTime(S(f))]));
  const ins = CUES.flatMap((c) => ["-i", S(c[0])]);
  const chains = CUES.map(([f, t, rel], i) => {
    const g = voice.pk + rel - info[f].peakDb;
    const start = Math.max(0, t - info[f].t);
    return `[${i}]aresample=48000,aformat=channel_layouts=stereo,volume=${g.toFixed(2)}dB,adelay=${Math.round(start * 1000)}:all=1[s${i}]`;
  }).join(";");
  const mix = CUES.map((_, i) => `[s${i}]`).join("") + `amix=inputs=${CUES.length}:normalize=0,apad,atrim=0:${TOTAL}[o]`;
  ff([...ins, "-filter_complex", `${chains};${mix}`, "-map", "[o]", "-c:a", "pcm_s16le", `${P}/sfx/sfx-v3-bus.wav`]);
}

// 4. Checks: loudness of each stem, and short-term loudness of music under speech vs. in gaps.
const bedS = stats(`${P}/bgm/bed-v3-ducked.wav`), sfxS = stats(`${P}/sfx/sfx-v3-bus.wav`);
console.log("music bed", bedS, "→", (voice.I - bedS.I).toFixed(1), "LU under the voice");
console.log("sfx bus  peak", sfxS.pk, "dBFS → ", (voice.pk - sfxS.pk).toFixed(1), "dB under the voice peak");
const mid = place.lines[3];
const seg = (s, d) => stats(`${P}/bgm/bed-v3-ducked.wav`, ["-ss", String(s), "-t", String(d)]).I;
console.log("music under vo-4", seg(mid.at + 1, 4), "LUFS · voice alone", stats(`${TMP}/voice-stem.wav`, ["-ss", String(mid.at + 1), "-t", "4"]).I, "LUFS");
// final reference mix for listening
ff(["-i", `${TMP}/voice-stem.wav`, "-i", `${P}/bgm/bed-v3-ducked.wav`, "-i", `${P}/sfx/sfx-v3-bus.wav`, "-filter_complex", "[0][1][2]amix=inputs=3:normalize=0[o]", "-map", "[o]", `${TMP}/reference-mix.wav`]);
console.log("reference mix", stats(`${TMP}/reference-mix.wav`));
