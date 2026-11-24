import time

import cv2
import numpy as np

from app.worker.capture import LatestFrame

FPS = 30
FRAMES = 30


def write_video(path):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (64, 48))
    for index in range(FRAMES):
        # Each frame's brightness carries its index, so the reader can tell which frame it got.
        writer.write(np.full((48, 64, 3), index * 8, np.uint8))
    writer.release()


def test_a_video_file_plays_at_its_own_frame_rate_and_restarts_at_its_end(tmp_path):
    path = tmp_path / "clip.avi"
    write_video(path)
    capture = LatestFrame(str(path))
    frames = []
    try:
        deadline = time.monotonic() + 3 * FRAMES / FPS + 2
        while time.monotonic() < deadline and not any(frame.play == 3 for frame in frames):
            frame = capture.take()
            if frame is None:
                time.sleep(.002)
                continue
            frames.append(frame)
            # Stand in for the worker reading the frame: Python work that holds the interpreter.
            busy_until = time.perf_counter() + .05
            while time.perf_counter() < busy_until:
                pass
    finally:
        capture.close()
    shown = [(frame.play, round(frame.image.mean() / 8), frame.captured_at.timestamp()) for frame in frames]
    assert [play for play, _, _ in shown][-1] == 3
    second_play = [index for play, index, _ in shown if play == 2]
    # While the worker is busy, newer frames replace the one waiting, so some are never seen.
    assert second_play == sorted(set(second_play)) and len(second_play) < FRAMES
    assert second_play[0] <= 2 and second_play[-1] >= FRAMES - 3
    # Every frame is shown when the file's clock says, across the restarts: neither faster than the
    # frame rate, nor drifting behind it, nor pausing between plays.
    lateness = [at - ((play - 1) * FRAMES + index) / FPS for play, index, at in shown]
    assert max(lateness) - min(lateness) < .1, lateness


def test_a_video_file_given_one_play_stops_after_its_last_frame(tmp_path):
    path = tmp_path / "clip.avi"
    write_video(path)
    capture = LatestFrame(str(path), plays=1)
    frames = []
    try:
        deadline = time.monotonic() + 2 * FRAMES / FPS + 2
        while time.monotonic() < deadline:
            played = capture.finished.is_set()
            frame = capture.take()
            if frame is None and played:
                break
            if frame is None:
                time.sleep(.002)
                continue
            frames.append(frame)
        # Nothing arrives once the play is over: the file is not restarted.
        time.sleep(.2)
        assert capture.take() is None
    finally:
        capture.close()
    assert capture.finished.is_set()
    assert {frame.play for frame in frames} == {1}
    assert round(frames[-1].image.mean() / 8) == FRAMES - 1


def test_a_webcam_is_opened_by_its_device_index_and_a_file_or_stream_with_ffmpeg(monkeypatch):
    from app.worker import capture

    opened = []
    monkeypatch.setattr(cv2, "VideoCapture", lambda source, backend, *params: opened.append((source, backend)))
    monkeypatch.setattr(capture.sys, "platform", "win32")
    capture.open_source(cv2, "0")
    capture.open_source(cv2, "rtsp://camera-host/stream")
    assert opened == [(0, cv2.CAP_DSHOW), ("rtsp://camera-host/stream", cv2.CAP_FFMPEG)]
