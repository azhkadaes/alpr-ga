# Final Defense Deck — Layout Spec

Sidang Tugas Akhir · Dahayu Azhka Daeshawnda · 10231027
Status: **approved and built**. The deck is in `deck/index.html` (with `deck/sidang-deck.pdf` and `deck/sidang-deck.pptx`); rebuild them with `npm run export`.

Revisions after approval (7 Dec 2026):
- 13 Dec 2026: added slide 6, Prototype concept, before methodology. A wide concept illustration based on thesis Section 3.4 shows camera input, ALPR recognition, whitelist verification, accepted/rejected outcomes and the monitor/access log. The simulated gate controller boundary remains below the visual. The main deck now has 18 slides; subsequent slide numbers and RQ pointers shift by one. The numbered layout descriptions below retain their original numbering.
- The gate is the **simulated gate controller** everywhere; the Arduino gate is not mentioned.
- Slide 14 uses the acceptance criteria AC-1 to AC-7 from `docs/uat/UAT_ALPR_OIKN.docx`. AC-7 (SUS) is left as **[fill in]**.
- Slide 5 uses 6 of the 8 thesis "Design Scope" items, worded as in the thesis.
- Slide 6 maps the twelve stages to the five Waterfall phases of thesis 3.2.
- 9 Dec 2026: the demo video (`video-demo/project/renders/alpr-demo-v3-standalone.mp4`, narrated, 1:39) is slide 10, before the built system (now slide 11), and is embedded in the PPTX. SUS / AC-7 removed. Table 4.2 keeps only the epoch-104 row and the "Reference evaluation, 29 Nov 2026" row. Footage images come from the recorded test clip (B 1639 TAD). The thank-you slide mirrors the cover.
- Backup slides are B1 processing flow, B2 Table 4.2 + E.2, B3 API endpoints, B4 changes since the proposal, B5 UAT scenarios.

## Global decisions

| Item | Decision |
|---|---|
| Slot | 15 minutes, 17 main slides plus backup |
| Language | English. Fixed thesis terms are used verbatim: *test clip*, *scored test clip*, *monitor page*, *ALPR worker*, *access application*, *bench run* |
| Style | Same as the sempro deck: white background, single blue accent, thin-border cards, spaced small-caps section label above each title, big-number cards, accent colour on the key phrase in titles |
| Footer | `Final Thesis Defense · Dahayu Azhka Daeshawnda · 10231027` on the left, `NN / 17` on the right |
| Canvas | 16:9 (1920×1080), 12-column grid, 96 px side margins |
| Numbers | Only values that appear in the thesis (Thesheesh), each tagged with its Table or Figure number in small grey text |
| Order of Bab 4 | Two blocks, one per research question: RQ1 Model, then RQ2 System. Each block ends in a target-vs-result verdict |
| Demo | One embedded 30–45 s video, no live demo |

## Time budget

| Block | Slides | Time |
|---|---|---|
| Bab 1–3 | 1–6 | ~3:30 |
| Bab 4 · RQ1 Model | 7–9 | ~3:00 |
| Bab 4 · RQ2 System | 10–14 | ~6:00 (including 0:45 video) |
| Bab 5 + close | 15–17 | ~2:30 |

---

## Bab 1–3 (6 slides)

### 01 · Cover
- **Label:** `FINAL THESIS DEFENSE 2026`
- **Content:** the sempro cover layout, kept as is.
  - Full English title, with "Automatic License Plate Recognition" in accent.
  - Chips: `YOLOv11` `PaddleOCR` `Vehicle Access Automation`.
  - Name and NIM bottom-left.
  - `Sidang Tugas Akhir` bottom-right.
- **Change from sempro:** add a right-side visual, either the decided monitor-page screenshot cropped tight or the passage-1 snapshot (`data/acceptance/run/trace-passage-1-snapshot.jpg`). Both show at once that the system exists.

### 02 · Background & opportunity
- **Label:** `BACKGROUND`
- **Title:** "Gate access depends on a physical card; the CCTV is *already there*"
- **Layout:**
  - Left (7 columns): three cards, RFID card / Boom gate / Gate CCTV (the sempro 2 content, shortened to one line each).
  - Right (5 columns): an accent-bordered card titled "Opportunity". It holds the sempro 3 "Today → Potential" list, collapsed to two short lists with an arrow between them.
- **Bottom quote bar:** "Verification relies on a physical card while the existing camera is not used for access."

### 03 · Research gap
- **Label:** `RESEARCH GAP`
- **Title:** "The technology is mature, but it *stops at model performance*"
- **Layout:** one comparison table across the full width.

| | Nafis et al. (2025) | Armantya et al. (2025) | **This work** |
|---|---|---|---|
| Detection + OCR | YOLOv11 + PaddleOCR | YOLOv11 + PaddleOCR | YOLOv11 + PaddleOCR |
| Reported | Det 98%, OCR 97% | mAP50 0.883 | Model **and** system metrics |
| Whitelist verification | — | — | ✓ |
| Automatic accept/reject | — | — | ✓ |
| Gate integration | — | — | ✓ |

- The "This work" column gets an accent-tinted background.

### 04 · Research questions ↔ Objectives
- **Label:** `RESEARCH QUESTIONS & OBJECTIVES`
- **Layout:** two rows (RQ1 and RQ2). Each row has the question on the left and the matching objective on the right, joined by an arrow.
- **Text:** the Chapter 1 wording, verbatim.
  - RQ1 metrics: P, R, F1, mAP, CER.
  - RQ2 metrics: decision accuracy, response time in ms.
- Metric names are in accent.
- Each row gets a small tag, `→ Slides 7–9` and `→ Slides 10–14`, so examiners can see where each one is answered.
- **Reuse:** slide 15 mirrors this layout exactly.

### 05 · Scope
- **Label:** `SCOPE`
- **Title:** "Five boundaries of this prototype"
- **Layout:** five compact numbered cards in one row. Take the wording from the **thesis** Chapter 1 scope, not from the sempro, because the sempro says "SQLite" and "PaddleOCR v3.3":
  1. Access automation at Otorita IKN only.
  2. YOLOv11 + PaddleOCR used without architectural modification.
  3. Decision = plate reading matched against the whitelist; nothing on driver or vehicle attributes.
  4. The gate integration covers the decision mechanism, not the gate hardware.
  5. No scalability, load or multi-gate testing.
- **Backup:** the full list.

### 06 · Methodology & architecture
- **Label:** `METHODOLOGY`
- **Title:** "Waterfall, *from data to handover*"
- **Layout:**
  - Left (7 columns): Waterfall phases as stepped columns. Each column has the phase name, its stages (the 3.2 mapping) and the real date range: training May–Jul 2026 · app from 20 Aug · integration 18 Nov · bench run 19 Nov · UAT / handover 23 Nov.
  - Right (5 columns): Fig 3.5 Prototype Processing Flow, redrawn compact.
    - Chain: camera → YOLOv11m → tracking → plate detector → PP-OCRv5 → line crossing → FastAPI + whitelist → gate / monitor page.

---

## Bab 4 · RQ1 — Model (3 slides)

A block header chip, `RQ1 · MODEL`, sits top-right on slides 7–9.

### 07 · Data & training
- **Label:** `DATA & TRAINING`
- **Layout:**
  - Left card (Data):
    - Big number **19,784** image–label pairs, with 4 class chips (mobil, motor, truk, bis).
    - A horizontal split bar: train 15,826 · valid 2,966 · test 992 (80/15/5). Caption: Table 4.1; the test set has 1,441 vehicles.
  - Right card (Training):
    - A mini timeline of runs `-4 → -6 → -7 → -8` = **104 epochs**.
    - Marker "peak mAP@50 0.8619 at epoch 95".
    - Chip "best.pt ranked 1st of 17 checkpoints".
- **Footer line:** "Preprocessing: letterbox 960×960 · COCO auto-labels · augmentation (4.2)"
- **Backup:** Fig 4.7 (augmented batch) and Table E.2 (top-4 checkpoints).

### 08 · Vehicle detection results
- **Label:** `MODEL EVALUATION · DETECTION`
- **Title:** "YOLOv11m meets *every model target*"
- **Layout:**
  - Left (6 columns): a target-vs-result table (reproduced evaluation, 29 Nov 2026, Table 4.2).

| Metric | Target (3.3.7) | Result | |
|---|---|---|---|
| Precision | ≥ 0.80 | 0.8337 | ✓ |
| Recall | ≥ 0.75 | 0.7876 | ✓ |
| F1 | ≥ 0.75 | 0.8100 | ✓ |
| mAP@50 | ≥ 0.85 | **0.8896** | ✓ |
| mAP@50–95 | descriptive | 0.7834 | — |

  - Right (6 columns): Fig 4.12, the training and validation curves.
- **Backup:** the full Table 4.2 (all three evaluation contexts).

### 09 · Plate reading (OCR)
- **Label:** `MODEL EVALUATION · OCR`
- **Layout:**
  - Left: a big-number card **CER 0%**, with the line "0 of 24 characters wrong · 3 of 3 plates exact · target ≤ 10%".
  - Right: a strip of 3 plate crops from the scored test clip (`data/acceptance/run/snapshots/`). Each crop is labelled "ground truth → reading": B 1020 ZFN, B 2082 TKE, B 1134 RFW, each ✓.
- **Footer pipeline line:** "plate detector (pretrained YOLOv11) → PP-OCRv5 → multi-frame voting · confidence threshold 0.70"

---

## Bab 4 · RQ2 — System (5 slides)

A block header chip, `RQ2 · SYSTEM`, sits top-right on slides 10–14.

### 10 · The built system
- **Label:** `IMPLEMENTATION`
- **Layout:**
  - Left (8 columns): Fig 4.16, the passage monitor page, large.
  - Right (4 columns): Fig 4.17 (access log) and Fig 4.18 (whitelist), stacked small.
- **Top stack line:** ALPR worker (YOLOv11m · plate YOLOv11 · PP-OCRv5) → access application (FastAPI · MySQL · React) → simulated gate controller
- **Chip:** "97 of 98 backend tests passed, 1 skipped (7 Dec 2026)"
- **Backup:** Fig 4.13 (ERD) and the API endpoint list.

### 11 · Demo
- **Label:** `DEMO`
- **Layout:** a full-bleed embedded video with a thin caption bar: "Test clip → monitor page decision → simulated gate command".
  - Length 30–45 s, autoplay on slide enter, muted.
  - In the PDF export it becomes a poster frame plus a link.
- **Open item:** the video has to be recorded. Screen capture of the monitor page with the test clip running, with the simulated gate controller log.

### 12 · Scored bench runs
- **Label:** `SYSTEM EVALUATION`
- **Title:** "Every crossing decided correctly, *well under 2 seconds*"
- **Layout:**
  - Top: two big-number cards.
    - **100%** decision accuracy (target ≥ 90%).
    - **856 ms** slowest crossing (target ≤ 2,000 ms).
  - Middle: Table 4.3, first bench run.

| Crossing | Plate | Expected | Decision | Reading | Latency |
|---|---|---|---|---|---|
| 1 | B 1020 ZFN | Accepted | Accepted | Exact | 334 ms |
| 2 | B 2082 TKE | Rejected | Rejected | Exact | 856 ms |
| 3 | B 1134 RFW | Rejected | Rejected | Exact | 591 ms |

  - Bottom line: "Second bench run: 523 / 660 / 626 ms, 100% · 0 false accepts · 0 false rejects"

### 13 · Inside one passage
- **Label:** `SYSTEM BEHAVIOUR`
- **Layout:**
  - Left (8 columns): Fig 4.23 redrawn as a horizontal timeline, crossing → received → decided → displayed, with a brace marked **334 ms**. A branch to "gate command" follows. Small tags show detection conf 0.796 and OCR conf 0.970.
  - Right (4 columns): a red-outlined card titled "Fault injection". A 4th, unreadable plate goes to *needs manual verification*, no gate command is sent, and the run is flagged "4 passages vs 3 expected".
    - Thumbnail: `monitor-passage-4-failed.png`.

### 14 · Validation & handover
- **Label:** `VALIDATION & HANDOVER`
- **Layout:**
  - Left (8 columns): the UAT table, run 23 Nov 2026 and rerun 7 Dec 2026.

| Scenario | Plate | Status | Result | Rerun |
|---|---|---|---|---|
| UAT-01 | B 1020 ZFN | active | Accepted, gate opened ✓ | 438 ms |
| UAT-02 | B 2082 TKE | unregistered | Rejected ✓ | 463 ms |
| UAT-03 | B 1134 RFW | inactive | Rejected ✓ | 428 ms |

  - Right (4 columns): a stamp-style card, "Signed off by OIKN · 23 Nov 2026". Package: runbook · evaluation reports · user guide.
- **Backup:** Table 4.4 (verification status).

---

## Bab 5 + close (3 slides)

### 15 · Conclusions
- **Label:** `CONCLUSIONS`
- **Layout:** mirrors slide 04, with two rows.
  - RQ1 → "All model targets met: P 0.834 · R 0.788 · F1 0.810 · mAP@50 0.890; CER 0%"
  - RQ2 → "100% decision accuracy in both runs; 334–856 ms ≤ 2,000 ms; UAT 3/3; accepted by OIKN"
- **Grey "Scope of validity" bar:** "Bench conditions · one short scored test clip · pretrained plate detector · simulated gate controller"

### 16 · Recommendations
- **Label:** `RECOMMENDATIONS`
- **Layout:** three columns of cards.
  - **Model:**
    - Raise P and R toward ≥ 0.85 with gate-view images.
    - Train an Indonesian plate detector.
    - Tune the OCR threshold.
    - Compare plate-colour crops.
  - **Data & testing:**
    - Labelled NVR footage with a held-out test set.
    - More crossings and edge cases.
    - Larger UAT.
  - **Deployment:**
    - Real boom gate.
    - Check the camera position and resolution.

### 17 · Thank you
- The sempro closing slide, in English.

---

## Backup (after slide 17, unnumbered `B1…`)

| # | Content |
|---|---|
| B1 | Proposed system, image to decision (sempro 9 visual) |
| B2 | Full scope list |
| B3 | Full Table 4.2 + Table E.2 top-4 checkpoints |
| B4 | Fig 4.7 augmented training batch |
| B5 | Fig 4.13 ERD + API endpoint list |
| B6 | Table 4.4 prototype verification status |
| B7 | Changes since proposal: SQLite → MySQL · Agile → Waterfall · PaddleOCR 3.x / PP-OCRv5 |
| B8 | Use case and sequence diagrams (Fig 3.3, 3.4) |

## Asset sources

| Asset | Source |
|---|---|
| Monitor, access log, whitelist screenshots | `data/acceptance/run/screenshots/` or the thesis Figs 4.16–4.18 |
| Plate crops, trace snapshot | `data/acceptance/run/snapshots/`, `trace-passage-1-snapshot.jpg` |
| Failure case | `data/acceptance/run/screenshots/monitor-passage-4-failed.png` |
| Training curves | thesis Fig 4.12 |
| Processing flow | redrawn from thesis Fig 3.5 / `docs/figures/alpr-flow.svg` |
| Demo video | **to record** |

Revision (12 Dec 2026):
- Slide 5 follows the sempro deck: "Ten design constraints" in three cards (Focus & technology 1–3, Detection & access scope 4–7, Evaluation scope 8–10), translated to English. Item 2 says "PaddleOCR" without the v3.3 from the sempro slide, because backup B4 records the move to PaddleOCR 3.x with PP-OCRv5.
- Slide 6 follows the sempro outline: "Prototype development stages" with the 12-step list on the left and the new development flowchart (no evaluation loops) on the right, drawn as SVG. Steps are colour-coded by Waterfall phase: Requirements 1–2, Design = prototype concept (3.4, not a box in the flow), Implementation 3–8, Integration & testing 9–11, Handover 12, Operation & maintenance out of scope. The processing-flow strip moved out; it stays on backup B1.
