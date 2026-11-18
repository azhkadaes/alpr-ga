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

An experimental fine-tuning run from this checkpoint was started on 2026-09-29. See `docs/VEHICLE_FINETUNE_20260929.md`. Its output is not the active model unless it passes the documented promotion gate.

## Plate detector

Expected runtime path: `models/plate/best.pt`. No matching plate-detector checkpoint has been identified in the reference repository. Its `models/qr/best.pt` is a QR model, **not** a plate detector. Leave the plate path empty until a plate detector with known provenance and validation is supplied. Real inference requires both weight files and must fail closed if either is absent.

## QR detector

- Local path: `models/qr/best.pt` (excluded from Git by `/models/`).
- Source: reference repository `Deteksi Plat Truk Ilegal`, `models/qr/best.pt`.
- SHA-256: `0F293E5A25A89454CBD96C70B684EE707298D5CE45C3D631BBD1A0BBC6C5CE83`.
- Size: 6,247,331 bytes.
- Status: copied for later evaluation only. The current `alpr-ga` worker has no QR inference stage, and this file is not used as a plate detector.
