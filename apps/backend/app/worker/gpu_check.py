"""Exercise both GPU runtimes; with --clip, also run the worker's three models together on a video."""
import argparse
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
os.environ.setdefault("FLAGS_allocator_strategy", "auto_growth")


def check_gpu():
    result = {"torch_gpu": False, "paddle_gpu": False}
    for engine in ("torch", "paddle"):
        try:
            if engine == "torch":
                import torch
                result["torch_version"] = torch.__version__
                if not torch.cuda.is_available():
                    raise RuntimeError("GPU_UNAVAILABLE")
                value = (torch.ones(4, device="cuda:0") * 2).sum().cpu().item()
                result["gpu_name"] = torch.cuda.get_device_name(0)
            else:
                import paddle
                result["paddle_version"] = paddle.__version__
                if not paddle.is_compiled_with_cuda():
                    raise RuntimeError("GPU_UNAVAILABLE")
                paddle.set_device("gpu:0")
                value = float((paddle.ones([4]) * 2).sum().numpy())
            result[engine + "_gpu"] = value == 8
        except Exception as error:
            result[engine + "_error"] = type(error).__name__
    return result


def gpu_memory_used_mib():
    # Torch and Paddle keep separate allocators, so only the driver sees the whole process.
    # Windows reports no per-process figure, hence the whole-GPU value.
    output = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total",
                             "--format=csv,noheader,nounits", "--id=0"],
                            capture_output=True, text=True, check=True).stdout
    used, total = (int(value) for value in output.split(","))
    return used, total


def check_models_on_clip(clip):
    import cv2
    import paddle
    import torch
    from app.worker.adapters import YoloPaddleAdapter
    from app.worker.settings import REPOSITORY_ROOT, WorkerSettings

    clip = clip if clip.is_absolute() else REPOSITORY_ROOT / clip
    used_before, total = gpu_memory_used_mib()
    adapter = YoloPaddleAdapter(WorkerSettings())
    capture = cv2.VideoCapture(str(clip))
    if not capture.isOpened():
        raise FileNotFoundError(clip)
    fps = capture.get(cv2.CAP_PROP_FPS)
    # Every 0.2 s, the cadence at which the worker reads a tracked vehicle's plate.
    step = max(1, round(fps * .2))
    readings, failures, used_peak, index = [], Counter(), 0, 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if index % step == 0:
            vehicles = adapter.detect_vehicles(frame)
            for vehicle, observation in zip(vehicles, adapter.read_plates(frame, [v.bbox for v in vehicles])):
                if "plate" in observation:
                    readings.append(f"{index / fps:5.1f}s {vehicle.class_name} {observation['plate']} "
                                    f"ocr={observation['confidence_ocr']:.2f}")
                else:
                    failures[observation["failure_type"]] += 1
            used_peak = max(used_peak, gpu_memory_used_mib()[0])
        index += 1
    capture.release()
    mib = 1024 * 1024
    return {"model_version": adapter.version, "clip": clip.name, "frames": index, "fps": fps,
            "sampled_every_frames": step, "failures": dict(failures),
            "torch_peak_allocated_mib": round(torch.cuda.max_memory_allocated() / mib),
            "torch_peak_reserved_mib": round(torch.cuda.max_memory_reserved() / mib),
            "paddle_peak_allocated_mib": round(paddle.device.cuda.max_memory_allocated() / mib),
            "paddle_peak_reserved_mib": round(paddle.device.cuda.max_memory_reserved() / mib),
            "gpu_used_before_mib": used_before, "gpu_used_peak_mib": used_peak, "gpu_total_mib": total,
            "plate_readings": readings}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip", type=Path, help="video file, relative to the repository root")
    arguments = parser.parse_args()
    result = check_gpu()
    print(json.dumps(result))
    if not (result["torch_gpu"] and result["paddle_gpu"]):
        raise SystemExit(2)
    if arguments.clip:
        print(json.dumps(check_models_on_clip(arguments.clip), indent=1))
