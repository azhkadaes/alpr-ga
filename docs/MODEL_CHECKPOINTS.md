# Offline model checkpoint register

## Vehicle detector

- Runtime path: `models/vehicle/best.pt` (local file, excluded from Git by `/models/`), downloaded by `scripts/setup-worker.ps1`.
- Source: private Hugging Face model repository `azhkadaes/alpr-oikn-vehicle`, file `best.pt` at revision `881ca04493cac8acf855d4512adfb94a7861ad78`. It is `runs/vehicle/yolo11m_dataset_archive-8/weights/best.pt` from the model development repository `Deteksi Plat Truk Ilegal`.
- SHA-256: `E26CD6757C2396C042001B42566A124A2CF4260C3D182B30AA5A4201CCD99B8C`.
- Size: 40,522,540 bytes.
- Classes in model order: `mobil`, `motor`, `truk`, `bis`.
- Training: a chain of fine-tunes on a Linux GPU workstation with Ultralytics 8.4.46, each run starting from the previous run's `last.pt`: `yolo11m.pt` → `-4` (22 epochs) → `-6` (8) → `-7` (24) → `-8` (50, lr0 0.0001; the others 0.001), 104 epochs in all, imgsz 640, batch 6, seed 42 and the CCTV augmentation. Each run's `args.yaml` and `results.csv` are in the model repository under `runs/`. `training/train.py` runs this recipe as one 104-epoch run.
- Offline comparison: all 17 compatible four-class vehicle checkpoints in the reference repository were evaluated on the same 992 images / 1,441 labeled instances from `dataset_archive/test`, image size 640, Ultralytics 8.4.90, NVIDIA RTX 3050 Ti. This model ranked first: mAP50 0.890, mAP50-95 0.784. The next three were `yolo11m_dataset_archive-7` (0.868 / 0.758), `-6` (0.858 / 0.739), and `-4` (0.853 / 0.728). The two eight-class checkpoints were excluded because their class map does not match `mobil`, `motor`, `truk`, `bis` directly.
- Reproduced on 2026-11-29 with `python training/evaluate.py --weights models/vehicle/best.pt --split test --device 0` on the test split downloaded from Hugging Face: precision 0.8337, recall 0.7876, F1 0.8100, mAP50 0.8896, mAP50-95 0.7834.
- Qualification status: **provisional for offline development only**. No NVR/camera footage, target-position performance, threshold calibration, or physical-gate UAT has been completed.

Do not silently substitute a different `best.pt`: `setup-worker.ps1` keeps an existing file, so delete it before switching revisions, and check the SHA-256 above on a copy that did not come from Hugging Face.

The shared test split is from the reference dataset, not the target CCTV/NVR. These scores rank reference checkpoints under the same offline conditions; they do not establish camera-site accuracy or exclude data overlap in the source dataset. Do not replace this checkpoint using training-log metrics alone.

### Dataset

- Private Hugging Face dataset repository `azhkadaes/alpr-oikn` at commit `739cace8e587cdd8b9a6098a5a5cfda9d7a0272d`, downloaded by `training/get_dataset.py` into `data/dataset_archive`. The prepared splits are unchanged since commit `9de5e2fc`, which the scores above were reproduced on; `739cace8` adds the raw images under `raw/`.
- Raw images: `training/get_dataset.py --raw` downloads the 35,617 unmodified source images and rebuilds from them, with `raw/archive_restore_manifest.csv`, the 34,517-image `archive/` folder (mobil 13,921, motor 16,631, truk 1,730, bis 2,235) that `training/prepare_dataset.py` reads, into `data/raw/archive`.
- Split sizes: train 15,826 images, valid 2,966, test 992; `get_dataset.py` stops if they differ.
- The test split was used to choose the active checkpoint above, so it is no longer an independent holdout. Use the valid split to pick a checkpoint within a run.

### Promoting a new checkpoint

Before replacing `models/vehicle/best.pt`, test the candidate on a new, untouched holdout (preferably target-camera footage), check per-class errors and inference speed. Scores on the reference test split (`training/evaluate.py --split test`) may be reported for continuity but are not an unbiased promotion criterion. Then upload it to `azhkadaes/alpr-oikn-vehicle` with its `args.yaml` and `results.csv`, put the new revision in `scripts/setup-worker.ps1` and `MODEL_VERSION`, and record its source, revision, SHA-256 and scores here.

### Unpromoted fine-tuning candidates

A fine-tuning experiment from the active checkpoint (2026-09-29 to 2026-10-07) did not finish. Neither candidate passed the promotion gate, and neither is in use.

| Run (in the reference checkout) | Device | Epochs done | Valid P / R | Valid mAP50 / mAP50-95 | `weights/best.pt` SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `runs/vehicle/ft_archive8_20260929` | RTX 3050 Ti | 3 of 10 | 0.772 / 0.776 | 0.848 / 0.725 | `43800FF64BE808638A6647BC51AA814AD2FCDC5C1D153A70F148D1D012A390EA` |
| `runs/vehicle/ft_archive8_20260929_cpu1` | Core i7-11370H | 3 of 7 | 0.793 / 0.751 | 0.844 / 0.723 | `870A1F591B6EF32028F0FA6E575E8EB1572A4EDAF2F8E68EE4D0E75CDA2CDA0E` |

Both runs used `imgsz=640`, `batch=1`, `optimizer=AdamW`, `lr0=0.0001`, `lrf=0.01`, `seed=42` and the CCTV augmentation preset. The CPU run starts from the GPU run's epoch-3 weights with a fresh optimizer schedule. The GPU run stopped when the Windows GPU driver reset (`nvlddmkm` errors, then `LiveKernelEvent 141`), consistent with a TDR timeout rather than CUDA out-of-memory; long GPU training on this laptop can trigger it. A CPU epoch takes about 8 hours. The training log of `yolo11m_dataset_archive-8` reports valid mAP50 0.861 / mAP50-95 0.752, but a dataset-snapshot mismatch was not ruled out, so these numbers are not a like-for-like comparison with the active checkpoint.

## Plate detector

- Status: the pretrained plate detector the system uses, and the one behind the Bab 4 results. This project trains no plate detector.
- Runtime path: `models/plate/best.pt` (local file, excluded from Git by `/models/`), downloaded by `scripts/setup-worker.ps1`.
- Source: Hugging Face `morsetechlab/yolov11-license-plate-detection`, file `license-plate-finetune-v1s.pt` (the YOLOv11 small variant) at revision `251a30d7daedca065f56e04b0af04052c907c68f`: https://huggingface.co/morsetechlab/yolov11-license-plate-detection
- Licence: AGPL-3.0, declared as `license: agpl-3.0` in the model card at that revision. The weights are a fine-tune of Ultralytics YOLOv11 on the Roboflow Universe dataset `license-plate-recognition-rxg4e`. AGPL-3.0 allows reuse and modification; software that serves the model over a network must offer its source under the same licence.
- SHA-256: `95E50C25AB7066DD0CA5AEC18FA80349676DB08697780D1149576461174D2381` (matches the Hugging Face LFS object id).
- Size: 19,173,715 bytes.
- Task and classes: `detect`, one class `License_Plate`, which matches `PLATE_CLASS_NAMES` as `licenseplate`. Loads with Ultralytics 8.4.90.
- Known limits from its model card: its reported metrics come from a test split that overlaps the training split, so they overstate accuracy; it was trained primarily on car plates, and motorcycle plates are not guaranteed.

Real inference requires both weight files and fails closed if either is absent.

`MODEL_VERSION` in `apps/backend/.env.example` names the three models together, each with the start of its pinned Hugging Face revision: `vehicle=yolo11m_dataset_archive-8@881ca04+plate=lp-yolov11s@251a30d+ocr=ppocrv5-mobile-en`. Every passage stores it, so it must stay within 100 characters.

## Same-process GPU check on the stand-in clip

`python -m app.worker.gpu_check --clip data/standin/clip.mp4` loads the vehicle detector, the plate detector and PaddleOCR (`PP-OCRv5_mobile_det`, `en_PP-OCRv5_mobile_rec`) through the worker's own adapter in one process. It then runs them every 0.2 s on the stand-in clip described in `docs/WINDOWS_RUNBOOK.md`. Measured on 2026-11-18 with the NVIDIA RTX 3050 Ti Laptop GPU (4,096 MiB), Torch 2.6.0+cu124, Paddle 3.3.1:

| Measure | MiB |
| --- | --- |
| Torch peak allocated / reserved | 233 / 270 |
| Paddle peak allocated / reserved | 144 / 273 |
| Whole GPU before loading the models (`nvidia-smi`) | 96 |
| Whole GPU peak while running (`nvidia-smi`) | 688 |

Torch and Paddle keep separate allocators, so the `nvidia-smi` figure is the one that counts against the 4 GB; Windows reports no per-process figure, so it is the whole GPU, which was otherwise idle (0 MiB). All three models fit with about 3.4 GB to spare.

What the models read: plate readings for each of the clip's three approaching cars, `B 1020 ZFN` (7 readings at OCR confidence 0.94–0.98, plus one at 0.00), `B 2082 TKE` (3 readings, 0.94–0.98) and `B 1134 RFW` (8 readings as `B1134 RFW`/`B 1134 RFW`, 0.79–0.96, plus 2 misread as `B 1134 RFV`). There were also stray readings from partial or departing vehicles (for example `A1AA`, `ZH 103`, `B13EY`, `BT13ZFW`) and the rear plate `F 4996 EJ` of a departing motorcycle. Of the vehicle boxes sampled, which include parked and departing vehicles, 229 had no plate detected and 114 had a plate that OCR could not turn into a valid plate. A dry run of the worker's tracker (`VehicleFlow`) on the same clip, with the approach line from the runbook, gave four crossings: `B 1020 ZFN` twice, because the vehicle detector labelled the car both `truk` and `bis` and each label got its own track; `B 2082 TKE` once, as a recognition failure, because only one reading fell inside the confirmation window; and `B 1134 RFW` once.

Reading every frame of the clip showed why `B 2082 TKE` had so few readings: the plate detector found its plate in nearly every frame, but OCR read `8 2082 TKE` in most of them (`B 2082 TKE` only in frames 107–110, 128, 130, 134 and 135), which fails the plate pattern. The worker now reads a separate leading group of lookalike digits as the region letters. With that, the tracker changes described in the runbook (class-agnostic boxes, weak boxes that only continue a track, a 1.5 s confirmation window) and the clip played in real time, the worker gives exactly `B 1020 ZFN`, `B 2082 TKE` and `B 1134 RFW`, in that order, in each play: on 2026-11-18, on mains power, in three runs of the GPU test (two plays each) and in five consecutive plays of the real worker publishing to the API. It processed 5 to 7 frames a second; on battery in the silent power scheme the same pipeline reached about 3 and missed passages.

## OCR models

Official pretrained PaddleOCR models, fetched from PaddleX's official model source by `scripts/setup-ocr.py` (see the runbook).

| Model | Local path | File | SHA-256 |
| --- | --- | --- | --- |
| `PP-OCRv5_mobile_det` | `models/ocr/detection` | `inference.json` | `05feef1acb00aa4cd7362b15f7f501fc4f99d7b1fa73c1c871e0c7b1504b0f5c` |
| | | `inference.pdiparams` | `afa1820cb16c1fd0dad589d0f8b389139061c1ef6d68019685fd07be997dda5b` |
| | | `inference.yml` | `98069072e1b6b37d727fd9d9f11725faa46d6ea0de012f2ed26caea011c37699` |
| `en_PP-OCRv5_mobile_rec` | `models/ocr/recognition` | `inference.json` | `fd1b6ec722ea841a72d3ba43e527df1d1066d5d7808e0503ee3eec7265188753` |
| | | `inference.pdiparams` | `3ec8a97ed6cefe8568d3e2ee90bb193299b566a7661aa4fd52d224b96b59f66b` |
| | | `inference.yml` | `27e91d0582f40168aa218303c76e184bc78fa7a5d105aad0cfbad8458b441067` |

Qualification status: on 2026-11-13, both models ran on the GPU in the same process as Torch and read a synthetic `KT 1234 US` image exactly (confidence 0.9986). That is a smoke check only. Real-plate OCR accuracy and the GPU memory use of the full pipeline (vehicle detector, plate detector and OCR together) are unmeasured.
