"""The worker on the stand-in clip: real models on the GPU, real-time playback and vehicle tracking."""
import csv
import time
from pathlib import Path

import pytest

from app.schemas.requests import CrossingConfig
from app.services.access_decision import plate_key
from app.worker.settings import WorkerSettings

# The approach line the runbook calibrates for the stand-in clip.
CROSSING = CrossingConfig(line=((.1, .65), (.85, .65)), direction="negative_to_positive")
# Seconds from the first car's crossing to the second's and the third's: the first frames with each
# car's box centre past the line are frames 25, 130 and 432 at 29.97 fps. The worker sees a crossing
# in the first frame it processes after it, a few hundred milliseconds later at most.
CROSSING_INTERVALS = (0, 3.50, 13.58)
CROSSING_LAG = .5
# Two plays show that tracks from the end of the clip do not carry over when it restarts.
PLAYS = 2


@pytest.fixture(scope="module")
def adapter():
    torch = pytest.importorskip("torch")
    pytest.importorskip("paddle")
    if not torch.cuda.is_available():
        pytest.skip("No CUDA GPU")
    settings = WorkerSettings()
    for path in (settings.vehicle_weights, settings.plate_weights):
        if not path or not Path(path).is_file():
            pytest.skip(f"Weights missing: {path}")
    from app.worker.adapters import YoloPaddleAdapter
    adapter = YoloPaddleAdapter(settings)
    adapter.warm_up()
    return adapter


@pytest.fixture(scope="module")
def clip():
    source = WorkerSettings().cctv_source
    if not source or not Path(source).is_file():
        pytest.skip(f"Stand-in clip missing: {source}")
    return Path(source)


def test_each_crossing_of_the_clip_is_one_passage_with_its_confirmed_plate(adapter, clip):
    from app.worker.capture import LatestFrame
    from app.worker.run import CameraTracking
    with open(clip.parent / "ground-truth.csv", newline="") as rows:
        expected = [plate_key(row["expected_plate"]) for row in
                    sorted(csv.DictReader(rows), key=lambda row: int(row["crossing_order"]))]
    tracking = CameraTracking(adapter.detect_vehicles, adapter.read_plates, CROSSING, WorkerSettings())
    capture = LatestFrame(str(clip))
    passages = {play: [] for play in range(1, PLAYS + 1)}
    frame_times, processed = set(), 0
    started = time.monotonic()
    try:
        while time.monotonic() - started < PLAYS * 20:
            frame = capture.take()
            if frame is None:
                time.sleep(.002)
                continue
            if frame.play > PLAYS:
                break
            frame_times.add(frame.captured_at)
            passages[frame.play].extend(tracking.process(frame))
            processed += 1
    finally:
        capture.close()
    elapsed = time.monotonic() - started
    print(f"\n{processed} frames taken in {elapsed:.1f} s")
    for play, found in passages.items():
        first = found[0].crossed_at if found else None
        print(f"play {play}:", [(round((p.crossed_at - first).total_seconds(), 2), p.class_name,
                                 p.winner and p.winner.plate, p.issue) for p in found])
    for found in passages.values():
        assert [passage.winner and passage.winner.key for passage in found] == expected
        assert all(passage.crossed_at in frame_times for passage in found)
        intervals = [(passage.crossed_at - found[0].crossed_at).total_seconds() for passage in found]
        assert all(abs(interval - expected_interval) <= CROSSING_LAG
                   for interval, expected_interval in zip(intervals, CROSSING_INTERVALS)), intervals
