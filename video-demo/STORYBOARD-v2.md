# ALPR Technical Demo: Storyboard v2 (for approval)

**Duration:** 46 s · 1920×1080 · 30 fps · H.264 MP4
**Use:** deck slide 11, which plays muted, so every point is also on screen as text. Narration is optional.

---

## 1. Footage: what exists and what must be captured

The new brief asks for real system execution footage as the main evidence. **None exists yet.** The repo has the input clips and still screenshots of the dashboard, but no recording of the system running. Before editing, one capture session (about 15 minutes, no code changes) records four takes using features the runbook already documents.

### Existing input footage (inspected frame by frame)

| ID | File | Content | Useful timestamps |
|---|---|---|---|
| **G** | `data/gate/clip.mp4` (1024×576, 18.3 s) | *Test clip*: two phone recordings of a white car, plate B 1639 TAD, approaching a parking-gate post. **Experimental footage, not the NVR.** | Approach 1: 0.0–5.8 s, crosses the line about 3.0 s. Black gap: 5.8–8.8 s. **Approach 2: 8.8–14.5 s, best take**, plate sharp at 10.5–12.5 s, crosses about 12.5 s. |
| **S** | `data/standin/clip.mp4` (1920×1080, 14.7 s) | *Scored test clip*: Pexels 3637915 (Tom Fisk), overhead Indonesian street. Stand-in footage, not the gate site. | Crossing 1, B 1020 ZFN: about 0.6 s. Crossing 2, B 2082 TKE: about 4.1 s. Crossing 3, B 1134 RFW: about 14.0 s. |

`gate test clip-1.mp4` and `gate test clip-2.mp4` in the repo root are byte-identical to `data/gate/approach-1.mp4` and `approach-2.mp4`, so G covers them.

### Takes to capture (genuine system output)

| ID | How | What it records |
|---|---|---|
| **A1** | Worker on G: `python -m app.worker.run --adapter real --play-once --record video-demo/capture/gate-annotated.mp4` | The worker's own view: approach line with direction arrow, vehicle box with track number, class and confidence (blue, then green once crossed), plate box with its reading (magenta). |
| **A2** | The same on S, whitelist as in the scored run (B 1020 ZFN active, B 2082 TKE not registered, B 1134 RFW inactive) | Three crossings: one accepted, two rejected. |
| **B1 / B2** | Screen recording of the monitor page during A1 and A2, at 1920×1080 | Live view, plate readout, decision card (*Akses Diterima* / *Akses Ditolak*), gate command status, recent activity. |
| **C** | Screen recording of the worker and controller terminals during A1 | Real log lines for the same passage: `POST /passages 201` → `/snapshot 201` → `/confirmed-plate 200`, then `SIMULATED opening for passage N`. |
| **D** | Short screen recording: Log Akses, open the passage's detail; Whitelist page | The stored passage record and the whitelist entry. |

**Known limitation, shown honestly:** the worker processes about 5–7 frames a second, so A1 and A2 are written at 5 fps. They are shown at that rate, with each frame held and no frame interpolation. The raw 30 fps footage (G, S) carries the smooth shots, and the annotated footage is the evidence.

**Fallback** if a take fails: the existing stills (`presentation/deck/img/monitor-test-decided.png`, `access-log-test.png`, `whitelist-test.png`, `figure_4_2_scored_test_clip.png`), labelled as screenshots.

**Numbers shown.** These come only from the recorded, scored runs, never from the new takes:
- Scored run of 19 Nov 2026 (`data/acceptance/run/system-report.txt`): 3 of 3 decisions correct, 3 of 3 plates exact (CER 0%), slowest passage 856 ms against a 2,000 ms target.
- Two later reruns also passed (`docs/WINDOWS_RUNBOOK.md`).

Values that appear on screen inside a new take (confidence, a latency) are shown as captured but not called results. The monitor's cumulative counters ("passages today", average latency) are cropped out, because they include hundreds of replays of the clip.

---

## 2. Visual system

- **Palette:** background `#0A0D12`, surfaces `#121821`, text `#E6E9EE` and `#8A93A3`, one accent `#4C8DFF`. Decision colours are used only for decisions, matching the dashboard: green `#22C55E` accepted, red `#EF4444` rejected, amber `#F59E0B` manual verification.
- **Type:** Inter (labels, 28–56 px); JetBrains Mono (plates, numbers, logs).
- **Computer-vision motifs, used sparingly:** thin 1 px corner brackets that lock onto the subject, a mono coordinate or confidence readout beside a box, a single scan line that moves once over the plate. No glows, grids or particles.
- **Footage treatment:** slight darken (about −15%) and desaturation, so overlays read clearly. No colour grade that changes what the camera saw.
- **Transitions:** at most three kinds: a straight cut, a 12-frame crossfade, and a match move where an element (the plate) carries across a cut. No wipes or zoom blurs.
- **Source tag:** a small grey label at the bottom left on every footage shot, for example `TEST CLIP · phone recording at parking gate · not live NVR` or `SCORED TEST CLIP · stand-in footage (Pexels)` or `SYSTEM CAPTURE · ALPR worker output`.

---

## 3. Scene timeline

### Scene 1: Purpose · 0:00–0:05 (5 s)
- **Footage:** G 8.8–13.8 s (approach 2), real speed, slow push-in from 100% to 106%.
- **Graphics:** fade up from black over 15 frames. The title is set left, in the empty wall area of the frame.
- **On screen:** `Automatic License Plate Recognition` / `Camera-based vehicle access · gate prototype`. Source tag: TEST CLIP.
- **Narration (optional):** "At a controlled gate, every vehicle has to be identified. This prototype does it with the camera."

### Scene 2: The pipeline · 0:05–0:11 (6 s)
- **Footage:** continues G 10.5–12.5 s, slowed to 3× slower (2 s of footage over 6 s).
- **Graphics:** a thin lower strip of four nodes lights up from left to right, one every 1.2 s:
  `Vehicle detection · YOLOv11m` → `Plate detection · YOLOv11` → `Text reading · PaddleOCR` → `Whitelist check · access server`.
  As the second node lights, corner brackets lock onto the car; as the third lights, onto the plate. The footage stays above the strip, uncovered.
- **On screen:** the four node labels only.
- **Narration:** "Each frame is analysed: YOLOv11m finds the vehicle, a second detector finds the plate, and PaddleOCR reads it."

### Scene 3: Detection and plate reading, real output · 0:11–0:20 (9 s)
- **Footage:** **A1**, the segment where track #1 approaches and crosses the line (about the 10.5–13.0 s span of G inside the recording), at the worker's 5 fps.
- **Graphics:** a cut on matching action from scene 2. The camera eases in towards the plate box. At the crossing, the box turns green, a thin scan line passes once over the plate crop, and the crop lifts into a mono readout panel on the right.
- **On screen:** readout `B 1639 TAD` · `matching readings N · OCR confidence NN%`, with values from the B1 monitor page for that same passage. Small caption: `Confirmed only after matching readings in several frames`. Source tag: SYSTEM CAPTURE.
- **Narration:** "Here is the system's own output. It tracks the car, and as it crosses the approach line, confirms the plate from several matching readings."

### Scene 4: Whitelist check and access decision · 0:20–0:29 (9 s)
- **Footage:** **B1**, the monitor page, cropped to the live view and the decision card. The decision card changes to **Akses Diterima** on screen. Under it, as a small inset, **C**: 3–4 real log lines typing in at the recorded pace, ending in `SIMULATED opening for passage N`.
- **Graphics:** a match move. The plate readout from scene 3 slides into a one-row whitelist card taken from **D** (`B 1639 TAD · Registered · Active`), the row ticks, then the card hands off to the decision card. A one-line green underline marks the decision.
- **On screen:** `Whitelist: registered and active → ACCEPTED` · `Gate command → simulated gate controller`.
- **Narration:** "The access server checks the plate against the whitelist. Registered and active, so access is granted and a gate command is issued."

### Scene 5: Rejections · 0:29–0:37 (8 s)
- **Footage:** **A2**, crossing 2 (around 4.1 s of S), cut to crossing 3 (around 14.0 s), each followed by about 1 s of **B2** showing **Akses Ditolak**.
- **Graphics:** a split layout: annotated footage on the left (60%), the decision card on the right. A crossfade between the two crossings.
- **On screen:** `B 2082 TKE · not registered → REJECTED` · `B 1134 RFW · registered but inactive → REJECTED`. Source tag: SCORED TEST CLIP, stand-in footage.
- **Narration:** "Unregistered or deactivated plates are refused. No gate command is sent."

### Scene 6: Every passage recorded · 0:37–0:41 (4 s)
- **Footage:** **D**, Log Akses: a row is clicked and the detail opens (snapshot, plate, decision, latency).
- **Graphics:** none beyond a soft vignette.
- **On screen:** `Each passage stored with snapshot, decision and latency` · small amber note: `Unreadable plates → manual verification, no automatic decision`.
- **Narration:** "Each passage is logged, and unreadable plates go to an officer instead."

### Scene 7: Results and close · 0:41–0:46 (5 s)
- **Footage:** none. Dark background, with the last frame of D fading out behind.
- **Graphics:** three figures count up in sequence, each with a hairline rule:
  **3 / 3** decisions correct · **3 / 3** plates read exactly (CER 0%) · **856 ms** slowest, target ≤ 2,000 ms.
  Footnote: `Scored test clip, 19 Nov 2026 · prototype tested on recorded footage`.
  Final line: `Next: live NVR footage and on-site gate integration`.
- **Narration:** "On the scored test clip, every decision was correct, within 856 milliseconds."

**Total: 46 s.** Narration is about 100 words (about 2.2 words a second), so there is room to breathe.

---

## 4. Audio

- **Music:** a sparse, low ambient pad or slow pulse, no melody, at −24 LUFS under narration (−20 if there is none). Fade in over the first 2 s, out over the last 1.5 s. It needs a royalty-free source; none is in the repo, so this is to be confirmed.
- **Sound effects (four in total):** a soft tick when the brackets lock (scene 2), a short tone when the plate is confirmed (scene 3), a low two-note confirm on *Diterima* (scene 4), and a muted lower note on *Ditolak* (scene 5). No whooshes.
- **Narration:** a calm, measured English voice at −16 LUFS integrated. It can be recorded by you or generated with local text-to-speech. The music ducks by 6 dB under the voice.
- **Captions:** the on-screen labels carry the content, so the muted deck playback works. Narration captions can go in an optional `.srt` file.

---

## 5. What this video does not claim

- No live NVR footage. Both clips are labelled as recorded test footage.
- No physical gate. Gate commands go to the simulated gate controller, as in the thesis deck.
- Detector accuracy (mAP) is not shown; the closing results are system-level only.
- Results are from the scored run only. Nothing measured during the capture session is presented as a result.

---

## 6. After approval

1. Capture session: takes A1, A2, B1, B2, C and D into `video-demo/capture/` (the app is unchanged; the whitelist is set as in the runbook).
2. Build the editable composition in `video-demo/` (HyperFrames, HTML to MP4), test scenes as stills, then do one full render to `video-demo/out/alpr-demo.mp4`.
