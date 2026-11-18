"""Exercise both GPU runtimes without camera access or model weights."""
import json
import os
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


if __name__ == "__main__":
    result = check_gpu()
    print(json.dumps(result))
    raise SystemExit(0 if result["torch_gpu"] and result["paddle_gpu"] else 2)
