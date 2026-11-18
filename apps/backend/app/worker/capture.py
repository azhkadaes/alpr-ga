from datetime import datetime, timezone
import threading
import time

class LatestFrame:
    """One-slot capture buffer; old frames are overwritten, never queued."""
    def __init__(self, source):
        self.source = source
        self.lock = threading.Lock()
        self.frame = None
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        import cv2
        while not self.stopped.is_set():
            capture = cv2.VideoCapture(self.source, cv2.CAP_FFMPEG,
                                      [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000])
            try:
                while not self.stopped.is_set():
                    success, image = capture.read()
                    if not success:
                        break
                    with self.lock:
                        self.frame = (datetime.now(timezone.utc), image)
            finally:
                capture.release()
            self.stopped.wait(1)

    def take(self):
        with self.lock:
            value, self.frame = self.frame, None
        return value

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=5)
