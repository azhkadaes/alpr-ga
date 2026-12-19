"""Figure specs for render_code.py: which lines of which file, and the comments added to them.

Line numbers are those of the files at the time of rendering (HEAD 05e9ea9); render_code.py
fails if a comment points outside its excerpt, so a moved line is caught on the next render.
"""

from pathlib import Path

from render_code import Block, Panel, Terminal

HERE = Path(__file__).resolve().parent

PREP = "training/prepare_dataset.py"
TRAIN = "training/train.py"
ADAPTERS = "apps/backend/app/worker/adapters.py"
FLOW = "apps/backend/app/worker/vehicle_flow.py"
RUN = "apps/backend/app/worker/run.py"
BURST = "apps/backend/app/worker/burst.py"
EVAL = "apps/backend/app/evaluation.py"
RUNTIME = "apps/backend/app/api/v1/routes/runtime.py"
DASH = "apps/backend/app/services/dashboard.py"


def pytest_output() -> str:
    """The captured pytest run; only the throwaway virtualenv path is shortened."""
    raw = (HERE / "src" / "fig-4-23-pytest-raw.txt").read_text(encoding="utf-8")
    return raw.replace("/tmp/claude-0/s/209630271906/scratchpad/venv", ".venv")


FIGURES = {
    "4.1": [Panel("fig-4-1", "Dataset acquisition and split verification", [Block(
        "training/get_dataset.py", [(17, 47)],
        notes={
            17: "Private Hugging Face dataset repository that holds the prepared splits.",
            21: "Expected number of image/label pairs per split; any other count aborts the run.",
            22: "The four project classes, in YOLO class-id order.",
            25: "Fetch only the files matching the pattern, always at the pinned commit.",
            31: "Start from an empty folder so leftovers from an earlier download cannot change the counts.",
            33: "Unpack every archive of the prepared dataset into data/.",
            36: "Verify each split: images and labels must both match the expected size.",
            41: "Write the Ultralytics dataset config: split folders, nc = 4 and the class names.",
        },
        tail={20: "git-ignored download folder"},
    )])],

    "4.5": [
        Panel("fig-4-5-a", "(a) Letterboxing", [Block(PREP, [(33, 33), (50, 67)],
            notes={
                50: "Decode with the EXIF orientation applied; fall back to OpenCV for files PIL cannot open.",
                58: "Fit the image inside SIZE x SIZE without changing its aspect ratio.",
                62: "Shrink with INTER_AREA (less aliasing), enlarge with INTER_LINEAR.",
                63: "Pad the remainder evenly on both sides with YOLO's grey (114), so nothing is stretched.",
            },
            tail={33: "square output size in pixels", 53: "RGB -> BGR for OpenCV",
                  60: "one scale factor for both axes"})]),
        Panel("fig-4-5-b", "(b) Image cleaning and duplicate removal", [Block(PREP, [(70, 103)],
            notes={
                73: "Rebuild the cleaned set from scratch on every run.",
                75: "MD5 digests of every encoded image kept so far, across all classes.",
                83: "Files are read in sorted order, so the same copy of a duplicate is kept every time.",
                85: "Skip files that cannot be decoded instead of aborting the run.",
                89: "Letterbox, then re-encode as JPEG (quality 92); duplicates are judged on these bytes.",
                91: "Byte-identical to an image already kept: drop it as a duplicate.",
                95: "Prefix the class name and replace characters that Windows file names forbid.",
                102: "Log kept, duplicate and unreadable counts; they go into inventory.json.",
            })]),
        Panel("fig-4-5-c", "(c) Automatic annotation and YOLO labels", [Block(PREP, [(29, 31), (106, 131)],
            notes={
                108: "COCO-pretrained detector; its car, motorcycle, truck and bus boxes become project labels.",
                116: "Predict in batches to keep GPU memory bounded (conf 0.25, 640 px input).",
                121: "Keep only the four vehicle classes; convert corners to YOLO's normalised cx, cy, w, h.",
                127: "No vehicle detected: label the whole frame with the class of its source folder.",
                130: "One .txt per image with the same stem, one 'class cx cy w h' row per box.",
            })]),
    ],

    "4.6": [Panel("fig-4-6", "CCTV augmentation preset", [Block(TRAIN, [(20, 43)],
        notes={20: "Training recipe of the deployed checkpoint; passed unchanged to model.train()."},
        tail={
            21: "network input size (stored images are 960 x 960)",
            30: "hue shift, fraction of the colour wheel",
            31: "saturation gain up to ±65%",
            32: "brightness gain up to ±45% (day, night, glare)",
            33: "rotation up to ±3° (camera mounting tilt)",
            34: "shift up to 8% of the image size",
            35: "zoom gain up to ±45% (near and far vehicles)",
            36: "no shear",
            37: "very slight perspective warp",
            38: "never upside down: the camera is upright",
            39: "mirror left-right for half of the images",
            40: "always tile four images into one",
            41: "blend two images for ~5% of samples",
            42: "paste objects for ~5% (needs segment labels)",
        })])],

    "4.8": [Panel("fig-4-8", "Stratified split and four-class data.yaml", [Block(PREP, [(34, 35), (134, 160)],
        notes={
            136: "One seeded generator makes every assignment reproducible.",
            138: "Stratify: split each class on its own, so every split keeps the class proportions.",
            141: "Train and validation sizes are rounded down; the remainder (about 5%) goes to test.",
            145: "Shuffle within each split so classes are interleaved, then copy images and labels.",
            154: "Each label follows its image; labels were written per class folder during annotation.",
            155: "Four-class dataset config read by Ultralytics (names in class-id order).",
        },
        tail={34: "train / valid / test shares", 35: "one seed for every shuffle"})])],

    "4.9": [Panel("fig-4-9", "YOLO training launcher", [Block(TRAIN, [(16, 29), (43, 68)],
        notes={
            18: "Paths resolve from the repository root, whichever folder the script is started from.",
            20: "One dictionary holds the whole recipe, so a run is reproducible from this file.",
            47: "Command-line overrides for the few settings that change between runs.",
            56: "Fail early with a hint when the dataset has not been downloaded.",
            59: "Start from the COCO-pretrained YOLO11m weights (transfer learning).",
            61: "Recipe first; the command-line epochs and batch size override it.",
            65: "Each run is saved in runs/<name>/ with args.yaml, results.csv and its weights.",
            68: "Print the checkpoint to deploy: best.pt, the epoch with the best validation fitness.",
        },
        tail={22: "lower with --batch on a smaller GPU", 24: "stop after 30 epochs without improvement",
              25: "fixed seed for repeatable runs", 26: "Ultralytics chooses the optimizer",
              27: "initial learning rate"})])],

    "4.10": [
        Panel("fig-4-10-a", "(a) Model initialization", [Block(ADAPTERS, [(90, 99), (108, 125), (131, 141)],
            notes={
                93: "Weight paths, OCR model folders and thresholds come from WorkerSettings (.env).",
                96: "Refuse to start without both weight files: no implicit download of other models.",
                99: "A real run must name its model version; it is stored on every passage.",
                108: "Both frameworks must see the CUDA GPU, and a tiny tensor proves it executes work.",
                116: "Load the fine-tuned vehicle detector and the pretrained plate detector.",
                119: "Map class names to ids, so detection is limited to the four vehicle classes.",
                131: "PaddleOCR loads its local PP-OCRv5 detection and recognition models only.",
                138: "Plates are cropped upright, so the document orientation and unwarping stages are off.",
            })]),
        Panel("fig-4-10-b", "(b) Vehicle detection and batched plate detection", [Block(ADAPTERS, [(158, 181)],
            notes={
                162: "A low floor lets an existing track continue; new tracks still need the start threshold.",
                164: "Move boxes, class ids and scores off the GPU as plain lists.",
                167: "One VehicleDetection per box: pixel box, class name (mobil/motor/truk/bis) and score.",
                173: "Crop each vehicle box, clamped to the frame; the origins map plate boxes back to the frame.",
                177: "Empty crops are skipped; the rest go to the plate detector in one batched call.",
                180: "Pair each vehicle with its plate boxes in order; an empty crop gets None.",
            })]),
        Panel("fig-4-10-c", "(c) Plate cropping and OCR inference", [Block(ADAPTERS, [(183, 218)],
            notes={
                186: "Collect every plate box inside the vehicle crop, clamped to the crop.",
                189: "A box cut by the crop border is flagged; clipped plates never confirm a plate.",
                193: "No plate box: report NO_PLATE_FOUND, but keep the frame as evidence.",
                199: "Variance of the Laplacian measures sharpness, used later to prefer the clearest reading.",
                200: "The snapshot is encoded lazily, only for the reading that is finally selected.",
                202: "Text detection and recognition on the plate crop with PaddleOCR.",
                211: "Keep the text that fits the Indonesian plate format, with its confidence.",
                212: "Text found, but no valid plate in it: PLATE_UNREADABLE.",
                214: "A reading: plate text, OCR and detection confidence, crop quality and plate box.",
            })]),
    ],

    "4.11": [Panel("fig-4-11", "Detector validation and metrics", [Block("training/evaluate.py", [(75, 110)],
        notes={
            77: "The checkpoint to evaluate and the four-class dataset config from get_dataset.py.",
            79: "The test split is also the split used to choose between checkpoints.",
            84: "Stop early when the weights or the dataset config are missing.",
            88: "Ultralytics validation matches predictions to labels per class at IoU 0.50 to 0.95.",
            90: "Precision and recall averaged over the four classes.",
            96: "F1 from the mean precision and recall: 2PR / (P + R).",
            101: "Optional R² of matched box areas: an extra diagnostic, not reported in the thesis.",
            105: "Print a fixed-width table; --json-out also keeps the numbers for the thesis tables.",
        },
        tail={98: "mAP at IoU 0.50", 99: "mAP averaged over IoU 0.50:0.95"})])],

    "4.17": [
        Panel("fig-4-17-a", "(a) Admin whitelist registration", [
            Block("apps/backend/app/core/auth.py", [(58, 61)],
                  notes={58: "Dependency of every whitelist write: only the Admin role passes.",
                         60: "Any other signed-in role, such as a Security Officer, gets 403 FORBIDDEN."}),
            Block("apps/backend/app/api/v1/routes/whitelist.py", [(13, 17), (35, 58)],
                notes={
                    13: "Normalise spacing and case, then enforce the plate format (422 otherwise).",
                    35: "POST /api/v1/whitelist: admin_user runs before the request body is used.",
                    40: "plate_key: the plate without spaces, upper-case; the unique key used for decisions.",
                    41: "Trim the owner name; an empty name is a validation error.",
                    44: "Lock any row with the same key, so two concurrent requests cannot both insert it.",
                    45: "An active entry with this plate already exists: 409 PLATE_DUPLICATE.",
                    49: "Reactivate a soft-deleted entry or insert a new one.",
                    56: "Commit, then return the stored entry without its internal columns.",
                }),
        ]),
        Panel("fig-4-17-b", "(b) Passage persistence model", [Block("apps/backend/app/db/models.py", [(67, 67), (76, 103)],
            notes={
                77: "One row per worker passage id (idempotent republish); a snapshot belongs to one passage.",
                81: "Which worker and camera produced the passage, and the worker's own id for it.",
                89: "Recognition result: confirmed plate, its space-less lookup key and the raw OCR text.",
                92: "Confidence of OCR and plate detection, and the model version that produced them.",
                96: "Access decision (Diterima/Ditolak), its reason and the matching whitelist owner.",
                99: "Set instead of a decision when recognition failed and the passage needs manual handling.",
                101: "API receipt, decision and first display on the monitor page (end of passage latency).",
            },
            tail={87: "processing -> decided | failed | expired", 88: "the stored JPEG evidence",
                  95: "OCR threshold in force (0.70)", 100: "readings behind the consensus"})]),
    ],

    "4.18": [
        Panel("fig-4-18-a", "(a) Monitor endpoint", [
            Block(RUNTIME, [(24, 25), (29, 29)],
                  notes={24: "GET /api/v1/monitor/current for any signed-in user; the page polls it every 500 ms."}),
            Block(DASH, [(11, 12), (59, 66)],
                notes={
                    60: "Cameras by id, to report each device's chosen camera source.",
                    63: "The newest passages with their gate-command status (outer join: rejections have none).",
                    65: "checked_at lets the page show how fresh its data is.",
                }),
        ]),
        Panel("fig-4-18-b", "(b) Access-log query and filters", [Block("apps/backend/app/api/v1/routes/access_log.py", [(18, 55)],
            notes={
                18: "Filters use local (WITA, UTC+8) calendar days; the database stores naive UTC.",
                23: "FastAPI dependency: each query parameter becomes one optional filter.",
                30: "A reversed date range is rejected with 400.",
                35: "Free text matches the plate as shown, its space-less key, or the owner's name.",
                39: "'none' lists recognition failures (no access decision); otherwise Diterima or Ditolak.",
                43: "Crossing date range: from the start of date_from to the end of date_to.",
                47: "Only whitelisted sort columns; newest first by default, id breaks ties.",
                51: "GET /api/v1/passages: the paged access log for any signed-in user.",
            })]),
    ],

    "4.22": [Panel("fig-4-22", "Whitelist role authorization test", [Block("apps/backend/app/tests/test_roles.py", [(12, 31)],
        notes={
            12: "One case per whitelist write: create, edit and delete.",
            18: "A minimal app with the real routers, so the real admin_user guard runs.",
            21: "Signed in as a Security Officer, with no database session.",
            25: "Every write must be refused with 403 and the FORBIDDEN error code.",
            29: "The same guard lets an Admin through.",
        },
        tail={22: "the guard refuses before any query"})])],

    "4.23": [Panel("fig-4-23", "", [Terminal(
        'ALPR_TEST_DATABASE_URL="mysql+pymysql://test:***@127.0.0.1:3309/alpr_test" python -m pytest -v '
        "app/tests/test_api.py::test_each_vehicle_becomes_one_passage "
        "app/tests/test_api.py::test_republishing_a_passage_is_idempotent "
        "app/tests/test_api.py::test_devices_and_roles_are_enforced "
        "app/tests/test_monitor.py::test_monitor_shows_the_decided_passage",
        pytest_output(), cwd="apps/backend")])],

    "4.24": [
        Panel("fig-4-24-a", "(a) Worker configuration", [Block("apps/backend/app/worker/settings.py", [(12, 42)],
            notes={
                13: "Read once from apps/backend/.env; unknown keys are ignored.",
                14: "API endpoint and the worker's device credentials for publishing passages.",
                31: "Model files: the fine-tuned vehicle detector and the pretrained plate detector.",
                35: "Detection thresholds; 0.25 is the Ultralytics default.",
                38: "Local PaddleOCR PP-OCRv5 text detection and recognition models.",
            },
            tail={29: "minimum gap between processed frames (s)", 30: "stored with every passage",
                  37: "0 keeps all OCR text; the API applies 0.70"})]),
        Panel("fig-4-24-b", "(b) Frame sampling", [Block(RUN, [(41, 65)],
            notes={
                43: "A new play of the source starts tracking afresh.",
                48: "Skip frames that arrive sooner than the sample interval (0.1 s).",
                56: "Plate-reader wrapper that also remembers each box's reading for the live view.",
                62: "Detection, tracking and line-crossing for this frame; returns finished crossings.",
            })]),
        Panel("fig-4-24-c", "(c) Vehicle tracking by box overlap", [Block(FLOW, [(110, 152)],
            notes={
                112: "Score every track-detection pair by box overlap (IoU), best pair first.",
                121: "Greedy matching: each track and detection is used once; stop below IoU 0.3.",
                128: "Update the matched track; keep the class of its most confident box.",
                137: "Unmatched tracks age; a confirmed track survives up to 10 missed frames.",
                144: "Detections left over and confident enough start new tracks with a new passage id.",
            })]),
        Panel("fig-4-24-d", "(d) Directional line crossing", [Block(FLOW, [(100, 108), (165, 183)],
            notes={
                100: "Signed distance of the box centre from the approach line, in normalised coordinates.",
                107: "2-D cross product: its sign tells which side of the line the centre is on.",
                171: "Ignore jitter within the line margin; remember the last clear side.",
                174: "A crossing: a confirmed track (2+ hits) changes side in the configured direction.",
                178: "Interpolate where the centre path meets the line; it must fall on the drawn segment.",
            })]),
        Panel("fig-4-24-e", "(e) Plate readings and crossing outcome", [Block(FLOW, [(154, 164), (185, 207)],
            notes={
                159: "Tracks that already produced a passage are not read again.",
                160: "Read a track's plate at most every 0.2 s.",
                186: "A valid reading becomes a candidate; a failure is remembered for the outcome.",
                194: "Keep only readings from the last 1.5 s before now, at most six.",
                198: "At the crossing, choose the consensus plate, or the reason none was confirmed.",
                201: "Emit once: one track becomes one passage.",
            })]),
        Panel("fig-4-24-f", "(f) Crop quality constants", [Block(BURST, [(15, 33)],
            notes={27: "Plate text with canonical spacing, as shown and stored.",
                   31: "Spacing-insensitive key used to compare readings."},
            tail={16: "px; smaller crops do not vote", 17: "px",
                  18: "Laplacian variance; rejects blank crops",
                  19: "two distinct frames must agree"})]),
        Panel("fig-4-24-g", "(g) Candidate eligibility and distinct frames", [Block(BURST, [(36, 47)],
            notes={37: "A reading may vote only if it is a valid plate, large and sharp enough, and not clipped.",
                   45: "Keep the first reading of each frame timestamp."})]),
        Panel("fig-4-24-h", "(h) Consensus selection", [Block(BURST, [(50, 68)],
            notes={
                51: "Only eligible readings from distinct frames vote.",
                54: "Vote by plate key, so spacing differences do not split the vote.",
                56: "A tie between two plates is ambiguous: no plate is confirmed.",
                60: "The leading plate must be read in at least two distinct frames.",
                65: "Winner: highest OCR confidence, then detection confidence, then sharpness.",
            })]),
        Panel("fig-4-24-i", "(i) Passage and snapshot publication", [Block(RUN, [(98, 130)],
            notes={
                102: "Eligible readings, kept as evidence in the passage's recognition_context.",
                112: "1. Start the passage at the crossing time; the client id makes retries idempotent.",
                116: "2. Upload the snapshot of the selected (or last read) frame as a raw JPEG.",
                119: "3a. No confirmed plate: close as a recognition failure for manual handling.",
                124: "3b. Confirmed plate: send it with confidences and model version; the API decides.",
            })]),
    ],

    "4.27": [
        Panel("fig-4-27-a", "(a) Frontend display acknowledgement", [
            Block("apps/frontend/src/components/anpr/recent-passages.tsx", [(18, 34)], lang="tsx",
                notes={18: "Passage ids this tab has already reported, so each passage is reported once.",
                       20: "Decided passages that the API has not yet marked as displayed."}),
            Block("apps/frontend/src/lib/anpr/api.ts", [(332, 334)], lang="typescript"),
        ]),
        Panel("fig-4-27-b", "(b) Backend display timestamp", [
            Block(RUNTIME, [(76, 87)],
                notes={76: "Called by the monitor page right after it paints a decided passage.",
                       82: "Decided passages only, row-locked so two browsers cannot race.",
                       85: "The first display wins; later calls leave the timestamp unchanged."}),
            Block(DASH, [(19, 20), (38, 39)],
                  notes={19: "Passage latency in whole milliseconds, never negative."}),
        ]),
        Panel("fig-4-27-c", "(c) Ground-truth matching", [Block(EVAL, [(41, 57), (71, 91)],
            notes={
                43: "Validate the ground-truth CSV: columns, unique order, known decisions, plates present.",
                48: "Sort the rows by physical crossing order.",
                79: "The run's passages, sorted by the time they crossed the approach line.",
                82: "Pair by position: passage i with ground-truth row i; a missing passage pairs with None.",
            })]),
        Panel("fig-4-27-d", "(d) Evaluation metrics and acceptance criteria", [Block(EVAL, [(12, 15), (60, 68), (93, 112)],
            notes={
                13: "Acceptance thresholds: accuracy >= 90%, CER <= 10%, displayed within 2,000 ms.",
                93: "In system_report(), after pairing (panel c): expected decision x actual (Diterima, Ditolak or none).",
                96: "Decision accuracy (Eq. 3.6): correct automatic decisions over all ground-truth rows.",
                100: "CER (Eq. 3.4) over passages with a confirmed plate, comparing space-less keys.",
                106: "Latencies of displayed passages; count those within 2,000 ms.",
                109: "The run passes only if all four criteria pass; an undisplayed passage counts as a miss.",
            })]),
    ],
}
