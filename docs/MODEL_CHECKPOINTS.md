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

## Plate detector

Expected runtime path: `models/plate/best.pt`. No matching plate-detector checkpoint has been identified in the reference repository. Its `models/qr/best.pt` is a QR model, **not** a plate detector. Leave the plate path empty until a plate detector with known provenance and validation is supplied. Real inference requires both weight files and must fail closed if either is absent.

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
