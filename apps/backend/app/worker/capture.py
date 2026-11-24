from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sys
import threading
import time


@dataclass(frozen=True)
class Frame:
    captured_at: datetime
    image: object
    # Counts the openings of the source. A file starts a new play each time it restarts,
    # and tracking must not join a vehicle at the end of one play to a vehicle in the next.
    play: int


def open_source(cv2, source):
    """Open a video file or a stream URL with FFmpeg, or a webcam by its device index ("0" is a laptop's
    built-in camera). FFmpeg cannot open a webcam by index; on Windows DirectShow opens it in well under
    a second, where Media Foundation, OpenCV's default there, can take several."""
    if source.strip().isdigit():
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
        return cv2.VideoCapture(int(source), backend)
    return cv2.VideoCapture(source, cv2.CAP_FFMPEG,
                            [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])


class LatestFrame:
    """One-slot capture buffer; old frames are overwritten, never queued.

    A stream or a webcam delivers frames as fast as the camera sends them. A file has no camera to pace it,
    so it is played at its own frame rate and restarted at its end, like a camera that never stops.
    Given a number of plays, a file stops after them instead and sets finished once its last frame is
    in the slot, so a scored run covers exactly one play of the clip."""
    def __init__(self, source, plays=None):
        self.source = source
        self.is_file = Path(source).is_file()
        self.plays = plays
        self.lock = threading.Lock()
        self.frame = None
        self.stopped = threading.Event()
        self.finished = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        import cv2
        play = completed = 0
        due = time.monotonic()
        while not self.stopped.is_set():
            capture = open_source(cv2, self.source)
            play += 1
            frame_interval = 1 / capture.get(cv2.CAP_PROP_FPS) if self.is_file and capture.isOpened() else 0
            delivered = 0
            try:
                while not self.stopped.is_set():
                    success, image = capture.read()
                    if not success:
                        break
                    # Frames keep to the file's clock: a frame delivered late (Windows wakes a waiting
                    # thread up to 16 ms late) shortens the wait for the next, so the clip neither
                    # drifts behind real time nor is played faster.
                    if self.stopped.wait(max(0, due - time.monotonic())):
                        break
                    with self.lock:
                        self.frame = Frame(datetime.now(timezone.utc), image, play)
                    due += frame_interval
                    delivered += 1
            finally:
                capture.release()
            if self.is_file and delivered and not self.stopped.is_set():
                completed += 1
                if completed == self.plays:
                    self.finished.set()
                    return
            # A file restarts at once; a dropped stream or an unreadable file is retried after a pause.
            if not self.is_file or not delivered:
                self.stopped.wait(1)

    def take(self):
        with self.lock:
            value, self.frame = self.frame, None
        return value

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=5)
