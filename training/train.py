"""Train the YOLO11m vehicle detector.

    python training/get_dataset.py
    python training/train.py --device 0

The recipe is the one behind the deployed checkpoint (yolo11m_dataset_archive-8),
run as a single training: that checkpoint came from a chain of fine-tunes
(-4, -6, -7, -8) totalling 104 epochs from yolo11m.pt, with these settings.
The chain's own args.yaml and results.csv are in the azhkadaes/alpr-oikn-vehicle
model repository. The weights to deploy are runs/<name>/weights/best.pt.
"""

import argparse
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]

RECIPE = {
    "imgsz": 640,
    "batch": 6,
    "epochs": 104,
    "patience": 30,
    "seed": 42,
    "optimizer": "auto",
    "lr0": 0.001,
    "workers": 4,
    # Augmentation for fixed CCTV views: colour and mild geometry changes, never upside down.
    "hsv_h": 0.015,
    "hsv_s": 0.65,
    "hsv_v": 0.45,
    "degrees": 3.0,
    "translate": 0.08,
    "scale": 0.45,
    "shear": 0.0,
    "perspective": 0.0002,
    "flipud": 0.0,
    "fliplr": 0.5,
    "mosaic": 1.0,
    "mixup": 0.05,
    "copy_paste": 0.05,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "dataset_archive" / "data.yaml")
    parser.add_argument("--model", default="yolo11m.pt", help="starting weights")
    parser.add_argument("--name", default="yolo11m_vehicle")
    parser.add_argument("--device", default=None, help='e.g. "0" or "cpu"')
    parser.add_argument("--epochs", type=int, default=RECIPE["epochs"])
    parser.add_argument("--batch", type=int, default=RECIPE["batch"], help="lower it if the GPU runs out of memory")
    parser.add_argument("--fraction", type=float, default=1.0, help="share of the training images; 0.01 for a smoke run")
    args = parser.parse_args()
    if not args.data.is_file():
        raise SystemExit(f"Dataset config not found: {args.data} (run training/get_dataset.py)")

    model = YOLO(args.model)
    model.train(
        **{**RECIPE, "epochs": args.epochs, "batch": args.batch},
        data=str(args.data.resolve()),
        fraction=args.fraction,
        device=args.device,
        project=str(ROOT / "runs"),
        name=args.name,
    )
    print(Path(model.trainer.save_dir) / "weights" / "best.pt")


if __name__ == "__main__":
    main()
