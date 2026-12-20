"""Evaluate the selected vehicle checkpoint in full on the reference test split, for Tables 4.2, 4.3 and 4.10.

Run on the bench laptop from the alpr-ga repository, with the same --data as compare_checkpoints.py:

    python docs/thesis-revisi/item9/evaluate_selected.py --weights "D:/.../runs/vehicle/yolo11m_dataset_archive-8/weights/best.pt" --data "D:/.../dataset_archive/data.yaml" --device cpu

It prints the overall and per-class scores to four decimals, writes them to selected.md next to this
script, and saves the precision-recall curve and other validator plots under selected_plots/.
"""

import argparse
from collections import Counter
from datetime import date
from pathlib import Path

import yaml
from ultralytics import YOLO

from compare_checkpoints import CLASSES, HERE, fixed_data_yaml


def count_labels(data: Path) -> Counter:
    """Count the labeled boxes of each class in the test split (labels/ sits beside images/)."""
    images = Path(yaml.safe_load(data.read_text(encoding="utf-8"))["test"])
    counts = Counter()
    for label in (images.parent / "labels").glob("*.txt"):
        for line in label.read_text(encoding="utf-8").splitlines():
            if line.strip():
                counts[int(line.split()[0])] += 1
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--device", default=None)
    args = parser.parse_args()
    if not args.weights.is_file():
        raise SystemExit(f"Checkpoint not found: {args.weights}")

    data = fixed_data_yaml(args.data)
    model = YOLO(str(args.weights))
    # Same settings as the checkpoint comparison (image size 640, default thresholds), with plots kept.
    metrics = model.val(data=str(data), split="test", imgsz=640, device=args.device,
                        plots=True, project=str(HERE), name="selected_plots", exist_ok=True)
    box = metrics.box
    p, r = float(box.mp), float(box.mr)
    lines = [f"Evaluated {date.today().isoformat()}: {args.weights}", "",
             "| Precision | Recall | F1 | mAP@50 | mAP@50-95 |", "|---|---|---|---|---|",
             f"| {p:.4f} | {r:.4f} | {2 * p * r / (p + r):.4f} | {box.map50:.4f} | {box.map:.4f} |", "",
             "| Class | Labeled vehicles | Precision | Recall | AP@50 | AP@50-95 |", "|---|---|---|---|---|---|"]
    counts = count_labels(data)
    for i, c in enumerate(box.ap_class_index):
        cp, cr, ap50, ap = box.class_result(i)
        lines.append(f"| {CLASSES[int(c)]} | {counts[int(c)]} | {cp:.4f} | {cr:.4f} | {ap50:.4f} | {ap:.4f} |")
    (HERE / "selected.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
