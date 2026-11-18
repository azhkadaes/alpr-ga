# Offline model checkpoint register

## Vehicle detector

- Runtime path: `models/vehicle/best.pt` (local file, excluded from Git by `/models/`).
- Source: reference repository `Deteksi Plat Truk Ilegal`, run `runs/vehicle/yolo11m_dataset_archive-8/weights/best.pt`.
- SHA-256: `E26CD6757C2396C042001B42566A124A2CF4260C3D182B30AA5A4201CCD99B8C`.
- Size: 40,522,540 bytes.
- Classes in model order: `mobil`, `motor`, `truk`, `bis`.
- Offline comparison: all 17 compatible four-class vehicle checkpoints in the reference repository were evaluated on the same 992 images / 1,441 labeled instances from `dataset_archive/test`, image size 640, Ultralytics 8.4.90, NVIDIA RTX 3050 Ti. This model ranked first: mAP50 0.890, mAP50-95 0.784. The next three were `yolo11m_dataset_archive-7` (0.868 / 0.758), `-6` (0.858 / 0.739), and `-4` (0.853 / 0.728). The two eight-class checkpoints were excluded because their class map does not match `mobil`, `motor`, `truk`, `bis` directly.
- Qualification status: **provisional for offline development only**. No NVR/camera footage, target-position performance, threshold calibration, or physical-gate UAT has been completed.

The weight file is not committed. On another checkout, obtain the same checkpoint from the authorized source and verify its SHA-256 before running real inference. Do not silently substitute a different `best.pt`.

The shared test split is from the reference dataset, not the target CCTV/NVR. These scores rank reference checkpoints under the same offline conditions; they do not establish camera-site accuracy or exclude data overlap in the source dataset. Do not replace this checkpoint using training-log metrics alone.

### Reference dataset

- Reference checkout on this laptop: `D:\oikn\test-alpr\Deteksi Plat Truk Ilegal`.
- Dataset configuration: `config/dataset_archive_local_4class.yaml`. It corrects the stale absolute root in the archived `data.yaml` without changing split membership.
- Split sizes: train 15,826 images, valid 2,966, test 992.
- The test split was used to choose the active checkpoint above, so it is no longer an independent holdout. Use the valid split to pick a checkpoint within a run.

### Promotion gate

Before replacing `models/vehicle/best.pt`, test the candidate on a new, untouched holdout (preferably target-camera footage), check per-class errors and inference speed, and record its source, SHA-256 and model version here. Scores on the reference test split may be reported for continuity but are not an unbiased promotion criterion.

### Unpromoted fine-tuning candidates

A fine-tuning experiment from the active checkpoint (2026-09-29 to 2026-10-07) did not finish. Neither candidate passed the promotion gate, and neither is in use.

| Run (in the reference checkout) | Device | Epochs done | Valid P / R | Valid mAP50 / mAP50-95 | `weights/best.pt` SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `runs/vehicle/ft_archive8_20260929` | RTX 3050 Ti | 3 of 10 | 0.772 / 0.776 | 0.848 / 0.725 | `43800FF64BE808638A6647BC51AA814AD2FCDC5C1D153A70F148D1D012A390EA` |
| `runs/vehicle/ft_archive8_20260929_cpu1` | Core i7-11370H | 3 of 7 | 0.793 / 0.751 | 0.844 / 0.723 | `870A1F591B6EF32028F0FA6E575E8EB1572A4EDAF2F8E68EE4D0E75CDA2CDA0E` |

Both runs used `imgsz=640`, `batch=1`, `optimizer=AdamW`, `lr0=0.0001`, `lrf=0.01`, `seed=42` and the CCTV augmentation preset. The CPU run starts from the GPU run's epoch-3 weights with a fresh optimizer schedule. The GPU run stopped when the Windows GPU driver reset (`nvlddmkm` errors, then `LiveKernelEvent 141`), consistent with a TDR timeout rather than CUDA out-of-memory; long GPU training on this laptop can trigger it. A CPU epoch takes about 8 hours. The training log of `yolo11m_dataset_archive-8` reports valid mAP50 0.861 / mAP50-95 0.752, but a dataset-snapshot mismatch was not ruled out, so these numbers are not a like-for-like comparison with the active checkpoint.

## Plate detector (stand-in)

- Status: **stand-in**. It is not the thesis's plate detector and its results are not Bab 4 results. The thesis's own trained plate detector replaces it by overwriting `models/plate/best.pt` (then updating this section, its SHA-256 and `MODEL_VERSION`); no code changes.
- Runtime path: `models/plate/best.pt` (local file, excluded from Git by `/models/`).
- Source: Hugging Face `morsetechlab/yolov11-license-plate-detection`, file `license-plate-finetune-v1s.pt` (the YOLOv11 small variant) at revision `251a30d7daedca065f56e04b0af04052c907c68f`: https://huggingface.co/morsetechlab/yolov11-license-plate-detection
- Licence: AGPL-3.0, declared as `license: agpl-3.0` in the model card at that revision. The weights are a fine-tune of Ultralytics YOLOv11 on the Roboflow Universe dataset `license-plate-recognition-rxg4e`. AGPL-3.0 allows reuse and modification; software that serves the model over a network must offer its source under the same licence.
- SHA-256: `95E50C25AB7066DD0CA5AEC18FA80349676DB08697780D1149576461174D2381` (matches the Hugging Face LFS object id).
- Size: 19,173,715 bytes.
- Task and classes: `detect`, one class `License_Plate`, which matches `PLATE_CLASS_NAMES` as `licenseplate`. Loads with Ultralytics 8.4.90.
- Known limits from its model card: its reported metrics come from a test split that overlaps the training split, so they overstate accuracy; it was trained primarily on car plates, and motorcycle plates are not guaranteed.

The reference repository's `models/qr/best.pt` is a QR model, **not** a plate detector. Real inference requires both weight files and fails closed if either is absent.

`MODEL_VERSION` in `apps/backend/.env.example` names the three models together: `vehicle-yolo11m-e26cd675+plate-standin-yolo11s-95e50c25+ocr-ppocrv5-mobile-en` (each part is a model and the start of its SHA-256 where it has one file).

## Same-process GPU check on the stand-in clip

`python -m app.worker.gpu_check --clip data/standin/clip.mp4` loads the vehicle detector, the stand-in plate detector and PaddleOCR (`PP-OCRv5_mobile_det`, `en_PP-OCRv5_mobile_rec`) through the worker's own adapter in one process. It then runs them every 0.2 s on the stand-in clip described in `docs/WINDOWS_RUNBOOK.md`. Measured on 2026-11-18 with the NVIDIA RTX 3050 Ti Laptop GPU (4,096 MiB), Torch 2.6.0+cu124, Paddle 3.3.1:

| Measure | MiB |
| --- | --- |
| Torch peak allocated / reserved | 233 / 270 |
| Paddle peak allocated / reserved | 144 / 273 |
| Whole GPU before loading the models (`nvidia-smi`) | 96 |
| Whole GPU peak while running (`nvidia-smi`) | 688 |

Torch and Paddle keep separate allocators, so the `nvidia-smi` figure is the one that counts against the 4 GB; Windows reports no per-process figure, so it is the whole GPU, which was otherwise idle (0 MiB). All three models fit with about 3.4 GB to spare.

What the models read: plate readings for each of the clip's three approaching cars, `B 1020 ZFN` (7 readings at OCR confidence 0.94–0.98, plus one at 0.00), `B 2082 TKE` (3 readings, 0.94–0.98) and `B 1134 RFW` (8 readings as `B1134 RFW`/`B 1134 RFW`, 0.79–0.96, plus 2 misread as `B 1134 RFV`). There were also stray readings from partial or departing vehicles (for example `A1AA`, `ZH 103`, `B13EY`, `BT13ZFW`) and the rear plate `F 4996 EJ` of a departing motorcycle. Of the vehicle boxes sampled, which include parked and departing vehicles, 229 had no plate detected and 114 had a plate that OCR could not turn into a valid plate. A dry run of the worker's tracker (`VehicleFlow`) on the same clip, with the approach line from the runbook, gave four crossings: `B 1020 ZFN` twice, because the vehicle detector labelled the car both `truk` and `bis` and each label got its own track; `B 2082 TKE` once, as a recognition failure, because only one reading fell inside the confirmation window; and `B 1134 RFW` once. These are stand-in results, not Bab 4 results.

Reading every frame of the clip showed why `B 2082 TKE` had so few readings: the plate detector found its plate in nearly every frame, but OCR read `8 2082 TKE` in most of them (`B 2082 TKE` only in frames 107–110, 128, 130, 134 and 135), which fails the plate pattern. The worker now reads a separate leading group of lookalike digits as the region letters. With that, the tracker changes described in the runbook (class-agnostic boxes, weak boxes that only continue a track, a 1.5 s confirmation window) and the clip played in real time, the worker gives exactly `B 1020 ZFN`, `B 2082 TKE` and `B 1134 RFW`, in that order, in each play: on 2026-11-18, on mains power, in three runs of the GPU test (two plays each) and in five consecutive plays of the real worker publishing to the API. It processed 5 to 7 frames a second; on battery in the silent power scheme the same pipeline reached about 3 and missed passages.

## QR detector

- Local path: `models/qr/best.pt` (excluded from Git by `/models/`).
- Source: reference repository `Deteksi Plat Truk Ilegal`, `models/qr/best.pt`.
- SHA-256: `0F293E5A25A89454CBD96C70B684EE707298D5CE45C3D631BBD1A0BBC6C5CE83`.
- Size: 6,247,331 bytes.
- Status: copied for later evaluation only. The current `alpr-ga` worker has no QR inference stage, and this file is not used as a plate detector.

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
