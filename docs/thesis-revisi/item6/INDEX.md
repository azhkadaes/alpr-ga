# Item 6: light-mode code and terminal figures

All figures were rendered from the repository at HEAD `05e9ea9`, with an
unchanged working tree for every source file used. Each PNG is 900 CSS px
wide at deviceScaleFactor 2 (1800 px), on a white background, with GitHub-light
syntax colours. The explanatory comments sit on their own unnumbered lines with a
light-green band, or at the end of a line. The gutter keeps the file's true line
numbers, and a `⋮ # ...` row marks skipped lines. No source file was modified.

- Renderer: `render_code.py` (Pygments to HTML, then a Playwright/Chromium screenshot through the Node `playwright` already installed). Run `python docs/thesis-revisi/item6/render_code.py [4.10 ...]` from the repo root.
- Figure specs (files, line ranges, comments): `figures.py`. A comment that points outside its excerpt stops the render, so a line that moves in the code shows up the next time the figures are rendered.
- Exact text of each image (line numbers and comments): `src/<figure>.txt`.

| Figure | File(s) | Source, lines |
| --- | --- | --- |
| 4.1 | fig-4-1.png | training/get_dataset.py 17–47 |
| 4.5 | fig-4-5-a/b/c.png | training/prepare_dataset.py (a) 33, 50–67; (b) 70–103; (c) 29–31, 106–131 |
| 4.6 | fig-4-6.png | training/train.py 20–43 |
| 4.8 | fig-4-8.png | training/prepare_dataset.py 34–35, 134–160 |
| 4.9 | fig-4-9.png | training/train.py 16–29, 43–68 |
| 4.10 | fig-4-10-a/b/c.png | apps/backend/app/worker/adapters.py (a) 90–99, 108–125, 131–141; (b) 158–181; (c) 183–218 |
| 4.11 | fig-4-11.png | training/evaluate.py 75–110 |
| 4.17 | fig-4-17-a/b.png | (a) app/core/auth.py 58–61 + app/api/v1/routes/whitelist.py 13–17, 35–58; (b) app/db/models.py 67, 76–103 |
| 4.18 | fig-4-18-a/b.png | (a) app/api/v1/routes/runtime.py 24–25, 29 + app/services/dashboard.py 11–12, 59–66; (b) app/api/v1/routes/access_log.py 18–55 |
| 4.22 | fig-4-22.png | apps/backend/app/tests/test_roles.py 12–31 |
| 4.23 | fig-4-23.png | real pytest output (raw copy: src/fig-4-23-pytest-raw.txt) |
| 4.24 | fig-4-24-a…i.png | (a) worker/settings.py 12–42; (b) worker/run.py 41–65; (c) worker/vehicle_flow.py 110–152; (d) vehicle_flow.py 100–108, 165–183; (e) vehicle_flow.py 154–164, 185–207; (f) worker/burst.py 15–33; (g) burst.py 36–47; (h) burst.py 50–68; (i) worker/run.py 98–130 |
| 4.27 | fig-4-27-a…d.png | (a) apps/frontend/src/components/anpr/recent-passages.tsx 18–34 + src/lib/anpr/api.ts 332–334; (b) runtime.py 76–87 + dashboard.py 19–20, 38–39; (c) app/evaluation.py 41–57, 71–91; (d) evaluation.py 12–15, 60–68, 93–112 |

Backend paths in the table that start with `app/` are under `apps/backend/`.

## Per figure

**4.1 Dataset acquisition and split verification.** The script pins the HF
revision (`REVISION`), deletes stale files, unpacks the split archives, checks
that each split has 15,826 / 2,966 / 992 images and labels, and writes the
four-class `data.yaml`. History: 830d70c (29 Nov) moved the pin to the commit
that adds the raw images. *Caption fits.*

**4.5 (a) Letterboxing, (b) cleaning and duplicate removal, (c) automatic
annotation.** prepare_dataset.py has a single commit (b0fb247, 29 Nov), so an
earlier version cannot be compared. The figure shows letterboxing to 960 × 960
with grey 114 padding, MD5 duplicate removal on the re-encoded JPEG bytes, and
COCO-to-project pseudo-labels with a full-frame fallback box. *Caption fits.*
Its docstring says the labels were then corrected by hand and the COCO weights
used were not recorded. The thesis should not present the script as the exact
reproduction of the published labels.

**4.6 CCTV augmentation preset.** All values match the thesis text (hsv 0.015 /
0.65 / 0.45, degrees 3, translate 0.08, scale 0.45, perspective 0.0002, fliplr
0.5, flipud 0, mosaic 1, mixup and copy_paste 0.05). *Caption fits.* Caveat:
Ultralytics applies copy_paste only to labels with segment masks. With
box-only labels it probably has no effect, so "copy-paste for about 5% of the
images" may overstate what happened. Check this before keeping the sentence.

**4.8 Stratified split and four-class dataset configuration.** The split is
80/15/5 per class with seed 42, followed by a shuffle inside each split, and
data.yaml has nc 4. Single commit, no earlier version. *Caption fits.*

**4.9 YOLO training launcher.** RECIPE plus argparse overrides, starting from
yolo11m.pt, with output in runs/<name>/weights/best.pt. Single commit. *Caption
fits.* The script runs the recipe as one 104-epoch training, while the deployed
checkpoint came from four chained fine-tunes. The surrounding text already
says this.

**4.10 (a) Model initialization, (b) vehicle and batched plate detection, (c)
plate cropping and OCR.** History: f50b079 (24 Nov) added `plate_box` and the
frame origins for the annotated view. Earlier versions read one plate per
call, and the current code batches every vehicle crop into one plate-detector
call (bfa307d/f50b079). *Caption fits.* For (b), "batched plate detection" is
accurate.

**4.11 Detector validation and metrics.** Ultralytics `model.val`, the mean P and
R, F1 from the mean P and R, plus the mean of the per-class F1, mAP50,
mAP50-95, an optional area R² and JSON output. *Caption fits.*

**4.17 (a) Admin whitelist registration, (b) passage persistence model.**
History: 3fa9b62 (16 Dec) added the restore branch (a restored entry keeps its
old plate format). The `admin_user` guard and the `plate_key` storage are
unchanged. *Caption fits.* Panel (a) also shows `admin_user` from
core/auth.py, so the claim "Admin role only" is visible in the figure.

**4.18 (a) Monitor endpoint, (b) access-log query and filters.** History:
72d1269 (16 Dec) changed the monitor to return the **five newest passages**
(`recent_passages`, each with its gate-command status). Before, it returned the
current passage and the last decided one. The route's own docstring (runtime.py
line 26) still describes the old behaviour, so the excerpt leaves it out. That
is a stale docstring in the source, worth fixing separately. Suggested
caption: *"Monitor endpoint returning the five most recent passages, and the
access-log query filters"*. Panel (b) fits as is.

**4.22 Whitelist role authorization test.** test_roles.py 12–31: one
parametrised test sends a Security Officer's create (POST), edit (PATCH) and
delete (DELETE) and expects 403 FORBIDDEN, and `test_admin_guard` lets an
Admin through. *Caption fits.*

**4.23 Automated API test run on a separate test database.** This is **real
output**, captured on 19 Dec 2026 03:35 UTC. I started my own throwaway MariaDB
10.11 on port 3309 with database `alpr_test` (the conftest only accepts a
`mysql+pymysql://…_test` URL), then ran only the four tests the thesis
describes: `test_each_vehicle_becomes_one_passage`,
`test_republishing_a_passage_is_idempotent`,
`test_devices_and_roles_are_enforced` and
`test_monitor_shows_the_decided_passage`. All 4 passed in 1.76 s. The app was
not started, since the tests use FastAPI's in-process TestClient. Two edits
are shown in the image: the password in the URL is masked as `***`, and the
throwaway virtualenv path is shortened to `.venv`. Everything else is
verbatim. **The caption and the text need updating.** The text says 7 December
2026, but this run is 19 December 2026. The full backend suite run at the same
time (src/fig-4-23-full-suite-tail.txt) gave **136 passed, 1 skipped**
(`test_worker_clip.py`, no torch), not 98/97/1. That count includes an
untracked test file another agent is writing (`test_whitelist_decision.py`).
Suggested text: "Figure 4.23 shows the four tests run on 19 December 2026
against a separate test database; all passed." Re-state the full-suite count
only after the other agent's tests are final.

**4.24 Worker configuration, tracking, OCR consensus and passage
publication (a–i).** The thesis names panels (f) crop quality constants, (g)
candidate eligibility and distinct frames, (h) consensus selection and (i)
passage and snapshot publication, and I matched those. FIGURE_CONTEXT.md does
not give the labels of (a)–(e), so I chose them from the caption: (a) worker
configuration, (b) frame sampling, (c) tracking by box overlap, (d)
directional line crossing, (e) plate readings and crossing outcome. Rename or
drop them to match the thesis's own subcaptions. Changes in history: the
candidate window went from 0.8 s to 1.5 s (the vehicle_flow.py comment says
why), `CONTINUE_TRACK_CONFIDENCE` 0.1 lets weak boxes continue a track, and
camera sources (clip/nvr/webcam) were added in 5280f1b. *Caption fits.*

**4.27 (a) Frontend display acknowledgement, (b) backend display timestamp,
(c) ground-truth matching, (d) evaluation metrics and acceptance criteria.**
History: 72d1269/090de0b (16 Dec) moved the acknowledgement into
recent-passages.tsx. It now reports **every** newly decided passage of the five
listed, after the next paint (requestAnimationFrame). Before, it reported only
the current one. The backend keeps the first display only. (c) and (d) come
from app/evaluation.py (19bd832, 18 Nov). They pair passages with ground-truth
rows by crossing order and score them against ≥ 90% accuracy, ≤ 10% CER and
≤ 2,000 ms. Note that these scoring criteria are in `apps/backend/app/evaluation.py`,
not in `scripts/`. *Caption fits.*

## Skipped

- **4.25**: skipped as instructed (rendered by another agent as item5/code-decision-branches.png).
- **4.26 Saved crossing-to-controller trace**: no saved trace exists in this checkout. `data/` is git-ignored and absent, and docs/GATE_CLIP_TIMESTAMPS.md links to `data/gate/replay-evidence/run-24936.json`, which is not here. I did not invent one. To render it, copy the real evidence JSON into `data/` and add a `Terminal`/`Block(lang="json")` panel in figures.py.
- **4.28 Recorded evaluation outcomes and latency checks**: there is no real `python -m app.evaluation system …` output or replay evidence in the repo. The only recorded numbers are the hand-written table in docs/GATE_CLIP_TIMESTAMPS.md (two crossings, 333 ms and 199 ms, both *Ditolak*). That is a summary document, not tool output, so I did not render it as a terminal figure.
