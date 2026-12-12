# Defense guide: the code behind every Chapter 4 figure

Line numbers are those of the files in this repository today (`main`, 7702e7c). The
paths you listed were missing the `apps/` prefix: `backend/...` is `apps/backend/...`
and `frontend/...` is `apps/frontend/...`.

Two numbering notes from "Thesheesh (8).pdf":

- In the PDF the worker code is **Figure 4.21**, because Figure 4.20 is the screenshot of
  the API test run. Your list calls it 4.20.
- **Figure 4.24** also shows two pieces you did not list: `runtime.py` `displayed()`
  (panel b) and `apps/backend/app/evaluation.py` (panels c and d). Both are covered below
  (sections 4.15 and 4.24).

---

## Part 1. The repository in one picture

```text
              TRAINING (offline, separate CUDA PC)          RUNTIME (the gate laptop)
 Hugging Face ──► training/get_dataset.py              CCTV clip / NVR / webcam
 (dataset,        training/prepare_dataset.py                 │
  weights)        training/train.py  ──► best.pt ──►   apps/backend/app/worker  (Python, GPU)
                  training/evaluate.py                  YOLO11m vehicle → tracking → YOLO plate
                                                        → PaddleOCR → 2-frame confirmation
                                                              │  HTTPS + X-Device-Key
                                                              ▼
                                                        apps/backend/app  (FastAPI)
                                                        services: access decision, passages
                                                              │ SQLAlchemy
                                                              ▼
                                                        MySQL (8 tables, Alembic migrations)
                                                              ▲                    ▲
                                             cookie session   │                    │ device key
                                                        apps/frontend          worker/controller.py
                                                        (React dashboard)      (simulated gate)
```

| Folder | What lives there | Role in the thesis |
|---|---|---|
| `training/` | 4 scripts: download, prepare, train, evaluate the vehicle detector | 4.1–4.5 |
| `apps/backend/app/api/v1/routes/` | HTTP endpoints only (auth + wiring) | 4.6 |
| `apps/backend/app/services/` | Business rules: access decision, passage protocol, dashboard views, expiry | 4.6–4.7 |
| `apps/backend/app/db/` | `models.py` (the 8 tables), `session.py` (DB connection) | ERD, 4.6 |
| `apps/backend/migrations/` | Alembic revisions that create the tables in MySQL | 4.6 |
| `apps/backend/app/worker/` | The ALPR worker: capture, detection, tracking, OCR, publishing, simulated gate controller | 4.4, 4.7 |
| `apps/backend/app/evaluation.py` | Scores a bench run against the ground-truth CSV | 4.8 |
| `apps/backend/app/cli.py` | Create accounts, device keys, choose camera source | 4.6, 4.10 |
| `apps/backend/app/tests/` | 98 pytest tests (unit + MySQL integration) | 4.6 |
| `apps/frontend/src/routes/` | The three pages: `index.tsx` (monitor), `access-log.tsx`, `whitelist.tsx` | 4.6 |
| `apps/frontend/src/lib/anpr/` | `api.ts` (HTTP calls), `store.tsx` (polling every 500 ms / 5 s / 30 s), types | 4.6 |
| `data/acceptance/run/` | Evidence of the 19 Nov 2026 bench run (trace, DB dumps, screenshots, report) | 4.8 |
| `docker/` | `docker-compose.yml`: MySQL, migrate, API, frontend | 4.10 |
| `docs/` | Runbook, research evaluation, ADR 0001 (latency definition), UAT | 4.9–4.10 |
| `arduino-gate/` | Arduino firmware; **left out of the thesis** by your decision | — |

**Layering rule to say out loud if asked:** routes only check *who* is calling and pass
data on; services decide *what* happens; models describe *how it is stored*. The browser
never makes an access decision and the worker never sees the whitelist; FastAPI is the only
authority (README, "FastAPI is the authority...").

### The life of one passage (memorise this; most questions lead here)

1. `worker/capture.py` `LatestFrame` keeps only the newest camera frame (old frames are
   overwritten, never queued, so the worker is never behind).
2. `worker/run.py` takes the frame, `CameraTracking.process` runs YOLO11m (`adapters.py
   detect_vehicles`) and hands the boxes to `vehicle_flow.py`.
3. `vehicle_flow.py` matches boxes to tracks by IoU, reads plates every 0.2 s
   (`adapters.py read_plates` → plate YOLO → PaddleOCR → `ocr_text.py`), and checks whether
   the box centre crossed the approach line in the entry direction.
4. At the crossing, `burst.py choose_candidate` needs **two readings from different frames
   that agree** within the last 1.5 s.
5. `run.py publish_passage` makes 3 HTTP calls: start passage → upload snapshot → confirmed
   plate *or* recognition failure.
6. `services/passages.py record_confirmed_plate`: OCR confidence < 0.70 → `failed /
   LOW_CONFIDENCE`; else whitelist lookup by `plate_key` → `Diterima`/`Ditolak`; if
   `Diterima` and fresh (≤ 10 s) → insert a `GateCommand`.
7. The dashboard polls `/monitor/current` every 500 ms, paints the decision, then calls
   `POST /passages/{id}/displayed` → `displayed_at`. Passage latency = `displayed_at −
   crossed_at` (ADR 0001).
8. The simulated gate controller polls `/gate-commands/pending`, then acks
   `acknowledged` → `executed`.
9. `services/passages.py expire_pending` turns any passage still `processing` after 5 s
   into `expired / TIMED_OUT`, so nothing silently disappears.

---

## Part 2. Line-by-line explanation per figure

### Figure 4.1 `training/get_dataset.py` lines 17–47 (dataset download and split check)

| Line | Code | Meaning |
|---|---|---|
| 17 | `REPO = "azhkadaes/alpr-oikn"` | The private Hugging Face dataset repository that holds the vehicle image archive. |
| 18–19 | `REVISION = "739cace8..."` | Pins the exact commit of the dataset. Anyone who runs the script gets byte-for-byte the same data the thesis used; a new dataset would need a new commit hash here. This is the reproducibility argument. |
| 20 | `DATA = Path(__file__).resolve().parents[1] / "data"` | The repo's `data/` folder, found relative to the script, so it works from any working directory. |
| 21 | `SPLIT_SIZES = {"train": 15826, "valid": 2966, "test": 992}` | The expected image count of each split (19,784 total ≈ 80/15/5). Used as a checksum below. |
| 22 | `CLASSES = ["mobil", "motor", "truk", "bis"]` | The four vehicle classes, in the order of their class IDs 0–3. |
| 25–26 | `def download(pattern)` → `snapshot_download(...)` | Downloads only the files matching `pattern` from the pinned revision; returns the local cache folder. |
| 29 | `def prepared()` | Fetches the already-prepared YOLO splits (default mode). |
| 30–32 | `root = DATA/"dataset_archive"`; `if root.exists(): shutil.rmtree(root)` | Deletes any old copy first, because leftover files would change the counts and silently change the dataset. |
| 33 | `for archive in sorted(... .glob("dataset_archive-*.zip"))` | The dataset is stored as several zip parts; loop over them in a fixed order. |
| 34–35 | `zipfile.ZipFile(archive).extractall(DATA)` | Unzip each part into `data/`. |
| 36–38 | `for split, size in SPLIT_SIZES.items(): images = len(...); labels = len(...)` | Count the image files and label files of each split. |
| 39–40 | `if images != size or labels != size: raise SystemExit(...)` | **Verification step**: stop if any split does not have exactly the expected number of images *and* one label per image. This proves the downloaded data is the thesis data. |
| 41–46 | `data_yaml.write_text(f"path: ...\ntrain: ...\nval: ...\ntest: ...\nnc: 4\nnames: [...]")` | Writes `data.yaml`, the file Ultralytics YOLO reads: where each split is, number of classes (`nc: 4`) and class names. |
| 47 | `return data_yaml` | `main()` prints this path, which `train.py` uses by default. |

The `--raw` mode (lines 50–64) instead downloads the raw images and rebuilds the
`archive/{mobil,motor,truk,bis}` folders from a manifest CSV, the input of `prepare_dataset.py`.

---

### Figures 4.5 and 4.8 `training/prepare_dataset.py` (cleaning, auto-labelling, splitting)

Figure 4.5 = (a) `letterbox`, (b) `clean`, (c) `pseudolabel`. Figure 4.8 = `split` and `data.yaml`.

**Constants (28–35)**

| Line | Meaning |
|---|---|
| 29 | The four project classes. |
| 31 | `COCO_TO_PROJECT = {2: 0, 3: 1, 7: 2, 5: 3}`: the COCO-pretrained YOLO knows car = 2, motorcycle = 3, truck = 7, bus = 5; this maps them to mobil 0, motor 1, truk 2, bis 3. |
| 32 | Image file types accepted. |
| 33 | `SIZE = 960`: every image becomes 960×960. |
| 34 | `RATIOS = (0.8, 0.15, 0.05)`: train / valid / test. |
| 35 | `SEED = 42`: fixed random seed so the shuffle is the same every run. |

**Helpers (38–55)**

| Line | Meaning |
|---|---|
| 38–42 | `class_dir`: accepts `mobil/` or `Mobil/`; stops with an error if a class folder is missing. |
| 45–47 | `images_in`: sorted list of image files; `limit` allows a small dry run. |
| 50–55 | `load_bgr`: opens the image with PIL, applies `exif_transpose` (phone photos stored sideways are rotated upright), converts RGB → BGR (OpenCV's channel order); if PIL fails, falls back to `cv2.imread`. |

**(a) Letterboxing (58–67)**

| Line | Meaning |
|---|---|
| 59 | Original height and width. |
| 60 | `r = min(SIZE/w, SIZE/h)`: the single scale factor that makes the longer side 960. Using one factor keeps the aspect ratio, so vehicles are not stretched. |
| 61 | New width and height after scaling. |
| 62 | `cv2.resize` with `INTER_AREA` when shrinking (best quality for downscaling) or `INTER_LINEAR` when enlarging. |
| 63 | How many pixels of padding are needed in each direction. |
| 64–67 | `cv2.copyMakeBorder` pads half on each side with grey (114,114,114), the same grey YOLO uses for its own letterboxing, so training images look like inference inputs. |

**(b) Cleaning and duplicate removal (70–103)**

| Line | Meaning |
|---|---|
| 72–74 | Start from an empty `clean/` folder. |
| 75–77 | `seen` holds the hashes of images already kept; counters for duplicates/unreadable; per-class counts. |
| 78–82 | For each class: create its output folder and find its source folder. |
| 83–88 | Load each image; an unreadable/empty file is logged and skipped. |
| 89 | Letterbox, then encode as JPEG quality 92. Re-encoding makes every image the same format, so identical pictures produce identical bytes. |
| 90 | `hashlib.md5(data)`: fingerprint of the bytes. MD5 is used **only to find duplicates**, not for security (the comment says so; examiners sometimes ask). |
| 91–94 | If the fingerprint was seen before, it is a duplicate: skip it; otherwise remember it. |
| 95–99 | Build a safe file name `class_original.jpg`: replace characters Windows forbids; `a.png` becomes `a.png.jpg` so it can never overwrite `a.jpg`. |
| 100–101 | Write the file; count it. |
| 102–103 | Log the totals and return counts per class. |

**(c) Automatic annotation (106–131)**

| Line | Meaning |
|---|---|
| 108 | Load a COCO-pretrained YOLO (default `yolov8n.pt`) as the labeller. |
| 110–115 | For each class folder: empty its label folder, list its cleaned images. |
| 116–118 | Predict in batches of 16 (faster on GPU), confidence ≥ 0.25, input 640. |
| 121 | For each detected box: normalised corners `xyxyn` (0–1) and its COCO class. |
| 122 | Keep only car / motorcycle / truck / bus. |
| 123–126 | Write one YOLO label line: `class cx cy w h`, centre and size normalised 0–1; `max(..., 1e-6)` avoids a zero-width box. |
| 127–129 | If COCO found nothing, the image still gets **one full-frame box of its folder's class** (`0.5 0.5 0.98 0.98`). Reason: the archive is sorted by class, so the folder tells us the class even when the labeller fails. |
| 130 | Save `image_name.txt` next to the image. |
| 131 | Log how many images needed the fallback. |

Docstring lines 10–12: these auto-labels were then **checked and corrected by hand**; that
is why a rerun does not reproduce the published splits byte for byte. Say this if asked
"is your dataset automatically labelled?".

**Figure 4.8: Stratified split (134–160)**

| Line | Meaning |
|---|---|
| 136 | `random.Random(SEED)`: a private random generator seeded with 42 (reproducible). |
| 137 | Three empty lists. |
| 138–140 | **Per class**: list its images and shuffle them. |
| 141 | 80% and 15% of *that class's* count. |
| 142–144 | First 80% → train, next 15% → valid, rest (≈5%) → test. Doing this per class is what makes it *stratified*: each split keeps the same class proportions, so the rare classes (bis, truk) appear in every split. |
| 145–146 | Shuffle each split so classes are mixed. |
| 147–151 | Create `split/images` and `split/labels`. |
| 152–154 | Copy each image and its label file. |
| 155–159 | Write `data.yaml` (same format as in `get_dataset.py`). |
| 160 | Return the size of each split. |

**main (163–185)**: command-line options, then `clean → pseudolabel → split`, then
`inventory.json` records every setting used (archive, counts, size, ratios, seed, labelling
weights), an audit trail of how the dataset was made.

---

### Figures 4.6 and 4.9 `training/train.py` (augmentation preset and training launcher)

Figure 4.6 = the `RECIPE` dict (augmentation). Figure 4.9 = `main()`.

| Line | Key | Meaning and why |
|---|---|---|
| 21 | `imgsz: 640` | Images are resized to 640 for training (the standard YOLO size; the same size the worker uses). |
| 22 | `batch: 6` | 6 images per step; limited by the GPU memory of a YOLO11m model. |
| 23 | `epochs: 104` | Total passes over the training data (the chain of fine-tunes summed to 104). |
| 24 | `patience: 30` | Early stopping: stop if validation mAP does not improve for 30 epochs. |
| 25 | `seed: 42` | Reproducible initial shuffles/augmentation. |
| 26 | `optimizer: "auto"` | Ultralytics chooses (SGD or AdamW depending on run length). |
| 27 | `lr0: 0.001` | Initial learning rate; small because we fine-tune pretrained weights. |
| 28 | `workers: 4` | CPU processes that load images in parallel. |
| 29 | comment | Augmentations are chosen for a **fixed CCTV view**. |
| 30–32 | `hsv_h .015, hsv_s .65, hsv_v .45` | Random hue/saturation/brightness change: day vs night, sun vs shade, different car colours. Hue small so colours stay realistic. |
| 33 | `degrees: 3.0` | Rotate at most ±3°: a mounted camera barely tilts. |
| 34 | `translate: .08` | Shift up to 8%: vehicles appear at different positions. |
| 35 | `scale: .45` | Zoom ±45%: vehicles near and far from the camera. |
| 36 | `shear: 0` | No shearing: not realistic for a fixed camera. |
| 37 | `perspective: .0002` | Tiny perspective warp: slightly different viewing angles. |
| 38 | `flipud: 0` | **Never upside down**: vehicles are never upside down in CCTV. |
| 39 | `fliplr: .5` | Mirror half the images: vehicles approach from both sides. |
| 40 | `mosaic: 1.0` | Combine 4 images into one: many vehicles and small objects per image. |
| 41 | `mixup: .05` | Rarely blend two images: robustness to overlaps. |
| 42 | `copy_paste: .05` | Rarely paste objects into other images: more examples of rare classes. |

| Line (main) | Meaning |
|---|---|
| 47–54 | Command-line options: dataset yaml, start weights (`yolo11m.pt`, COCO-pretrained, i.e. transfer learning), run name, GPU, epochs, batch, `fraction` (0.01 for a quick smoke test). |
| 56–57 | Stop with a clear message if `data.yaml` is missing. |
| 59 | Load the YOLO11m model. |
| 60–61 | `model.train(**{**RECIPE, "epochs": ..., "batch": ...})`: the recipe, with epochs/batch overridable from the command line. |
| 62–66 | Dataset path, fraction, device, and output folder `runs/<name>`. |
| 68 | Print the path of `best.pt`, the weights with the best validation fitness; this is the file deployed to the worker. |

Docstring lines 6–10: the deployed checkpoint (`yolo11m_dataset_archive-8`) came from a chain
of fine-tunes (-4, -6, -7, -8) totalling 104 epochs with these settings; the script reproduces
it as a single run.

---

### Figure 4.10 `apps/backend/app/worker/adapters.py` (model initialisation, detection, plate OCR)

**Imports and the reading type (1–27)**

| Line | Meaning |
|---|---|
| 3 | `FLAGS_allocator_strategy=auto_growth`: Paddle grabs GPU memory gradually instead of all at once, so PyTorch (YOLO) and Paddle (OCR) can share one laptop GPU. Must be set before Paddle is imported. |
| 16–27 | `PlateReading`: the fields one plate reading carries: normalised plate, raw OCR text, OCR confidence, detection confidence, threshold, a *function* that makes the snapshot, sharpness, crop width/height, whether the crop was cut off at the vehicle edge, and plate box. |

**Simulated adapter and camera (29–64)**: a fake detector that returns one "truk" moving
across a 640×360 view every 4 s and a fixed plate. Used to test the whole pipeline without a
GPU (and for the recognition-failure scenario, `--failure`).

**`snapshot_jpeg` (66–81)**: the passage's evidence image: the full frame with the plate crop
enlarged into the top-left corner (height 120 px). The JPEG is encoded only when the passage
is published (line 69–70 explains why: encoding is slower than OCR, and only one reading
becomes the snapshot).

**`InferenceSetupError` (84–87)**: a startup error with a code (`MODELS_MISSING`,
`GPU_UNAVAILABLE`, ...) that the worker reports to the dashboard as "blocked".

**(a) Model initialisation: `YoloPaddleAdapter.__init__` (90–145)**

| Line | Meaning |
|---|---|
| 93–95 | Read model file paths and the model version from settings (`.env`). |
| 96–98 | Both YOLO weight files must exist, else `MODELS_MISSING`. **No implicit downloads** (line 91): the worker never fetches unknown weights from the internet. |
| 99–100 | A real run must not carry a "simulated" model version (keeps the evidence honest). |
| 101–107 | Import torch, paddle, ultralytics, paddleocr; missing library → `DEPENDENCIES_MISSING`. |
| 108–115 | Both engines must see the GPU and actually compute a tiny tensor on it; else `GPU_UNAVAILABLE`. |
| 116–117 | Load the vehicle detector (YOLO11m, your trained `best.pt`) and the plate detector. |
| 118–125 | Read the class names inside the vehicle model and check `mobil, motor, truk, bis` are all there; remember their IDs. Protects against loading the wrong weights. |
| 126–130 | Find the plate class IDs in the plate model (name compared without spaces/case); it must be a detection model. |
| 131–132 | The PaddleOCR detection and recognition model folders must exist. |
| 133–141 | Create PaddleOCR on `gpu:0` with **local** PP-OCRv5 det/rec models; document orientation, unwarping and text-line orientation are switched off because a plate crop is already upright (faster). |
| 142–145 | Keep the version and the three thresholds (vehicle, plate, OCR). |

**`warm_up` (147–156)**: runs each model once on a black 1920×1080 image with the text
"B 1234 CD". The first GPU call takes >10 s (CUDA initialisation); doing it before the camera
opens means no real vehicle is missed.

**(b) Vehicle detection and batched plate detection (158–181)**

| Line | Meaning |
|---|---|
| 159–160 | Comment: one vehicle can get overlapping boxes with different labels; suppress overlaps across classes so one vehicle is not two passages. |
| 161 | `predict(... classes=vehicle ids, agnostic_nms=True ...)`: class-agnostic NMS. |
| 162 | Confidence floor = the lower of 0.1 (`CONTINUE_TRACK_CONFIDENCE`) and the start threshold: weak boxes are kept so an existing track does not lose its vehicle; new tracks still need the higher threshold (handled in `vehicle_flow.py`). |
| 163 | Input 640, NMS IoU 0.45. |
| 164–168 | Convert results to `VehicleDetection(box, class name, score)`. |
| 173 | Frame size. |
| 174 | Top-left corner of each vehicle box (clamped to ≥ 0). |
| 175–176 | Crop each vehicle out of the frame. |
| 177 | Keep non-empty crops. |
| 178–179 | **One** plate-detector call with all crops (batched): cheaper than one call per vehicle. Input size 832 because plates are small. |
| 180–181 | Pair each vehicle with its plate result and call `read_plate`. |

**(c) Plate cropping and OCR (183–218)**

| Line | Meaning |
|---|---|
| 186–187 | For each plate box and its score... |
| 188 | integer corners. |
| 189 | `clipped`: the plate box runs past the vehicle crop edge, i.e. the plate is cut off. Such crops are later rejected in `burst.py`. |
| 190 | Clamp the box inside the crop. |
| 191–192 | Keep non-empty boxes as candidates. |
| 193–194 | No plate found → reading with `failure_type: NO_PLATE_FOUND` (snapshot still kept). |
| 195–196 | Single lane: take the most confident plate box. |
| 197–198 | Convert the plate box to full-frame coordinates (for the drawn live view). |
| 199 | **Sharpness** = variance of the Laplacian of the grey crop: a standard blur measure (low = blurry). |
| 200 | Prepare the snapshot (frame + enlarged plate). |
| 202 | Run PaddleOCR on the crop; texts below the OCR threshold are dropped by Paddle. |
| 203–210 | PaddleOCR 3.x returns objects whose JSON has `res.rec_texts` and `res.rec_scores`; collect all text lines and scores (dicts are accepted too, for tests). |
| 211 | `select_plate_text` (see `ocr_text.py`) builds one valid plate from the lines. |
| 212–213 | No valid plate → `PLATE_UNREADABLE`. |
| 214–218 | Otherwise return a full `PlateReading`. |

---

### Figure 4.11 `training/evaluate.py` (detector validation and metrics)

| Line | Meaning |
|---|---|
| 5–6 | Checkpoints are compared on the **test** split (highest mAP50, mAP50-95 as tie-break). Honest note: the test split is therefore also used for selection, which the thesis states. |
| 8–9 | `--area-r2` is an extra diagnostic not reported in the thesis. |
| 23–26 | `iou`: overlap area ÷ union area of two boxes (0 = no overlap, 1 = identical). |
| 29–30 | `area`: width × height of a box. |
| 33–43 | `ground_truth`: read a YOLO label file, convert each `class cx cy w h` (normalised) to pixel corners `x1 y1 x2 y2`. |
| 46–72 | `area_r2`: match each predicted box (most confident first) to the unused same-class ground-truth box it overlaps most, if IoU ≥ 0.5; then R² between true and predicted box areas. Optional only. |
| 77–82 | Options: weights, dataset yaml, split (`val`/`test`), device, `--area-r2`, `--json-out`. |
| 84–86 | Stop if the weights or yaml are missing. |
| 88 | Load the checkpoint. |
| 89 | `model.val(...)`: the official Ultralytics validator computes precision, recall and mAP on the split. `.box` holds the detection metrics. |
| 90 | `box.mp`, `box.mr` = mean precision and mean recall over the 4 classes. |
| 91–100 | Results dictionary. |
| 96 | **F1 = 2PR/(P+R)**, harmonic mean of the mean precision and recall: high only when both are high. This is the F1 in Table 4.2 (0.8337, 0.7876 → 0.8100). |
| 97 | `f1_mean_of_classes`: the alternative definition (average of per-class F1), printed for comparison. |
| 98 | mAP@50: mean average precision with IoU threshold 0.5 (loose box match). |
| 99 | mAP@50-95: averaged over IoU 0.50, 0.55, ..., 0.95 (strict box match). |
| 101–103 | Optional area R². |
| 105–109 | Print each metric with 4 decimals and optionally save JSON. |

Definitions to recite: precision = correct boxes ÷ all predicted boxes; recall = correct
boxes ÷ all real vehicles; a box is "correct" when it has the right class and IoU ≥ threshold.

---

### Figure 4.14 (a) `apps/backend/app/api/v1/routes/whitelist.py` (Admin whitelist route)

| Line | Meaning |
|---|---|
| 1–9 | Imports: FastAPI router, SQLAlchemy query helpers, the two auth guards (`admin_user`, `current_user`), helpers (`fail` raises a JSON error, `page_result` paginates, `row_dict` turns a row into JSON), the model, DB session, request schemas, and the plate rules. |
| 11 | All routes appear under the "Whitelist" tag in the API docs (`/docs`). |
| 13–17 | `plate()`: normalise the plate (uppercase, single spaces) and check it against the plate pattern `^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$` (e.g. `KT 1234 US`); invalid → HTTP 422 `INVALID_PLATE_FORMAT`. |
| 19–23 | `GET /whitelist`: search text `q`, status filter, sort column (only 3 allowed values, `Literal`), order, page ≥ 1, page size 1–100. `Depends(current_user)` → **any signed-in user** (Admin or Security Officer) can read. |
| 24 | Only rows not soft-deleted (`deleted_at IS NULL`). |
| 25–28 | Search: plate contains `q`, **or** plate key contains `q` without spaces (so "KT1234" finds "KT 1234 US"), **or** owner name contains `q`. `autoescape=True` makes `%` and `_` literal (no wildcard injection). |
| 29–30 | Optional active/inactive filter. |
| 31–32 | Sort by the chosen column, then by `id` so the order is stable across pages. |
| 33 | Return one page; hide the internal columns `deleted_at` and `plate_key`. |
| 35–36 | `POST /whitelist` returns **201 Created**; `Depends(admin_user)` → **only Admin**, others get 403 (proved in Figure 4.19). |
| 37 | Request body to a dict (without `id`). |
| 38 | Validate and normalise the plate. |
| 39 | **`plate_key`** = plate without spaces (`KT1234US`): the matching key, so "KT 1234 US" and "KT1234 US" are the same vehicle. |
| 40–42 | Owner name trimmed; empty → 400. |
| 43 | Look for an existing row with the same key, `with_for_update()` = row lock, so two Admins adding the same plate at the same moment cannot both succeed. |
| 44–45 | Exists and not deleted → 409 `PLATE_DUPLICATE`. |
| 46–47 | Restoring with an explicit `id` is only allowed for that same deleted row. |
| 48–52 | If a soft-deleted row exists, **restore** it (update its values, clear `deleted_at`), keeping its original id. |
| 53–54 | Otherwise insert a new row. |
| 55–57 | Flush, commit the transaction, return the saved row. |
| 59–80 | `PATCH /whitelist/{id}` (Admin only): 404 if missing/deleted; only the fields sent are changed (`exclude_unset`); null not allowed; a changed plate is re-validated, gets a new key and must not duplicate another row; owner trimmed; save. |
| 82–89 | `DELETE /whitelist/{id}` (Admin only) returns 204. **Soft delete**: sets `deleted_at` and `status = False` instead of removing the row, so history stays explainable. |

### Figure 4.14 (b) `apps/backend/app/db/models.py` (the 8 tables / passage persistence)

| Line | Meaning |
|---|---|
| 6–7 | `utcnow()`: all times are stored as UTC without time zone (MySQL `DATETIME`). |
| 9–10 | Every `datetime` column is `DATETIME(6)` = **microsecond precision**, needed to measure latency in milliseconds. |
| 12–21 | `users`: id, unique username, **hashed** password (never plain), role restricted by a CHECK constraint to `admin` or `security_officer`, active flag, created/updated times. |
| 23–28 | `sessions`: dashboard sign-in sessions. Primary key is a SHA-256 hash of the cookie token (the token itself is never stored); user FK; expiry; `revoked_at` for sign-out / role change. |
| 30–36 | `cameras`: id, name, source reference, active, and `config` JSON holding the approach line (`crossing`) for each camera source. |
| 38–47 | `devices`: the worker and the gate controller. FK to camera, gate id, `kind` (`inference_worker` / `gate_controller`), **hashed device key** (unique), active, last heartbeat, metadata JSON (health, runtime state). |
| 49–59 | `whitelist_entries`: plate (unique, 15 chars), `plate_key` (unique), owner, status active/inactive, note, `deleted_at` (soft delete), timestamps. |
| 61–65 | `snapshots`: UUID id, file name on disk, created time. The image is a file, not a DB blob. |
| 67–75 | `passages` docstring: one vehicle crossing; statuses *decided*, *failed* (worker failure or LOW_CONFIDENCE), *expired* (TIMED_OUT). |
| 77 | `UNIQUE(device_id, client_passage_id)`: **idempotency**: a retried publish cannot create a second passage. |
| 78 | `UNIQUE(snapshot_id)`: one snapshot belongs to only one passage. |
| 79–80 | CHECK: status only `processing / decided / failed / expired`. |
| 81–84 | id; FK device; FK camera; the worker's own passage UUID. |
| 85–86 | `crossed_at`: the frame time at the approach line, **t0 of passage latency** (ADR 0001). Indexed for date filtering. |
| 87 | Status, starts at `processing`. |
| 88 | Optional FK to the snapshot. |
| 89–90 | Confirmed plate and its key (both indexed for search). |
| 91 | Raw OCR text (what Paddle actually read). |
| 92–93 | OCR and detection confidence (`Double`). |
| 94 | `model_version`: which model produced this result (traceability). |
| 95 | `confidence_threshold`: the OCR threshold in force when it was decided. |
| 96–98 | `decision` (Diterima/Ditolak), `reason` (WHITELIST_MATCH / PLATE_NOT_REGISTERED / ENTRY_DISABLED), `owner_name` (copied at decision time). |
| 99 | `failure_type`: NO_PLATE_FOUND / PLATE_UNREADABLE / LOW_CONFIDENCE / TIMED_OUT. |
| 100 | `recognition_context` JSON: track id, vehicle class, every plate reading used: the evidence behind the confirmed plate. |
| 101–103 | `received_at` (API received the start), `decided_at`, `displayed_at` (**t1 of latency**). |
| 105–117 | `gate_commands`: UUID; **unique** FK to passage (at most one gate opening per passage); gate id; status lifecycle `issued → delivered → acknowledged → executed` (or `failed`/`expired`); `expires_at`; a timestamp for each step; which controller took it and its message. |

---

### Figure 4.15 (a) `apps/backend/app/api/v1/routes/runtime.py` (monitor endpoint and device runtime)

| Line | Meaning |
|---|---|
| 16–21 | `live_frames`: the latest annotated camera frame per camera, **in memory only** (the live view is for watching, not evidence); a lock because requests run in threads; frames older than 3 s count as "no live view". |
| 23–28 | `GET /monitor/current` (any signed-in user): returns `monitor_view(db)`: newest passage, last decided passage, device health. The monitor page polls it every 500 ms. |
| 30–41 | `GET /worker/config` (worker key only): camera id, chosen camera source, and the approach line for clip / NVR / webcam (NVR and webcam fall back to the clip's line). Worker reads it every 2 s, so switching source needs no restart. |
| 43–57 | `PUT /worker/live-frame`: worker uploads its annotated frame; streamed and capped at 2 MiB (413 if larger); must start with JPEG magic bytes `FF D8`; stored with a monotonic timestamp. |
| 60–68 | `GET /cameras/{id}/live-frame`: returns that JPEG; 404 if none or older than 3 s; `no-store` so the browser never caches it. |
| 70–73 | `GET /recognition-failures`: newest 100 passages needing manual handling. |
| 75–86 | **`POST /passages/{id}/displayed`** (Figure 4.24 b): locks the decided passage row; sets `displayed_at` **only if still empty**, so "first display wins" (another browser or refresh cannot move t1). This is the end of passage latency. |
| 88–103 | `POST /devices/{id}/heartbeat`: a device may update only itself (403 otherwise); sets `last_heartbeat`, health `online`; the worker also reports runtime state (ready/degraded/blocked, GPU flags, camera state). |
| 105–114 | `GET /snapshots/{id}`: signed-in only; resolves the file path and checks it is **inside** the snapshot folder (`is_relative_to`): blocks path-traversal attacks; `no-store`. |
| 116–118 | `GET /gate-commands`: newest 100 commands for the dashboard. |
| 120–130 | `GET /gate-commands/pending` (controller key only): this gate's commands that are `issued`/`delivered`, not expired, unclaimed or claimed by this controller; locked; `issued` ones become `delivered` and are claimed. |
| 132–142 | `GET /gate-decisions/latest`: this gate's latest outcome, for the gate LCD. |
| 144–165 | `POST /gate-commands/{id}/ack`: only the owning controller; repeating the same status is harmless (idempotent); closed/expired → 409; allowed transitions only `delivered → acknowledged/failed`, `acknowledged → executed/failed`; records the timestamps. |

### Figure 4.15 (b) `apps/backend/app/api/v1/routes/access_log.py` (access-log query and filters)

| Line | Meaning |
|---|---|
| 13 | `LOCAL = UTC+8` (WITA, Nusantara's time zone). |
| 14–15 | Allowed sort columns; `PASSAGE_LATENCY_MS` is a SQL expression `TIMESTAMPDIFF(MICROSECOND, crossed_at, displayed_at)/1000`, so latency is computed by the database, never stored twice. |
| 18–20 | `day_start`: midnight of a local (WITA) day converted to the UTC the DB stores; a "day" filter therefore means the officer's day, not UTC's. |
| 23–29 | `AccessLogFilters`: query parameters: text `q`, `access_decision` (`Diterima`, `Ditolak`, or `none` = recognition failures), date range, sort, order. |
| 30–31 | `date_from > date_to` → 400. |
| 32–34 | Passages joined (outer join) with their gate command status; still-`processing` passages are excluded (they have no outcome yet; the monitor shows them). |
| 35–38 | Search plate, plate key without spaces, or owner name (escaped). |
| 39–42 | `none` → `decision IS NULL` (failures); otherwise the given decision. |
| 43–46 | From the start of `date_from` up to (not including) the day after `date_to`. |
| 47–48 | Sort by the chosen column, then newest id. |
| 51–55 | `GET /passages`: paginated access log (default 10 per page, max 100), any signed-in user. |
| 58–63 | `GET /passages/{id}`: one passage with its gate command status. |
| 66–79 | `GET /stats/daily`: for a local day: total passages, accepted count, rejected count (SUM of CASE, coalesced to 0) and average latency; feeds the stat cards on the monitor page. |

---

### Figure 4.19 `apps/backend/app/tests/test_roles.py` (role authorisation test)

| Line | Meaning |
|---|---|
| 1–9 | Imports: `SimpleNamespace` (a quick fake user object), pytest, FastAPI, the test client, all five routers, the auth guards, the DB dependency. |
| 12–16 | `@pytest.mark.parametrize`: the same test runs **three times**: create (`POST /whitelist`), edit (`PATCH /whitelist/1`), delete (`DELETE /whitelist/1`). |
| 17 | The test function. |
| 18–20 | Build a fresh app containing all the real routers. |
| 21 | **Dependency override**: whoever calls is a user with role `security_officer` (no real login needed). |
| 22 | The database is replaced with `None`, which proves the request is refused **before** any database access. |
| 23–24 | Send the request. |
| 25 | Expect **HTTP 403 Forbidden**. |
| 26 | And the error code `FORBIDDEN` in the standard error body. |
| 29–31 | `test_admin_guard`: a user with role `admin` passes the guard unchanged. |

Why it works: the guard `admin_user` (`core/auth.py:58–61`) raises 403 when
`user.role != "admin"`. The rule is enforced in the **API**, not only by hiding buttons in
the dashboard.

---

### Figure 4.21 in the PDF (your 4.20): the worker

#### `apps/backend/app/worker/run.py`

**(a) Frame sampling and tracking: `CameraTracking` (24–65)**

| Line | Meaning |
|---|---|
| 21 | The three reasons a plate can stay unconfirmed. |
| 30–39 | Keep the detector, plate reader, approach line, start-track threshold, sample interval, and each track's latest reading (for drawing). |
| 43–47 | A new *play* of the source (a clip restarting, or a new camera) → new `VehicleFlow`, so a car at the end of the clip is never joined to one at its start. |
| 48–49 | Skip frames closer together than the sample interval (rate control). |
| 50–53 | Remember the sample time; get the image size (simulated frames are 640×360). |
| 56–60 | Wrap the plate reader so we also remember which box got which reading. |
| 62 | **The core call**: detect vehicles, then let `VehicleFlow.process_frame` track them and return finished crossings. |
| 63–65 | Map boxes to track ids for the annotated view; return the crossings. |

**(b) Runtime camera configuration: `ConfigWatch` (68–95) and `open_camera` (228–246)**:
a background thread reads `GET /worker/config` every 2 s; if the Admin chooses another camera
source, the main loop sees the change (252–258), closes the old capture, validates the new
approach line, starts fresh tracking (so tracks don't carry over between views) and reports
the switch at once. If the API is down, the worker keeps the current source (86–91).

**`publish_passage` (98–130)**: the 3-call protocol

| Line | Meaning |
|---|---|
| 102 | Only usable readings (valid, big enough, sharp, not clipped). |
| 103–111 | `recognition_context`: track id, vehicle class, real/simulated, camera source, chosen frame, every reading (plate, both confidences), and why it was unconfirmed. Saved as evidence. |
| 112–115 | Call 1: `POST /passages` with client id, camera, `crossed_at`. |
| 116–118 | Call 2: upload the snapshot JPEG. |
| 119–123 | No winner → Call 3 is `recognition-failure` (`NO_PLATE_FOUND` or `PLATE_UNREADABLE`). |
| 124–130 | Winner → Call 3 is `confirmed-plate` with plate, raw text, both confidences, model version, context. |

**`main` (133–321)**

| Line | Meaning |
|---|---|
| 134–147 | Settings and command-line options: simulated/real adapter, `--once`, fake plate, `--failure` scenario, `--play-once` (a scored run = exactly one play of the clip), `--show`, `--record`. |
| 148–155 | Refuse invalid combinations; a device key is required. |
| 159–163 | HTTP client; stop flag; runtime state starts as `starting`. |
| 169–171 | `report()`: update runtime state and send it at once as a heartbeat. |
| 173–184 | Heartbeat thread: every N seconds, send the current runtime state. |
| 186–188 | Optional local window/recording; live-frame sender for the dashboard (real camera only). |
| 193–201 | Read config; pick the approach line; validate it (else `CAMERA_CONFIG_MISSING`). |
| 203–206 | Configured camera sources (ignoring the example placeholder host). |
| 208–219 | Simulated: fake adapter + camera. Real: `YoloPaddleAdapter` (all the GPU checks), `warm_up()`, then start `ConfigWatch`. |
| 220–226 | `--failure` wraps the reader so every reading becomes that failure (for the failure test scenario). |
| 251–261 | **Main loop**: apply a source change; if no camera, wait 0.2 s. |
| 263–271 | Take the newest frame; end after one play if asked; if no frame for > 3 s, report `CAMERA_DISCONNECTED`. |
| 272–274 | **Drop frames older than 1 s** (or from the future): never decide on stale images. |
| 278 | Process the frame (tracking + crossing). |
| 279–286 | Draw the line/boxes and send to the dashboard live view / local window. |
| 287–289 | First good frame → state `ready` / `streaming`. |
| 290–294 | Publish each finished crossing. |
| 295–298 | Any processing error → state `degraded / INFERENCE_FAILED` (the passage then times out on the API side and still reaches the officer). |
| 299–302 | Startup error → state `blocked` with its code, exit code 2. |
| 303–321 | Always clean up: stop threads, close camera/windows, report `stopped`. |

#### `apps/backend/app/worker/vehicle_flow.py` (tracking, crossing, candidate buffer)

| Line | Meaning |
|---|---|
| 17–21 | `VehicleDetection`: box, class, confidence. |
| 24–40 | `Track`: one followed vehicle: id, its passage UUID, box, best class, first seen, hit/miss counts, last side of the line, last OCR time, plate candidates, whether already emitted, snapshot, failure type, last centre. |
| 43–52 | `FinalizedVehicle`: the outcome of one crossing, what `publish_passage` sends. |
| 55–62 | IoU of two boxes. |
| 68 | `CONTINUE_TRACK_CONFIDENCE = .1`: a weak box may continue a track (comment 65–67 explains the white MPV case). |
| 73 | `CANDIDATE_WINDOW_SECONDS = 1.5`: readings in the last 1.5 s before the crossing may confirm the plate. At 3–7 fps, 0.8 s often held only one reading. |
| 77–79 | Parameters: IoU 0.3 to match, a track needs 2 hits, may miss 10 frames, line margin 0.005, OCR every 0.2 s. |
| 80–87 | Validate: line coordinates are normalised 0–1, endpoints differ, direction valid. |
| 100–108 | **`_side`**: signed distance of the box centre from the line (2-D cross product ÷ line length). Positive on one side, negative on the other. |
| 110–152 | **`_assign`** (IoU tracker): sort all (track, detection) pairs by IoU, greedily match the best pairs above 0.3 (113–117: class is ignored because the label may flip truk/bis/mobil); update box, keep the most confident class, reset misses. Unmatched tracks get a miss; a track seen only once is dropped immediately (a stray box), others after 10 misses. Unmatched detections strong enough start new tracks with a new UUID. |
| 159 | Matches, skipping tracks already emitted (one passage per vehicle). |
| 160–161 | Tracks due a plate reading (none yet, or ≥ 0.2 s since the last). |
| 162–164 | Read all due plates in **one** call. |
| 166–173 | Side now vs. before; remember side/centre only when clearly off the line (margin), so jitter on the line does not count. |
| 174–177 | **Crossing** = seen ≥ 2 times, had a previous side, now clearly on the other side, and in the configured direction (positive→negative or the reverse). |
| 178–183 | Interpolate where the centre crossed and check that point lies **between the line's endpoints** (projection 0–1): a vehicle passing beside the line does not count. |
| 185–193 | Store the reading: snapshot; a successful read becomes a `Candidate`; a failure remembers its type. |
| 194–195 | Keep only candidates from the last 1.5 s, at most 6. |
| 196–197 | No crossing → next track. |
| 198 | **Choose the confirmed plate** (`burst.py`). |
| 199–200 | No candidates but a known failure → report that failure. |
| 201–207 | Mark emitted and return the outcome, with the winner's snapshot (or the last snapshot). |

#### `apps/backend/app/worker/ocr_text.py` (turn OCR lines into one plate)

| Line | Meaning |
|---|---|
| 11 | `REGION_LOOKALIKES`: digits OCR confuses with letters: 8→B, 0→D, 5→S, 2→Z, 6→G. |
| 14–18 | If the first group (≤ 2 chars) is followed by a number and consists of letters or look-alike digits, convert it to letters: Indonesian plates always start with region letters, so "8 1020 ZFN" becomes "B 1020 ZFN". |
| 21–25 | `PlateText`: plate, confidence, raw text. |
| 29 | Pair each OCR line with its score (max 12 lines). |
| 31–33 | Try every run of 1–3 consecutive lines (a plate may be split into "B", "1020", "ZFN"). |
| 35–36 | Stop at a date like `04.27` / `08-29`: the expiry date printed under Indonesian plates must not be glued to the plate. |
| 37 | Uppercase, keep only A–Z, 0–9, spaces. |
| 38 | Confidence of a joined plate = the **lowest** score of its parts (conservative). |
| 39–41 | Normalise, fix region letters, keep it if it matches the plate pattern. |
| 43–45 | Drop candidates contained in a longer candidate ("B 1020" inside "B 1020 ZFN"). |
| 46–47 | If the remaining candidates disagree on the plate → `None` (unreadable). It never guesses. |
| 48–49 | Pick the most confident; also return the raw text (max 64 chars) for evidence. |

#### `apps/backend/app/worker/burst.py` (two-frame confirmation)

| Line | Meaning |
|---|---|
| 16–19 | Minimum usable crop 24×8 px, minimum sharpness 1.0, **2 confirmations required**. Comment 15: starting values still to be validated on real cameras (say "prototype parameters" if asked). |
| 22–33 | `Candidate`: a reading at a timestamp; `plate` normalised, `key` without spaces. |
| 36–42 | Usable = valid plate format, crop big enough, sharp enough, not clipped. |
| 43–47 | Keep one reading per frame timestamp: re-reading the same frame is not a second confirmation. |
| 51–53 | Nothing usable → `no_acceptable_candidate`. |
| 54–55 | Count readings per plate key, most frequent first. |
| 56–57 | Tie between two different plates → `ambiguous_plate` (no decision rather than a wrong one). |
| 58–61 | The leading plate needs ≥ 2 readings from different frames, else `insufficient_confirmation`. |
| 62–64 | Among those, drop clearly softer images (sharpness < half of the sharpest). |
| 65–68 | Winner = highest OCR confidence, then detection confidence, then sharpness; its frame becomes the snapshot. |

---

### Figure 4.22 `apps/backend/app/services/passages.py` (confidence check, whitelist decision, gate command)

| Line | Meaning |
|---|---|
| 1–5 | Docstring: the worker protocol; **every call is idempotent per client passage id**. |
| 15–19 | `outcome`: what the API answers: passage id, status, decision, reason, owner, failure type, whether a gate command exists. |
| 22–24 | `lock_device`: locks the worker's device row, so concurrent retries from one worker are handled one at a time. |
| 27–31 | `worker_passage`: load and lock the passage; it must belong to this device (else 404). |
| 34–35 | `timed_out`: more than `PASSAGE_TIMEOUT_SECONDS` (5 s) since it was received. |
| 38–52 | `start_passage`: the camera must be the device's own (403); if the same client id exists with a **different** crossing time → 409 `IDEMPOTENCY_CONFLICT`; same values → return the existing passage; otherwise create it. |
| 55–57 | `record_confirmed_plate`: lock device and passage. |
| 58–61 | Normalise the plate and gather the values to store. |
| 62–66 | Already has a plate: identical values → return the same outcome (safe retry); different → 409. |
| 67–68 | Already failed/expired or older than 5 s → 409 `PASSAGE_CLOSED`. |
| 69–70 | Invalid plate format → 422. |
| 71 | Comment: the two-frame confirmation was done by the worker. |
| 72–76 | Save the plate data, plate key, the OCR threshold used, and `decided_at`. |
| 77–80 | **Confidence check**: OCR confidence < 0.70 → status `failed`, `LOW_CONFIDENCE`; the plate is kept so the officer sees what was read, but **no automatic decision**. |
| 81–83 | Otherwise find the non-deleted whitelist entry with the same plate key (locked). |
| 84–86 | `decide_access(entry)` (`access_decision.py:26–35`): no entry → Ditolak / PLATE_NOT_REGISTERED; entry inactive → Ditolak / ENTRY_DISABLED; active → Diterima / WHITELIST_MATCH, with the owner's name. Status `decided`. |
| 87–91 | **Gate command** only if Diterima **and** the decision came within the gate-command TTL (10 s) of the crossing, so a late decision cannot open the gate for the next car. The command expires after 10 s. |
| 92–93 | Flush and return. |
| 96–111 | `record_recognition_failure`: same idempotency rules; stores failure type, context, status `failed`, `decided_at`. |
| 114–127 | `expire_pending` (run periodically): marks workers without a recent heartbeat as `disconnected`; passages still `processing` after 5 s → `expired / TIMED_OUT`; open gate commands past expiry → `expired`. |

---

### Figure 4.23 `data/acceptance/run/TRACE.txt` (crossing-to-controller trace)

(The file is `TRACE.txt`, upper case.)

| Line | Meaning |
|---|---|
| 1 | Bench run on 2026-11-19, option B: MySQL in a Docker container, API and dashboard run natively, the scored test clip played once. |
| 2 | The scored time window (WITA) and that the system report for that window passed (LULUS). |
| 4 | The traced passage: id 1, plate B 1020 ZFN, active whitelist entry. |
| 5–6 | **Step 1 (frame/snapshot)**: the snapshot file and its SHA-256 equal the DB row; the first matching reading at 07:13:10.862 and the **second matching reading** at 07:13:11.455 (two-frame confirmation); track 2, class bis, OCR 0.970, detection 0.796. |
| 7–12 | **Step 2 (database)**: `crossed_at` 11.650729 → `received_at` 11.718839 (+68 ms) → `decided_at` 11.863055 (+144 ms) → `displayed_at` 11.984941 (+122 ms) = **334 ms** passage latency; decided / Diterima / WHITELIST_MATCH / owner. |
| 13–14 | **Step 3 (dashboard)**: screenshots of the monitor and access log showing the same passage and 334 ms. |
| 15–18 | **Step 4 (gate command)**: issued 11.868 → delivered 12.589 → acknowledged 12.612 → executed 12.636 by controller-01 (simulated, no hardware), confirmed in the controller log. |
| 20–25 | A separate, **unscored** failure scenario: passage 4 with the simulated `PLATE_UNREADABLE` after the window: failed, no decision, no display time, no gate command, shown under "Perlu verifikasi manual". If the window included it the report shows 4 passages vs 3 ground-truth rows → GAGAL; this proves the report counts every passage and hides nothing. |

The trace proves the **chain of custody**: the same passage id links the camera frame,
DB record, screen and gate command.

---

### Figure 4.24 (a) `apps/frontend/src/routes/index.tsx` (monitor page)

| Line | Meaning |
|---|---|
| 1–24 | Imports: UI components, icons, React hooks, the data store (`useAnpr`), the API client, live view, types, formatters. |
| 26–43 | Registers this page at URL `/` (TanStack Router) with the page title "Monitor Perlintasan — Gerbang OIKN" and meta description. |
| 45–57 | `MonitorPage` reads everything from the shared store, which polls the API (monitor every 500 ms, other data every 5 s): current passage, last decided passage, online flag, access log, daily stats, device health, recognition failures, gate commands. |
| 58–59 | `now` (for "2 minutes ago" labels) and a `flash` flag. |
| 62–65 | Refresh `now` every 30 s. |
| 67–72 | When a new decided passage arrives, flash its box for 0.9 s so the officer notices. |
| 74–76 | Is the decided passage the newest? Find the worker device; choose the camera for the live view. |
| **77–84** | **The latency end point (Figure 4.24 a).** When a new decided passage id appears, wait for `requestAnimationFrame`, i.e. the next paint, so the decision is really on screen, then call `api.markPassageDisplayed(id)` → `POST /passages/{id}/displayed` → backend sets `displayed_at`. Errors are ignored (the monitor must keep working). |
| 86–92 | Today's numbers from `/stats/daily`. |
| 96–102 | Live view (skeleton while loading, message if no worker yet). |
| 103–110 | `PassageStatus`: the current passage card (processing / decided / failure). |
| 111–164 | **Kesehatan Sistem**: each worker with a green dot only when online and runtime `ready`, else amber with its state; a warning if no worker; and the last gate-command status, noting that the access decision is shown separately from the gate's execution. |
| 165–200 | **Perlu Verifikasi Manual**: count of recognition failures (amber if > 0) and the 3 newest with their label and time. |
| 202–210 | **Perlintasan sebelumnya**: only while a newer passage is still undecided, show the last decided one. |
| 211–238 | Stat cards: passages today, rejected (with %), average passage latency. |
| 239–271 | **Aktivitas Terkini**: last 6 access-log rows (plate or "Tanpa pelat", owner or failure label, time, decision badge) and a link to the access log. |
| 274–296 | Layout: live view + current passage on top, stats, then three columns. |
| 299–372 | `DecisionPanel`: plate in large monospace, OCR and detection confidence bars, passage id, latency ("Mengukur..." until displayed), registered owner; then a green "Akses Diterima" or red "Akses Ditolak" box with the reason label, `aria-live="polite"` so screen readers announce it. |

### Figure 4.24 (c, d) `apps/backend/app/evaluation.py` (ground-truth matching and criteria)

| Line | Meaning |
|---|---|
| 12–15 | Targets: decision accuracy ≥ 90%, CER ≤ 10%, latency ≤ 2,000 ms. |
| 18–25 | `distance`: Levenshtein edit distance (insertions, deletions, substitutions), the numerator of CER. |
| 41–57 | `crossing_order`: validates the ground-truth CSV (columns present, each order once, decision Diterima/Ditolak, plate not empty) and sorts it. |
| 60–68 | `passage_latency_ms` = `displayed_at − crossed_at`; never displayed → None (counts as a failure); negative → error (bad data). |
| 78–91 | **Matching**: ground-truth rows in crossing order are paired with the run's passages in `crossed_at` order (1st with 1st, ...); a missing passage stays as a row with nothing. |
| 93–98 | Confusion table (expected vs system, incl. "no decision"); correct = accepted-correctly + rejected-correctly; accuracy = correct ÷ **all** ground-truth rows. |
| 100–104 | CER = total edit distance ÷ total reference characters, compared without spaces (`plate_key`), so only real reading mistakes count. |
| 106–107 | Sorted latencies; how many are ≤ 2,000 ms. |
| 109–112 | The four criteria: passage count equals ground truth, accuracy ≥ 90%, CER ≤ 10%, **every** passage ≤ 2,000 ms. |
| 113–134 | All numbers of the report; P95 by nearest rank (a latency some passage actually had). |
| 137–222 | Formats the report in Indonesian, in the order of Tables 4.12 and 4.13. |
| 230–252 | `python -m app.evaluation system ground-truth.csv --from ... --to ...`: loads passages crossed in the window and prints the report. |

---

### Figure 4.25 `data/acceptance/run/system-report.txt` (recorded evaluation outcomes)

| Line | Meaning |
|---|---|
| 1 | Report header: passages from 07:12:46 to 07:13:28 UTC (= 15:12:46–15:13:28 WITA). |
| 3–6 | Per crossing: reference plate vs confirmed plate, reference vs system decision, latency. 1: B 1020 ZFN (active) Diterima 334 ms; 2: B 2082 TKE (unregistered) Ditolak 856 ms; 3: B 1134 RFW (inactive) Ditolak 591 ms. All three whitelist situations are covered. |
| 8 | 3 passages, 3 ground-truth rows (no missed and no extra vehicles). |
| 9 | Decision accuracy 3/3 = 100%. |
| 10 | Automatic-decision coverage 3/3: no passage fell back to manual handling. |
| 11 | False accepts: 0 of 2 vehicles without rights (the safety-critical error). |
| 12 | False rejects: 0 of 1 vehicle with rights. |
| 14–18 | Table 4.12: confusion table (entitled/not entitled × accepted/rejected/manual). |
| 20–24 | Plate reading: 3 confirmed plates, 0 character errors out of 24 reference characters → CER 0.00%, whole-plate accuracy 100%. |
| 26–34 | Table 4.13: t0 = frame at the line, t1 = decision on screen; 3/3 timed; min 334 / median 591; mean 594 / P95 856; max 856; 3/3 ≤ 2,000 ms; 0 undisplayed. |
| 36–42 | Criteria table: count 3/3, accuracy 100% ≥ 90%, CER 0% ≤ 10%, all ≤ 2,000 ms → each LULUS, overall **LULUS**. |

Likely question: "3 passages is a small sample." Answer: it is a scored functional bench run
that covers the three whitelist cases (active, unregistered, inactive) plus a separate
failure scenario; it shows the pipeline meets the criteria end to end, not field
statistics. The thesis already states this limit (4.5, 4.11).

---

## Part 3. The ERD gap: planned (Chapter 3 draft) vs implemented (Figure 4.13)

The planned ERD is saved next to this file as `old-erd-planned.png` (from
`ALPR_Thesis_English_Previous.docx`, old Figure 3.4).

### What changed

| Planned (3 tables) | Implemented (8 tables) |
|---|---|
| **Whitelist Kendaraan** (id, nomor_pelat VARCHAR(10), nama_pemilik VARCHAR(100), status) | **whitelist_entries**: same idea + `plate_key`, `catatan`, `deleted_at`, timestamps; plate VARCHAR(15) |
| **Data Inferensi** (id, FK id_whitelist_kendaraan, hasil_nomor_pelat NOT NULL, confidence_ocr, confidence_detection, vehicle_snapshot_path, waktu_inferensi) | merged into **passages** (plate, raw_ocr_text, both confidences, model_version, crossed_at, recognition_context) + **snapshots** |
| **Log Akses** (id, FK id_data_inferensi, keputusan_akses ENUM, waktu_respons_ms) | merged into **passages** (decision, reason, owner_name, decided_at, displayed_at); latency computed, not stored |
| — | **users**, **sessions** (Admin / Security Officer sign-in) |
| — | **cameras**, **devices** (worker and gate controller identity, approach line, heartbeat) |
| — | **gate_commands** (gate opening with its lifecycle) |

The three planned entities still exist: the whitelist is a table of its own, and
*inference data + access log* became one row per vehicle, the **passage**. The other five
tables support requirements the conceptual ERD did not model as data.

### Why each change was needed (your arguments)

1. **The planned ERD could not store a failed recognition.** `hasil_nomor_pelat` was
   `NOT NULL`, so a vehicle whose plate could not be read had no row, but the SRS requires
   recognition failures to reach the Security Officer for manual handling. A passage allows
   `plate = NULL` with a `failure_type` and status `failed/expired`.
2. **Wrong cardinality between inference and access log.** The crow's foot made one
   inference have *many* access logs; one vehicle crossing has exactly one decision. Since
   the relation is 1:1, normal design merges them into one table (`passages`). This also
   enforces "one stored passage per vehicle" via `UNIQUE(device_id, client_passage_id)`,
   which is what makes retries idempotent.
3. **The FK from inference to the whitelist was removed on purpose.** An unregistered
   plate has no whitelist row to point to (the FK would be NULL for every rejection), and
   editing or deleting a whitelist entry would change the meaning of past passages. Instead
   the decision matches on a normalised `plate_key` at decision time and **copies**
   `owner_name` and `reason` into the passage. The access log is then a faithful audit
   record of what was decided at that moment. Whitelist rows are soft-deleted (`deleted_at`).
4. **Data types in the draft would not work in MySQL.** `FLOAT(2,2)` holds at most 0.99, so
   `waktu_respons_ms` could not store 334 ms; `VARCHAR(10)` is too short for `KT 1234 ABC`
   (11 characters). The implementation uses `DOUBLE`, `VARCHAR(15)` and `DATETIME(6)`
   (microseconds, needed for millisecond latency).
5. **Latency is derived, not stored.** Storing `waktu_respons_ms` could disagree with the
   timestamps. The implementation stores the two measured instants, `crossed_at` (t0) and
   `displayed_at` (t1), and computes latency in SQL (ADR 0001). One source of truth.
6. **Snapshots got their own table** rather than a free-text path: served only to
   signed-in users, path checked against traversal, unique per passage.
7. **Security and roles need data.** The SRS has two roles with different rights (Admin
   manages the whitelist; Security Officer only monitors), so accounts, hashed passwords and
   revocable sessions must be stored: `users`, `sessions`.
8. **Machines need identity too.** The worker and gate controller call the API with their
   own hashed keys, report heartbeats for the health panel, and the camera keeps its
   approach line: `devices`, `cameras`.
9. **Opening the gate is a separate, checkable action.** The plan said the decision is
   "sent to the access control system"; to make that safe it is stored as a gate command
   with expiry (no opening for a car that crossed long ago) and acknowledgement steps
   (issued → delivered → acknowledged → executed), which is what Figure 4.23 traces.

### How to frame it in the defense

- **Methodology argument (Waterfall):** in the design phase the ERD is a *conceptual* model
  derived from the SRS data requirements (what information must exist: vehicle whitelist,
  recognition result, access decision). In the implementation phase it becomes a *physical*
  schema: normalisation (1:1 tables merged), correct data types, keys and constraints, plus
  the supporting tables that authentication and device integration need. This refinement from
  conceptual to physical model is the normal output of the implementation phase, and the
  thesis already places the ERD of the implemented database in Section 4.6 (3.3.2 and 3.3.8
  say so).
- **Traceability argument:** every planned attribute still exists (show the mapping table
  above). Nothing from the plan was lost; the schema only gained what the SRS functions
  required.
- **Quality argument:** the implemented design fixes real defects of the draft (failure rows
  impossible, 1:N where 1:1 was meant, unusable FLOAT(2,2)), and the bench run in Figure
  4.23 shows the schema holding a complete trace from frame to gate.

Suggested spoken answer (Indonesian):

> "ERD pada tahap perancangan adalah model konseptual dari kebutuhan data di SRS, yaitu
> whitelist kendaraan, hasil inferensi, dan log akses. Pada tahap implementasi model itu
> diturunkan menjadi skema fisik. Data inferensi dan log akses memiliki relasi satu-ke-satu
> untuk setiap kendaraan, sehingga digabung menjadi satu tabel *passages*; tabel ini juga
> dapat menyimpan kegagalan pengenalan yang pada rancangan awal tidak bisa disimpan karena
> pelat bersifat NOT NULL. Pencocokan whitelist memakai *plate key*, bukan foreign key,
> agar pelat yang tidak terdaftar tetap tercatat dan riwayat keputusan tidak berubah ketika
> whitelist diedit. Lima tabel tambahan, yaitu users, sessions, cameras, devices, dan
> gate_commands, mendukung kebutuhan fungsional SRS tentang peran Admin dan Petugas
> Keamanan, autentikasi perangkat, serta perintah gerbang. Semua atribut rancangan awal
> tetap ada pada skema akhir."

### Fix before you submit

The table of contents and list of figures in "Thesheesh (8).pdf" still show
**"3.4.2 Entity Relationship Diagram"** and **"Figure 3.4 Entity Relationship Diagram ...
Content not found"**, but the Chapter 3 body now has 3.4.2 *Sequence Diagram* as Figure 3.4.
These are stale TOC entries; refresh the TOC and list of figures (in Word: select all → F9)
so an examiner does not ask where the Chapter 3 ERD went.
