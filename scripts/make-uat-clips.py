"""Rebuild the two recorded-footage UAT clips in data/uat-footage/ from the ignored Pexels footage.

queue.mp4 is the dense-traffic clip: source frames 794-1152 of the 4K download, the whole frame
scaled to 1920x1080. night-simulated.mp4 is the stand-in clip darkened to simulate low light.
The darkening parameters were fixed before any run, so a result cannot have been tuned to them.
Run from the repository root with the worker environment:

    .\\.venv-worker\\Scripts\\python.exe scripts\\make-uat-clips.py
"""
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/standin/source/pexels-3637915-uhd.mp4"
STANDIN = ROOT / "data/standin/clip.mp4"
OUT = ROOT / "data/uat-footage"
DENSE_FRAMES = range(794, 1153)
# 8% of the light on a linear scale, Gaussian sensor noise and a slight blur.
LIGHT, NOISE, SEED = .08, .0015, 1


def writer(path, capture):
    size = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    return cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), capture.get(cv2.CAP_PROP_FPS), size)


def dense_traffic():
    source = cv2.VideoCapture(str(SOURCE))
    fps = source.get(cv2.CAP_PROP_FPS)
    out = cv2.VideoWriter(str(OUT / "queue.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (1920, 1080))
    index = -1
    while index < DENSE_FRAMES[-1] and source.grab():
        index += 1
        if index in DENSE_FRAMES:
            _, frame = source.retrieve()
            out.write(cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_AREA))
    out.release()
    return index - DENSE_FRAMES[0] + 1


def low_light():
    source = cv2.VideoCapture(str(STANDIN))
    out = writer(OUT / "night-simulated.mp4", source)
    rng = np.random.default_rng(SEED)
    # Work on linear light: decode the sRGB-like gamma, scale, add noise, encode again.
    table = (np.arange(256) / 255.) ** 2.2 * LIGHT
    count = 0
    while True:
        ok, frame = source.read()
        if not ok:
            break
        linear = cv2.GaussianBlur(table[frame].astype(np.float32), (3, 3), 0)
        linear += rng.normal(0, NOISE, linear.shape).astype(np.float32)
        out.write((np.clip(linear, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8))
        count += 1
    out.release()
    return count


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    print("queue.mp4:", dense_traffic(), "frames")
    print("night-simulated.mp4:", low_light(), "frames")
