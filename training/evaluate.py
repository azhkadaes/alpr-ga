"""Detection metrics of a vehicle checkpoint: precision, recall, F1, mAP50, mAP50-95.

    python training/evaluate.py --weights models/vehicle/best.pt --split test

Checkpoints are compared on the test split (highest mAP50, mAP50-95 as tie-break),
as the thesis describes; the test split is therefore also used for selection.

--area-r2 adds an extra diagnostic that the thesis does not report: R² between
the box areas of ground truth and prediction for pairs matched at IoU >= 0.5.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def iou(a: np.ndarray, b: np.ndarray) -> float:
    inter = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    union = area(a) + area(b) - inter
    return inter / union if union > 0 else 0.0


def area(box: np.ndarray) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def ground_truth(label: Path, w: int, h: int) -> tuple[list[int], list[np.ndarray]]:
    classes, boxes = [], []
    if label.is_file():
        for line in label.read_text(encoding="utf-8").split("\n"):
            parts = line.split()
            if len(parts) != 5:
                continue
            cx, cy, bw, bh = map(float, parts[1:])
            classes.append(int(float(parts[0])))
            boxes.append(np.array([(cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h]))
    return classes, boxes


def area_r2(model: YOLO, images: Path, labels: Path, device: str | None) -> tuple[float, int]:
    """Match each prediction, most confident first, to the unused same-class box it overlaps most."""
    truth, predicted = [], []
    for image_path in sorted(images.iterdir()):
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        gt_classes, gt_boxes = ground_truth(labels / f"{image_path.stem}.txt", image.shape[1], image.shape[0])
        if not gt_classes:
            continue
        result = model.predict(source=image, conf=0.25, verbose=False, device=device)[0]
        boxes = result.boxes.xyxy.cpu().numpy()
        classes = result.boxes.cls.cpu().numpy().astype(int)
        used = [False] * len(gt_classes)
        for i in np.argsort(-result.boxes.conf.cpu().numpy()):
            best, best_iou = -1, 0.0
            for j, gt_class in enumerate(gt_classes):
                if not used[j] and gt_class == classes[i] and (overlap := iou(boxes[i], gt_boxes[j])) > best_iou:
                    best, best_iou = j, overlap
            if best >= 0 and best_iou >= 0.5:
                used[best] = True
                truth.append(area(gt_boxes[best]))
                predicted.append(area(boxes[i]))
    y, p = np.array(truth), np.array(predicted)
    ss_tot = float(np.sum((y - y.mean()) ** 2)) if len(y) >= 2 else 0.0
    r2 = 1.0 - float(np.sum((y - p) ** 2)) / ss_tot if ss_tot > 0 else float("nan")
    return r2, len(y)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "dataset_archive" / "data.yaml")
    parser.add_argument("--split", choices=("val", "test"), default="test")
    parser.add_argument("--device", default=None)
    parser.add_argument("--area-r2", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()
    for path in (args.weights, args.data):
        if not path.is_file():
            raise SystemExit(f"Not found: {path}")

    model = YOLO(str(args.weights))
    box = model.val(data=str(args.data.resolve()), split=args.split, device=args.device, verbose=False).box
    precision, recall = float(box.mp), float(box.mr)
    out = {
        "weights": str(args.weights.resolve()),
        "split": args.split,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall > 0 else float("nan"),
        "f1_mean_of_classes": float(np.nanmean(box.f1)),
        "map50": float(box.map50),
        "map50_95": float(box.map),
    }
    if args.area_r2:
        folder = args.data.parent / {"val": "valid", "test": "test"}[args.split]
        out["area_r2"], out["area_r2_pairs"] = area_r2(model, folder / "images", folder / "labels", args.device)

    for key, value in out.items():
        print(f"{key:20} {value:.4f}" if isinstance(value, float) else f"{key:20} {value}")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
