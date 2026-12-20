"""Score every four-class vehicle checkpoint on the reference test split, for Table E.2.

Run on the bench laptop from the alpr-ga repository, pointing --runs at the runs/vehicle
folder of the model development repository (Deteksi Plat Truk Ilegal):

    python docs/thesis-revisi/item9/compare_checkpoints.py --runs "D:/Deteksi Plat Truk Ilegal/runs/vehicle" --device 0

It writes checkpoints.csv and checkpoints.md next to this script. Paste checkpoints.md
into the chat, or commit both files, so that Table E.2 can list all 17 checkpoints.
"""

import argparse
import csv
import tempfile
from pathlib import Path

import yaml
from ultralytics import YOLO

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# The thesis compared only checkpoints whose class map matches the vehicle detector;
# the two eight-class checkpoints cannot be scored against four-class labels.
CLASSES = ["mobil", "motor", "truk", "bis"]


def find_split(root: Path, value: str) -> Path | None:
    """Find a split's image folder under the dataset root, whatever layout data.yaml was written for."""
    rel = Path(value)
    # As written, with leading ../ removed, then only its last two parts (e.g. valid/images).
    candidates = [root / rel, root / Path(*[p for p in rel.parts if p != ".."]), root / Path(*rel.parts[-2:])]
    return next((c.resolve() for c in candidates if c.is_dir()), None)


def fixed_data_yaml(data: Path) -> Path:
    """Write a copy of data.yaml whose split paths are absolute folders that exist on this machine."""
    spec = yaml.safe_load(data.read_text(encoding="utf-8"))
    root = data.parent
    for split in ("train", "val", "test"):
        if split not in spec:
            continue
        found = find_split(root, str(spec[split]))
        if found is None and split != "train":
            raise SystemExit(f"{split} images not found under {root} (data.yaml says {spec[split]!r})")
        if found is not None:
            spec[split] = str(found)
            print(f"{split}: {found}")
    if "test" not in spec:
        raise SystemExit(f"{data} has no test split")
    spec["path"] = str(root.resolve())
    out = Path(tempfile.gettempdir()) / "compare_checkpoints_data.yaml"
    out.write_text(yaml.safe_dump(spec, allow_unicode=True), encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "dataset_archive" / "data.yaml")
    parser.add_argument("--device", default=None)
    # Each run's best.pt is the checkpoint compared in the thesis; last.pt only resumes training.
    parser.add_argument("--all", action="store_true", help="also score every last.pt")
    args = parser.parse_args()

    # Fail early with a readable message instead of a traceback after loading nothing.
    if not args.runs.is_dir():
        raise SystemExit(f"--runs folder not found: {args.runs}")
    if not args.data.is_file():
        raise SystemExit(f"Dataset file not found: {args.data} (pass --data with the path to data.yaml)")
    data = fixed_data_yaml(args.data)
    found = sorted(args.runs.rglob("*.pt" if args.all else "best.pt"))
    if not found:
        raise SystemExit(f"No .pt files under {args.runs}")
    print(f"Found {len(found)} .pt files under {args.runs}")

    rows, skipped = [], []
    for weights in found:
        print(f"Scoring {weights.relative_to(args.runs)}")
        model = YOLO(str(weights))
        if [model.names[i] for i in sorted(model.names)] != CLASSES:
            skipped.append(f"{weights.relative_to(args.runs)} ({len(model.names)} classes)")
            continue
        # Same settings for every checkpoint (image size 640, default thresholds), as in Chapter 3.
        box = model.val(data=str(data), split="test", imgsz=640, device=args.device,
                        verbose=False, plots=False).box
        p, r = float(box.mp), float(box.mr)
        rows.append({"checkpoint": weights.relative_to(args.runs).as_posix(), "precision": p, "recall": r,
                     "f1": 2 * p * r / (p + r) if p + r else 0.0,
                     "map50": float(box.map50), "map50_95": float(box.map)})

    if not rows:
        raise SystemExit(f"No four-class checkpoint found. Skipped: {', '.join(skipped)}")

    # Highest mAP@50 first; mAP@50-95 settles a tie (Chapter 3 selection rule).
    rows.sort(key=lambda row: (-row["map50"], -row["map50_95"]))
    with (HERE / "checkpoints.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["rank", *rows[0]])
        writer.writeheader()
        for rank, row in enumerate(rows, 1):
            writer.writerow({"rank": rank, **{k: f"{v:.4f}" if isinstance(v, float) else v for k, v in row.items()}})
    lines = ["| Rank | Checkpoint | Precision | Recall | F1 | mAP@50 | mAP@50-95 |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {i} | {r['checkpoint']} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | "
              f"{r['map50']:.3f} | {r['map50_95']:.3f} |" for i, r in enumerate(rows, 1)]
    lines += ["", f"Scored: {len(rows)}. Skipped (class map differs): {', '.join(skipped) or 'none'}."]
    (HERE / "checkpoints.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
