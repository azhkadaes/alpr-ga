"""Turn the raw vehicle image archive into the prepared YOLO dataset.

    python training/get_dataset.py --raw
    python training/prepare_dataset.py --device 0

Steps: read each class folder of the archive, letterbox to 960x960, drop
byte-identical duplicates, label vehicles with a COCO-pretrained YOLO, then
split 80/15/5 per class with seed 42 and write data.yaml.

This is the recipe behind the prepared splits on Hugging Face. A rerun will not
reproduce them byte for byte: labels were checked and corrected by hand
afterwards, and the COCO weights used for labelling were not recorded.
"""

import argparse
import hashlib
import json
import logging
import random
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps
from ultralytics import YOLO

DATA = Path(__file__).resolve().parents[1] / "data"
CLASSES = ["mobil", "motor", "truk", "bis"]
# COCO class id -> project class id
COCO_TO_PROJECT = {2: 0, 3: 1, 7: 2, 5: 3}  # car, motorcycle, truck, bus
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SIZE = 960
RATIOS = (0.8, 0.15, 0.05)
SEED = 42


def class_dir(archive: Path, name: str) -> Path:
    for candidate in (archive / name, archive / name.capitalize()):
        if candidate.is_dir():
            return candidate
    raise SystemExit(f"Class folder '{name}' not found in {archive}")


def images_in(folder: Path, limit: int | None) -> list[Path]:
    images = [p for p in sorted(folder.iterdir()) if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    return images[:limit]


def load_bgr(path: Path):
    try:
        image = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        return np.array(image)[:, :, ::-1].copy()
    except Exception:
        return cv2.imread(str(path), cv2.IMREAD_COLOR)


def letterbox(bgr):
    h, w = bgr.shape[:2]
    r = min(SIZE / w, SIZE / h)
    nw, nh = int(round(w * r)), int(round(h * r))
    resized = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA if r < 1.0 else cv2.INTER_LINEAR)
    pad_w, pad_h = SIZE - nw, SIZE - nh
    return cv2.copyMakeBorder(
        resized, pad_h // 2, pad_h - pad_h // 2, pad_w // 2, pad_w - pad_w // 2,
        cv2.BORDER_CONSTANT, value=(114, 114, 114),
    )


def clean(archive: Path, build: Path, limit: int | None) -> dict[str, int]:
    """Letterbox and re-encode every image; keep only the first of byte-identical results."""
    root = build / "clean"
    if root.exists():
        shutil.rmtree(root)
    seen: set[str] = set()
    duplicates = unreadable = 0
    counts: dict[str, int] = {}
    for name in CLASSES:
        out = root / name
        out.mkdir(parents=True)
        source = class_dir(archive, name)
        counts[name] = 0
        for path in images_in(source, limit):
            bgr = load_bgr(path)
            if bgr is None or bgr.size == 0:
                logging.warning("Unreadable, skipped: %s", path)
                unreadable += 1
                continue
            data = cv2.imencode(".jpg", letterbox(bgr), [int(cv2.IMWRITE_JPEG_QUALITY), 92])[1].tobytes()
            digest = hashlib.md5(data).hexdigest()  # duplicate detection only
            if digest in seen:
                duplicates += 1
                continue
            seen.add(digest)
            stem = f"{name}_{path.name}"
            for c in ' <>:"|?*':
                stem = stem.replace(c, "_")
            if not stem.lower().endswith(".jpg"):
                stem += ".jpg"  # a.png becomes a.png.jpg, so it cannot collide with a.jpg
            (out / stem).write_bytes(data)
            counts[name] += 1
    logging.info("Cleaned: %s kept, %s duplicates, %s unreadable", sum(counts.values()), duplicates, unreadable)
    return counts


def pseudolabel(build: Path, weights: str, device: str | None, batch: int) -> None:
    """Label with COCO detections; an image with none gets one full-frame box of its folder's class."""
    model = YOLO(weights)
    fallback = 0
    for class_id, name in enumerate(CLASSES):
        out = build / "labels" / name
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        paths = sorted((build / "clean" / name).glob("*.jpg"))
        for i in range(0, len(paths), batch):
            chunk = paths[i : i + batch]
            results = model.predict(source=[str(p) for p in chunk], conf=0.25, imgsz=640, device=device, verbose=False)
            for path, result in zip(chunk, results):
                lines = []
                for (x1, y1, x2, y2), coco_id in zip(result.boxes.xyxyn.tolist(), result.boxes.cls.int().tolist()):
                    if coco_id in COCO_TO_PROJECT:
                        lines.append(
                            f"{COCO_TO_PROJECT[coco_id]} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} "
                            f"{max(x2 - x1, 1e-6):.6f} {max(y2 - y1, 1e-6):.6f}"
                        )
                if not lines:
                    lines = [f"{class_id} 0.5 0.5 0.98 0.98"]
                    fallback += 1
                (out / f"{path.stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    logging.info("Pseudo-labelled; %s images got a full-frame box", fallback)


def split(build: Path, out: Path) -> dict[str, int]:
    """Split each class 80/15/5, so every class keeps the same proportions in every split."""
    rng = random.Random(SEED)
    splits: dict[str, list[Path]] = {"train": [], "valid": [], "test": []}
    for name in CLASSES:
        images = sorted((build / "clean" / name).glob("*.jpg"))
        rng.shuffle(images)
        n_train, n_val = int(len(images) * RATIOS[0]), int(len(images) * RATIOS[1])
        splits["train"] += images[:n_train]
        splits["valid"] += images[n_train : n_train + n_val]
        splits["test"] += images[n_train + n_val :]
    for split_name, images in splits.items():
        rng.shuffle(images)
        target = out / split_name
        if target.exists():
            shutil.rmtree(target)
        (target / "images").mkdir(parents=True)
        (target / "labels").mkdir(parents=True)
        for image in images:
            shutil.copy2(image, target / "images" / image.name)
            shutil.copy2(build / "labels" / image.parent.name / f"{image.stem}.txt", target / "labels")
    (out / "data.yaml").write_text(
        f"path: {out.as_posix()}\ntrain: train/images\nval: valid/images\ntest: test/images\n"
        f"nc: {len(CLASSES)}\nnames: [{', '.join(CLASSES)}]\n",
        encoding="utf-8",
    )
    return {k: len(v) for k, v in splits.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--archive", type=Path, default=DATA / "raw" / "archive")
    parser.add_argument("--out", type=Path, default=DATA / "dataset_prepared")
    parser.add_argument("--pseudolabel-weights", default="yolov8n.pt", help="COCO-pretrained YOLO for labelling")
    parser.add_argument("--device", default=None, help='e.g. "0" or "cpu"')
    parser.add_argument("--predict-batch", type=int, default=16)
    parser.add_argument("--max-per-class", type=int, default=None, help="small dry run; omit for the full dataset")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    out = args.out.resolve()
    build = out / ".build"
    counts = clean(args.archive.resolve(), build, args.max_per_class)
    pseudolabel(build, args.pseudolabel_weights, args.device, args.predict_batch)
    sizes = split(build, out)
    (out / "inventory.json").write_text(
        json.dumps({"archive": str(args.archive), "kept_per_class": counts, "splits": sizes,
                    "size": SIZE, "ratios": RATIOS, "seed": SEED,
                    "pseudolabel_weights": args.pseudolabel_weights, "max_per_class": args.max_per_class}, indent=2),
        encoding="utf-8",
    )
    logging.info("Splits %s -> %s", sizes, out / "data.yaml")


if __name__ == "__main__":
    main()
