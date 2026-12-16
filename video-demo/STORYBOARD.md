# ALPR Technical Demo: Storyboard v3.1 (for approval)

Two cuts are built from one HyperFrames project, at 1920×1080, 30 fps, as H.264 MP4. The earlier approved v2 is in `STORYBOARD-v2.md`.

| Cut | Length | Sound | Use |
|---|---|---|---|
| **Deck** | 45 s | None (the deck plays it muted); on-screen text carries the story | Deck slide 11, rendered to `project/renders/`; you copy it into the deck |
| **Standalone** | about 90 s | Your cloned voice (English), MusicGen music bed and sound effects | Shared on its own |

**As built (9 Dec 2026), where it differs from the plan below:**
- **Standalone length.** The standalone cut is 99.5 s, not about 90 s, because narration lines vo-2 and vo-4 run long (9.1 s and 10.3 s). The scene order is unchanged; scene starts are in `project/build-v3.mjs`.
- **Plate scene.** It uses run 1's second approach (#1751), because the first approach is too short. The monitor tour shows #1750.
- **Manual-verification entry.** It is #1497, a real failure from the 8 Dec gate-clip tests, with the reason *Pembacaan pelat saling bertentangan*. vo-11 therefore says the readings "disagree", not that the plate "can't be read".
- **Perlintasan sebelumnya.** It was captured, but it is on screen for only 0.5 s. That half second is slowed to stay readable.
- **No date filter on the access log.** Its first page already held only the demo passages.

**What changed from v3:**
- Only the recorded gate clip is used: B 1639 TAD, phone recording, not NVR. The stand-in clip is gone.
- The two *Ditolak* cases are made live, by changing B 1639 TAD's whitelist entry between runs. It is restored afterwards.
- The monitor page gets a full tour: every chip on it, then the lower half, including *Perlintasan sebelumnya*.
- Indonesian UI words stay as they are, without translation. The English captions explain what each one shows.

---

## 1. Look and tone

- **Tone:** slick but sober. Punch-ins, neon outlines, whips and zoom-throughs, with factual captions and no hype words.
- **Colours:**
  - Ground `#0A0D12`, surfaces `#121821`, text `#E6E9EE` / `#8A93A3`.
  - Accent `#5B8FE0`, a lighter tint of the deck blue `#1D56B1`.
  - Decision colours are used only on decisions: green `#22C55E` for *Diterima*, red `#EF4444` for *Ditolak*, amber `#F59E0B` for *Perlu verifikasi manual*.
- **Type:** Space Grotesk for headings and DM Sans for body text (both from the deck). JetBrains Mono for plates, numbers and logs.
- **Language:** English captions and voice. Dashboard words such as *Diterima*, *Ditolak*, *Pembacaan cocok* and *Eksekusi gerbang* are kept exactly as the UI shows them.
- **Neon highlights:**
  - How they move: an outline draws on, one bright beam runs around it, then it fades.
  - On the monitor tour, each chip gets its outline while its caption is on screen.
  - They are overlays only: no dashboard pixel is recoloured, replaced or blurred.
- **Cursor:** a small pointer moves to each real click, typed entry, toggle and scroll point, at the moment it happened. Its timing comes from the action log written during recording.
- **Transitions,** each caused by something on screen:
  - a zoom-through: the camera speeds into an element, and the next shot lands large and settles;
  - a whip left or up;
  - a dip cut between runs;
  - a click into a new page, which arrives slightly large and settles.

  Inside scenes: camera pushes and hard punch-ins.
- **Framing:** each dashboard page appears whole first (sidebar, header, page), then the camera pushes in to the part that matters.
- **Source tags,** bottom left:
  - `TEST CLIP · phone recording at a parking gate · not live NVR`
  - `SYSTEM CAPTURE · ALPR worker output, 5 fps`
  - `LIVE DASHBOARD CAPTURE · 110% zoom`

---

## 2. Standalone cut · about 90 s

| # | Time | Scene |
|---|---|---|
| 1 | 0:00–0:04 | Title |
| 2 | 0:04–0:11 | How it works |
| 3 | 0:11–0:20 | Real output: plate confirmed (run 1) |
| 4 | 0:20–0:40 | Monitor tour (run 1) |
| 5 | 0:40–0:47 | Whitelist: set to *Nonaktif* |
| 6 | 0:47–0:54 | Run 2: *Ditolak*, inactive |
| 7 | 0:54–1:00 | Whitelist: plate edited |
| 8 | 1:00–1:06 | Run 3: *Ditolak*, not registered |
| 9 | 1:06–1:19 | Access log and manual verification |
| 10 | 1:19–1:30 | Results and close |

### 1 · Title · 0:00–0:04 (motion graphics)
- **Picture:** a thin plate outline draws on, and corner brackets lock onto it.
- **Text:** builds word by word: **Automatic License Plate Recognition**, then `Camera-based gate access · prototype`.
- **Exit:** a zoom-through into the plate outline.

### 2 · How it works · 0:04–0:11 (motion graphics)
- **Picture:** a diagram drawn from shapes, not footage:
  1. a camera frame with a car silhouette;
  2. a vehicle box: **Vehicle detection · YOLOv11m**;
  3. a plate box: **Plate detection · YOLOv11**;
  4. mono characters resolving: **Plate reading · PaddleOCR**;
  5. a whitelist row ticks: **Whitelist check · access server**.
- **Ending:** three outcome chips: *Diterima*, *Ditolak*, *Perlu verifikasi manual*.
- **Exit:** a zoom-through into the plate box.

### 3 · Real output: plate confirmed · 0:11–0:20
- **Footage:** the worker's own recording of run 1, at its 5 fps.
- **Motion:**
  1. The shot lands and settles.
  2. A slow push.
  3. A hard punch-in to 2× on the worker's magenta OCR box, with the cyan neon lock-on following it.
  4. Pull back as the car crosses the approach line.
- **Panel:** `Confirmed plate · #N` · **B 1639 TAD**, typed character by character, with matching readings and OCR confidence as the dashboard shows them.
- **Tags:** TEST CLIP and SYSTEM CAPTURE.
- **Exit:** whip left into the monitor.

### 4 · Monitor tour · 0:20–0:40 (run 1, the same passage, live)
- **Footage:** the monitor page at 110% during run 1.
- **Chips:** each gets a neon outline and a short English caption beside it, while the camera pushes from one to the next.

| Time | Chip, as named in the UI | Caption |
|---|---|---|
| 0:20–0:23 | Full page, then *Video kamera langsung* | `Live camera view · approach line and tracked vehicle` |
| 0:23–0:24.5 | Plate on *Perlintasan saat ini* | `Current passage · confirmed plate` |
| 0:24.5–0:26 | *OCR* and *Deteksi* bars | `Reading and detection confidence` |
| 0:26–0:27.5 | *Pembacaan cocok* | `Matching readings before the plate is confirmed` |
| 0:27.5–0:29 | *Pemilik terdaftar* | `Owner from the whitelist` |
| 0:29–0:30.5 | *Eksekusi gerbang* | `Gate command status` |
| 0:30.5–0:32 | *Latensi perlintasan* · *Diperbarui* | `Time from line crossing to decision · last update` |
| 0:32–0:35 | *Keputusan akses* card: **Akses Diterima** (green neon) | `Registered and active → Diterima` |

- **Log inset** at the bottom during the decision: the real worker and controller lines, ending in `SIMULATED opening for passage N`.
- **0:35–0:40, scrolling down.** The cursor scrolls; the scroll is timed so it happens while run 1's second approach is being read. The camera follows:
  - the three counters *Perlintasan hari ini*, *Akses ditolak*, *Rata-rata latensi perlintasan*. Caption: `Live counters for today` (not the scored evaluation);
  - *Perlintasan sebelumnya*: the previous passage's plate, confidences, ID, latency, owner and decision. It shows only while a newer passage is still being read, which is why the scroll is timed to the second approach. Caption: `Previous passage, kept while the next one is read`;
  - *Kesehatan Sistem*: the worker is online and the last gate command is shown. Caption: `System health · worker status and last gate command`;
  - *Aktivitas Terkini*: the latest passages with their decision badges, with the new row arriving. Caption: `Recent activity`.
- **Fallback:** if the timing misses *Perlintasan sebelumnya*, that panel's area shows *Perlu Verifikasi Manual* (the most recent recognition failures). That is captioned instead, and *Perlintasan sebelumnya* is covered by *Aktivitas Terkini*.
- **Exit:** the cursor goes to the sidebar's *Whitelist* link and clicks: a click into a new page.

### 5 · Whitelist: set to *Nonaktif* · 0:40–0:47
- **Footage:** the whitelist page at 110%. The search is already narrowed to the demo entries before the first frame used, so no real owner appears.
- **Motion:**
  1. Full page, then a push to the B 1639 TAD row.
  2. The cursor clicks its *Aktif* chip and it turns *Nonaktif*. Neon on the chip: green, then red.
- **Text:** `Deactivate the plate · then run the clip again`.
- **Exit:** dip cut.

### 6 · Run 2: *Ditolak*, inactive · 0:47–0:54
- **Footage:** the monitor page during run 2. It's the same clip, so it's shown fast: a push straight onto the *Keputusan akses* card.
- **Picture:** **Akses Ditolak**, red neon. *Pemilik terdaftar* still shows the owner, which shows the plate was found but is inactive.
- **Text:** `Registered but Nonaktif → Ditolak`.
- **Log inset:** `SIMULATED display … DITOLAK · no gate command`.
- **Exit:** whip back to the whitelist.

### 7 · Whitelist: plate edited · 0:54–1:00
- **Footage:** the whitelist page. The cursor opens the entry's edit dialog (*Ubah Kendaraan*) and changes the plate from **B 1639 TAD** to **B 1639 TAX**. The plate field gets a neon outline. Then *Simpan*.
- **Text:** `Remove B 1639 TAD from the whitelist`.
- **Exit:** dip cut.

### 8 · Run 3: *Ditolak*, not registered · 1:00–1:06
- **Footage:** the monitor during run 3. A push to the decision card: **Akses Ditolak**, red neon. *Pemilik terdaftar* shows *Tidak ditemukan*.
- **Text:** `Not registered → Ditolak`.
- **Log inset:** `… DITOLAK · no gate command`.
- **Exit:** the cursor clicks *Log Akses* in the sidebar, into a new page.

### 9 · Access log and manual verification · 1:06–1:19
- **Footage:** *Log Akses* at 110%, filtered to the recording date before the first frame used.
- **1:06–1:12, every passage stored:**
  - The table shows the runs: *Diterima*, *Ditolak*, *Ditolak*. A neon outline traces the decision column.
  - The cursor opens the run 2 row. The sheet shows the snapshot, decision, reason, OCR and *Deteksi* confidence, owner and latency.
  - Text: `Every passage stored · snapshot, decision, latency`.
- **1:12–1:19, manual verification:**
  - The cursor picks *Perlu verifikasi manual* in the *Keputusan akses* filter, then opens an entry.
  - The sheet shows the amber badge, the snapshot, and the reason, e.g. *"Teks pelat belum dapat dibaca dengan jelas."*, with the instruction to check the snapshot and handle it manually. Amber neon on it.
  - Text: `Unreadable plate → no automatic decision · flagged for an officer to check`.
- **Which entry:** if the new runs produce an unreadable passage, it is used. Otherwise the filter is set to 8 Dec 2026, which holds real *PLATE_UNREADABLE* passages from the gate-clip tests (#1730 is the latest). Its snapshot is checked first to make sure it shows the test clip.
- **Not implied:** the app has no approve or override button, so none is shown.

### 10 · Results and close · 1:19–1:30 (motion graphics)
- **Figures,** counting up: **3 / 3** access decisions correct · **3 / 3** plates read exactly (CER 0%) · **856 ms** slowest decision, against a target of ≤ 2,000 ms.
- **Footnote:** `Scored test clip (stand-in footage) · run of 19 Nov 2026 · prototype tested on recorded footage`.
  - These are the only evaluation results in the video. They come from the scored run, not from today's live counters.
- **Close:** `Camera-based gate access, ready for on-site validation` · `Next: live NVR footage and on-site gate integration`.
- **End:** held for 3 s, then a fade.

---

## 3. Deck cut · 45 s, muted

| # | Time | Scene | Change from the standalone cut |
|---|---|---|---|
| 1 | 0:00–0:03 | Title | Faster build |
| 2 | 0:03–0:08 | How it works | About 1 s per node |
| 3 | 0:08–0:14 | Plate confirmed | Punch-in and lock-on kept |
| 4 | 0:14–0:22 | Quick monitor tour | About 1 s per chip on the passage card (plate, *OCR*, *Pembacaan cocok*, *Latensi perlintasan*), then **Akses Diterima**; a quick scroll past the counters to *Perlintasan sebelumnya* and *Aktivitas Terkini* |
| 5 | 0:22–0:28 | *Nonaktif* → *Ditolak* | The *Aktif* → *Nonaktif* chip click, then run 2's **Akses Ditolak**. The not-registered case is one caption line: `Unregistered plates → Ditolak` |
| 6 | 0:28–0:37 | Access log | One stored passage (3 s), then the *Perlu verifikasi manual* entry (5 s) |
| 7 | 0:37–0:45 | Results | Same figures and footnote, 2 s hold |

---

## 4. Recording plan (110%, gate clip only)

The ALPR app is not modified. `capture/take.mjs` gets these changes:

- **110% zoom:** a 1745×982 page at 1.1 device scale, recorded at 1920×1080. This matches Chrome at 110% on a 1920×1080 screen; Tailwind breakpoints don't change. The first take is compared with a manual 110% screenshot.
- **Action log:** every click, typed entry, toggle and scroll is written to `timing.json` with its time and the target element's on-screen box. This drives the cursor.
- **Scroll timing:** in run 1 the scroll down starts when the worker log shows approach 2's passage being created, so *Perlintasan sebelumnya* is on screen.

| Step | What happens | Recorded |
|---|---|---|
| 0 | Set the gate approach line; check B 1639 TAD is *Aktif*; open the whitelist filtered to the demo entries | Not used |
| **Run 1** | Worker on `data/gate/clip.mp4` (two approaches) | Monitor page: decision, tour, scroll. Worker annotated video. Logs. |
| **W1** | Whitelist: click B 1639 TAD *Aktif* → *Nonaktif* | Whitelist page |
| **Run 2** | Same clip | Monitor: *Ditolak* (inactive). Logs. |
| **W2** | Edit dialog: plate B 1639 TAD → B 1639 TAX, *Simpan* | Whitelist page |
| **Run 3** | Same clip | Monitor: *Ditolak* (not registered). Logs. |
| **L** | Access log: date filter to today; open the run 2 row; *Perlu verifikasi manual* filter; open an entry | Log Akses page |
| **Restore** | Edit the plate back to B 1639 TAD; set it *Aktif*; restore the stand-in approach line | Not used. Checked against the whitelist before the session. |

- **Database writes:** the passages from the three runs, plus the two whitelist changes, which are reverted. I'll record the entry's ID, plate, owner, note and status before starting, so it can be restored exactly.
- **Admin rights:** the whitelist toggle and edit buttons need an admin session. The recording uses the browser profile's existing sign-in. If that account isn't an admin, I'll stop and ask you to sign in.
- **Mains power:** the charger stays plugged in for all runs.
- **Captions:** passage numbers and log lines come from the new recording.

---

## 5. Narration (standalone cut only)

Your cloned voice, made as before: Kokoro `af_heart`, then OpenVoice converted to your sample. About 190 words.

| Line | Starts | Text |
|---|---|---|
| vo-1 | 0:00.4 | Every vehicle at a controlled gate has to be identified, straight from the camera. |
| vo-2 | 0:04.3 | Each frame goes through three models: YOLOv11m finds the vehicle, a second detector finds the plate, and PaddleOCR reads it. |
| vo-3 | 0:11.3 | This is the system's own output. It tracks the car, and confirms the plate from several matching readings as it crosses the line. |
| vo-4 | 0:20.3 | The monitor shows each passage live: the plate, how confident the reading and detection are, how many readings matched, the registered owner, the gate command, and the latency. |
| vo-5 | 0:32.0 | This plate is registered and active, so access is granted, and the simulated gate controller opens. |
| vo-6 | 0:35.3 | Below, today's counters, the previous passage, system health, and recent activity. |
| vo-7 | 0:40.3 | Now the same plate is deactivated in the whitelist, and the clip runs again. |
| vo-8 | 0:47.5 | It's still recognised, but inactive, so access is refused. No gate command is sent. |
| vo-9 | 0:54.3 | Change the plate in the whitelist, and the car is no longer registered at all. |
| vo-10 | 1:00.5 | Refused again. |
| vo-11 | 1:06.3 | Every passage is stored with its snapshot, decision and latency. When a plate can't be read, nothing is decided automatically. It's flagged for an officer to check. |
| vo-12 | 1:19.3 | On the scored test clip, every decision was correct, within 856 milliseconds. |

**Sound:**
- The MusicGen bed, re-looped to 90 s, about 15 dB under the voice.
- Effects:
  - whooshes on transitions;
  - a low hit on the punch-in;
  - soft clicks on cursor clicks, chip highlights and log lines;
  - a chime on *Diterima*;
  - beeps on *Ditolak*;
  - a soft alert tone on *Perlu verifikasi manual*.
- The deck cut has no audio track.

---

## 6. What the video does not claim

- No live NVR footage: the gate clip is labelled as a phone recording.
- No physical gate: the gate controller is simulated.
- The monitor counters are presented as today's live counts, not as evaluation. The evaluation figures are the scored run of 19 Nov 2026 only.
- No manual override: the passage is shown being flagged, which is what the app does.
- No real people: the whitelist and access log are filtered to demo data before they appear.
- Detector accuracy (mAP) is not shown.

---

## 7. After approval

1. Record the entry's current state. Record runs 1–3 with the two whitelist changes, then the access log. Restore the entry and the approach line, and confirm they're back.
2. Rebuild the scenes on the new footage: motion-graphics opening, monitor tour, whitelist changes, three runs, access log, results, and the cursor.
3. Generate the 12 narration lines in your voice, re-loop the music and add the alert effect.
4. Check both cuts, review frames at every seam and highlight, and render a draft of each for you to watch. Final renders after your OK.
