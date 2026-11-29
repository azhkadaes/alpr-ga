"""Download the vehicle dataset from Hugging Face into data/.

    python training/get_dataset.py          prepared splits -> data/dataset_archive/data.yaml
    python training/get_dataset.py --raw    raw images      -> data/raw/archive/{mobil,motor,truk,bis}

The repository is private: log in with `hf auth login` or set HF_TOKEN.
"""

import argparse
import csv
import shutil
import zipfile
from pathlib import Path

from huggingface_hub import snapshot_download

REPO = "azhkadaes/alpr-oikn"
# The data a run used is fixed by this commit; a changed dataset is a new commit and a new pin here.
REVISION = "739cace8e587cdd8b9a6098a5a5cfda9d7a0272d"
DATA = Path(__file__).resolve().parents[1] / "data"
SPLIT_SIZES = {"train": 15826, "valid": 2966, "test": 992}
CLASSES = ["mobil", "motor", "truk", "bis"]


def download(pattern: str) -> Path:
    return Path(snapshot_download(REPO, repo_type="dataset", revision=REVISION, allow_patterns=[pattern]))


def prepared() -> Path:
    root = DATA / "dataset_archive"
    if root.exists():
        shutil.rmtree(root)  # stale files would change the split counts
    for archive in sorted((download("data/*.zip") / "data").glob("dataset_archive-*.zip")):
        with zipfile.ZipFile(archive) as z:
            z.extractall(DATA)
    for split, size in SPLIT_SIZES.items():
        images = len(list((root / split / "images").iterdir()))
        labels = len(list((root / split / "labels").iterdir()))
        if images != size or labels != size:
            raise SystemExit(f"{split}: {images} images and {labels} labels, expected {size} each")
    data_yaml = root / "data.yaml"
    data_yaml.write_text(
        f"path: {root.as_posix()}\ntrain: train/images\nval: valid/images\ntest: test/images\n"
        f"nc: {len(CLASSES)}\nnames: [{', '.join(CLASSES)}]\n",
        encoding="utf-8",
    )
    return data_yaml


def raw() -> Path:
    source = download("raw/*") / "raw"
    if not (source / "archive_restore_manifest.csv").is_file():
        raise SystemExit(f"raw/ is not in {REPO} at revision {REVISION}; update REVISION after the raw upload")
    root = DATA / "raw"
    for archive in sorted(source.glob("dataset-*.zip")):
        with zipfile.ZipFile(archive) as z:
            z.extractall(root)
    # The archive/ folder the preparation script reads is a mapping over dataset/, kept in the manifest.
    with open(source / "archive_restore_manifest.csv", newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            target = root / row["archive_path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / row["dataset_path"], target)
    return root / "archive"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", action="store_true", help="download the raw images instead of the prepared splits")
    args = parser.parse_args()
    print(raw() if args.raw else prepared())


if __name__ == "__main__":
    main()
