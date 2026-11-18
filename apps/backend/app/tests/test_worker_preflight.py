import sys
from types import SimpleNamespace

import pytest

from app.worker.adapters import InferenceSetupError, YoloPaddleAdapter
from app.worker.settings import WorkerSettings


def settings(weights, **values):
    # Ignore the local .env so each test states the configuration it depends on.
    return WorkerSettings(_env_file=None, vehicle_weights=weights[0], plate_weights=weights[1],
                          model_version="qualified-model-v1", **values)


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    weights = []
    for name in ("vehicle.pt", "plate.pt"):
        path = tmp_path / name
        path.write_bytes(b"controlled model stub")
        weights.append(path)
    calls = []
    tensor = SimpleNamespace(cpu=lambda: None, numpy=lambda: None)
    torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: True),
                            ones=lambda *args, **kwargs: calls.append(("torch", kwargs)) or tensor)
    paddle = SimpleNamespace(is_compiled_with_cuda=lambda: True,
                             set_device=lambda device: calls.append(("paddle", device)),
                             ones=lambda *args: tensor)
    plate_model = SimpleNamespace(names={0: "license_plate"}, task="detect")
    vehicle_model = SimpleNamespace(names={0: "mobil", 1: "motor", 2: "truk", 3: "bis"}, task="detect")
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "paddle", paddle)
    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=lambda path: vehicle_model if path == weights[0] else plate_model))
    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(PaddleOCR=lambda **kwargs: calls.append(("ocr", kwargs)) or object()))
    return weights, calls, torch, plate_model


def test_gpu_runtime_failure_blocks_instead_of_falling_back_to_cpu(runtime):
    weights, calls, torch, _ = runtime
    def unavailable(*args, **kwargs):
        raise RuntimeError("controlled GPU runtime failure")
    torch.ones = unavailable
    with pytest.raises(InferenceSetupError, match="GPU_UNAVAILABLE"):
        YoloPaddleAdapter(settings(weights))
    assert not any(engine == "ocr" for engine, _ in calls)


def test_vehicle_or_qr_weights_cannot_substitute_for_plate_detector(runtime):
    weights, _, _, model = runtime
    model.names = {0: "QR"}
    with pytest.raises(InferenceSetupError, match="MODEL_CLASSES_INVALID"):
        YoloPaddleAdapter(settings(weights))


def test_explicit_local_ocr_models_and_gpu_device_are_required(runtime, tmp_path):
    weights, calls, _, _ = runtime
    with pytest.raises(InferenceSetupError, match="OCR_MODELS_MISSING"):
        YoloPaddleAdapter(settings(weights))
    detection = tmp_path / "ocr-detection"
    recognition = tmp_path / "ocr-recognition"
    detection.mkdir()
    recognition.mkdir()
    YoloPaddleAdapter(settings(weights, paddle_det_model_dir=detection, paddle_rec_model_dir=recognition))
    config = next(value for engine, value in calls if engine == "ocr")
    assert config["device"] == "gpu:0"
    assert config["text_detection_model_dir"] == str(detection)
    assert config["text_recognition_model_dir"] == str(recognition)
    assert config["text_detection_model_name"] == "PP-OCRv5_mobile_det"
    assert config["text_recognition_model_name"] == "en_PP-OCRv5_mobile_rec"
    assert ("torch", {"device": "cuda:0"}) in calls
    assert ("paddle", "gpu:0") in calls
