# ALPR demo video

Two cuts of one HyperFrames project, at 1920×1080 and 30 fps, built to storyboard v3.1 (`STORYBOARD.md`):

| Cut | Length | Sound | Output |
|---|---|---|---|
| Standalone | 99.5 s | Cloned English narration, music bed, sound effects | `project/renders/alpr-demo-v3-standalone*.mp4` |
| Deck | 45 s | None (deck slide 11 plays it muted) | `project/renders/alpr-demo-v3-deck*.mp4` |

`SETUP.md` explains how to preview, render and remake it on your own machine. Nothing outside `video-demo/` was changed.

## Layout

- `project/build-v3.mjs` generates every scene. Edit it, not the generated files.
  - It writes `project/compositions/v3/*.html` for both cuts.
  - It writes `project/index.html`, which holds one cut at a time: `node build-v3.mjs` for the standalone cut, `node build-v3.mjs deck` for the deck cut. HyperFrames allows only one root file in the project folder.
- `project/assets/capture110/`: the 9 Dec 2026 recording at 110% zoom, converted to H.264 with a keyframe every 15 frames:
  - `dashboard.mp4`, the dashboard;
  - `annotated-run1..3.mp4`, the worker's own annotated output;
  - `stills/`, one frame from the dashboard.
- `project/assets/voice-v3/`: narration `vo-1.wav` to `vo-12.wav`, `durations.json` and `placement.json`.
- `project/assets/fonts/`: Space Grotesk and DM Sans, copied from `presentation/deck/fonts/`. JetBrains Mono is bundled with HyperFrames.
- `project/legacy/index-v2.html`: the previous 48 s version, kept for reference. It no longer renders from there; its draft is `project/renders/alpr-demo-draft.mp4`.
- `capture/take110.mjs`: records the session. See below.

## Capture session, 9 Dec 2026 (`capture/session-110b/`)

The dashboard was recorded at a 1745×982 page with device scale 1, then scaled ×1.1 to 1920×1080. That is the same layout as Chrome at 110% on a 1920×1080 screen.

Playwright crops the video when the device scale isn't 1, so the zoom is done this way instead.

Only the gate clip `data/gate/clip.mp4` was used. It has two approaches per run.

| Step | What happened | Passages |
|---|---|---|
| Run 1 | B 1639 TAD *Aktif* | #1750, #1751 *Diterima* (WHITELIST_MATCH), simulated gate opening |
| W1 | Whitelist: B 1639 TAD *Aktif* → *Nonaktif* | |
| Run 2 | Same clip | #1752, #1753 *Ditolak* (ENTRY_DISABLED), no gate command |
| W2 | Whitelist: plate edited to B 1639 TAX | |
| Run 3 | Same clip | #1754, #1755 *Ditolak* (PLATE_NOT_REGISTERED), no gate command |
| Log | Access log: opened #1753; filtered to *Perlu verifikasi manual*; opened #1497 | |
| Restore | Plate back to B 1639 TAD, *Aktif*; stand-in approach line restored | Checked: `entry-before.txt` equals `entry-after.txt` |

- **#1497** is a real recognition failure from the gate-clip tests on 8 Dec: *Pembacaan pelat saling bertentangan*. It is the manual-verification example.
- **Earlier take:** an earlier, cropped take (`capture/session-110/`) also added passages #1744–#1749 to the database.
- **Time alignment:** `actions.json` times are 0.48 s ahead of the video. Three events confirm this: the whitelist chip, the decision filter and the detail sheet. Its boxes need ×1.1 to reach video pixels. `build-v3.mjs` applies both.
- **Log lines:** the log lines shown come from `worker.log` and `controller.log`, converted to local time (UTC+8).

## Narration

The narration is in the user's own voice. Kokoro (`af_heart`) speaks each line of `voice/script.json`. OpenVoice V2's tone colour converter then turns it into the voice of `voice/sample.wav`.

- Base files: `voice/base-v3/`.
- Converted files: `project/assets/voice-v3/`.

To redo one line, regenerate its base file, then run this from `voice/`:

```powershell
$env:PYTHONNOUSERSITE = "1"; .\env\python.exe convert.py ..\project\assets\voice-v3 base-v3\vo-6.wav
```

Then refresh `durations.json`, re-run `node build-v3.mjs` (it refuses overlapping lines) and `node mix-v3.mjs`. `SETUP.md` has the commands.

## Music and sound effects

`voice/mix-v3.mjs` pre-mixes two tracks, so the voice always leads:

- **Music bed:** `assets/bgm/bed-v3-ducked.wav`. It is the MusicGen clip, looped with crossfades and levelled about 21 LU under the narration. A sidechain compressor keyed by the narration ducks it further whenever a line plays.
- **Effects:** `assets/sfx/sfx-v3-bus.wav`. Each effect's peak lands on its cue, 13 dB or more under the voice peak.

The script prints these checks each time it runs. The composition plays the voice, music and effects at the same +6 dB, so the balance holds.

Credit the CC BY sounds listed in `project/assets/sfx/CREDITS.md`.
