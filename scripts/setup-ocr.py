"""Fetch the fixed official English OCR profile and exercise it on GPU."""
import hashlib
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PADDLE_PDX_CACHE_HOME", str(ROOT / "data/paddlex-cache"))
os.environ.setdefault("PADDLE_PDX_MODEL_SOURCE", "BOS")
os.environ.setdefault("FLAGS_allocator_strategy", "auto_growth")


def main():
    import torch
    import paddle
    from paddlex.inference.utils.official_models import official_models
    from paddleocr import PaddleOCR
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    if not torch.cuda.is_available() or not paddle.is_compiled_with_cuda():
        raise RuntimeError("Both GPU runtimes are required")
    assert (torch.ones(4, device="cuda:0") * 2).sum().cpu().item() == 8
    paddle.set_device("gpu:0")
    assert float(paddle.ones([4]).sum().numpy()) == 4
    profiles = {"detection": "PP-OCRv5_mobile_det", "recognition": "en_PP-OCRv5_mobile_rec"}
    manifest = {}
    for folder, name in profiles.items():
        source = Path(official_models[name])
        target = ROOT / "models/ocr" / folder
        if target.exists() and any(target.iterdir()):
            for file in source.rglob("*"):
                if file.is_file():
                    existing = target / file.relative_to(source)
                    if not existing.is_file() or hashlib.sha256(existing.read_bytes()).digest() != hashlib.sha256(file.read_bytes()).digest():
                        raise RuntimeError(f"Existing OCR model differs: {existing}")
        else:
            shutil.copytree(source, target, dirs_exist_ok=True)
        manifest[name] = {str(p.relative_to(target)): hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in target.rglob("*") if p.is_file()}
        print(f"Prepared {name} at {target}", flush=True)
    ocr = PaddleOCR(device="gpu:0", text_detection_model_name=profiles["detection"],
                    text_detection_model_dir=str(ROOT / "models/ocr/detection"),
                    text_recognition_model_name=profiles["recognition"],
                    text_recognition_model_dir=str(ROOT / "models/ocr/recognition"),
                    use_doc_orientation_classify=False, use_doc_unwarping=False,
                    use_textline_orientation=False)
    image = Image.new("RGB", (640, 160), "white")
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 72)
    ImageDraw.Draw(image).text((32, 30), "KT 1234 US", font=font, fill="black")
    evidence = ROOT / "data/integration-verification"
    evidence.mkdir(parents=True, exist_ok=True)
    image.save(evidence / "ocr-pretrained-input.png")
    results = []
    for result in ocr.predict(np.asarray(image), text_rec_score_thresh=0):
        data = result if isinstance(result, dict) else result.json
        data = data() if callable(data) else data
        payload = data.get("res", data)
        results.extend(zip(payload.get("rec_texts", []), map(float, payload.get("rec_scores", []))))
    assert any("".join(text.upper().split()) == "KT1234US" for text, _ in results), results
    report = {"device": "gpu:0", "torch": torch.__version__, "paddle": paddle.__version__,
              "models": manifest, "synthetic_expected": "KT 1234 US", "readings": results,
              "qualification": "Synthetic OCR smoke check only; real camera accuracy unmeasured"}
    (evidence / "ocr-pretrained.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "models"}), flush=True)


if __name__ == "__main__":
    main()
