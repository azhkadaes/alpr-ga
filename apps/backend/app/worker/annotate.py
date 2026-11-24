"""The worker's view of the camera: the approach line, each tracked vehicle and its latest plate reading,
drawn over the frame so the line can be calibrated and the detections checked by eye."""
import logging
import threading
from pathlib import Path

log = logging.getLogger("alpr.worker")

LINE = (0, 215, 255)
APPROACHING = (255, 160, 0)
CROSSED = (60, 200, 60)
PLATE = (255, 0, 255)
FAILED = (60, 60, 230)


def _label(image, text, origin, color):
    import cv2
    (width, height), baseline = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, .5, 1)
    x, y = int(origin[0]), max(height + baseline, int(origin[1]))
    cv2.rectangle(image, (x, y - height - baseline), (x + width + 4, y), color, -1)
    cv2.putText(image, text, (x + 2, y - baseline), cv2.FONT_HERSHEY_SIMPLEX, .5, (255, 255, 255), 1, cv2.LINE_AA)


def annotate(image, crossing, tracks, readings):
    """Return a copy of the frame with the approach line, the tracks seen in it and their plate readings.

    readings maps a track id to that track's latest plate reading."""
    import cv2
    image = image.copy()
    height, width = image.shape[:2]
    (x1, y1), (x2, y2) = crossing.line
    start, end = (int(x1 * width), int(y1 * height)), (int(x2 * width), int(y2 * height))
    cv2.line(image, start, end, LINE, 2, cv2.LINE_AA)
    # The entry direction: the side of the line a vehicle must cross to, per the sign convention of
    # VehicleFlow._side (positive is to the right of the line's direction in image coordinates).
    middle = ((start[0] + end[0]) // 2, (start[1] + end[1]) // 2)
    length = max(1, ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** .5)
    normal = (-(end[1] - start[1]) / length, (end[0] - start[0]) / length)
    sign = 1 if crossing.direction == "negative_to_positive" else -1
    tip = (int(middle[0] + sign * 40 * normal[0]), int(middle[1] + sign * 40 * normal[1]))
    tail = (int(middle[0] - sign * 40 * normal[0]), int(middle[1] - sign * 40 * normal[1]))
    cv2.arrowedLine(image, tail, tip, LINE, 2, cv2.LINE_AA, tipLength=.35)
    _label(image, "approach line", (start[0], start[1] - 4), LINE)

    for track in tracks:
        if track.missed:
            continue
        color = CROSSED if track.emitted else APPROACHING
        a, b, c, d = map(int, track.bbox)
        cv2.rectangle(image, (a, b), (c, d), color, 2)
        cv2.circle(image, ((a + c) // 2, (b + d) // 2), 4, color, -1)
        reading = readings.get(track.id)
        if track.emitted:
            # A crossed vehicle's plate is no longer read, so its last plate box would be stale.
            plate = reading.get("plate", reading.get("failure_type")) if reading else None
            _label(image, f"#{track.id} crossed {plate or ''}".strip(), (a, b - 2), color)
            continue
        _label(image, f"#{track.id} {track.class_name} {track.confidence:.2f}", (a, b - 2), color)
        if not reading or "plate_box" not in reading:
            continue
        p, q, r, s = reading["plate_box"]
        failed = "failure_type" in reading
        cv2.rectangle(image, (p, q), (r, s), FAILED if failed else PLATE, 2)
        text = reading["failure_type"] if failed else f"{reading['plate']} {reading['confidence_ocr']:.2f}"
        _label(image, text, (p, s + 18), FAILED if failed else PLATE)
    return image


class AnnotatedView:
    """Shows the annotated frames in a window, writes them to a video file, or both."""

    def __init__(self, show: bool, record: Path | None):
        self.show = show
        self.record = record
        self.writer = None
        self.closed = False

    def update(self, image):
        import cv2
        if self.record:
            if self.writer is None:
                self.record.parent.mkdir(parents=True, exist_ok=True)
                # The worker processes a few frames a second, not the camera's rate, so the
                # recording plays at the rate frames were processed.
                self.writer = cv2.VideoWriter(str(self.record), cv2.VideoWriter_fourcc(*"mp4v"), 5,
                                              (image.shape[1], image.shape[0]))
            self.writer.write(image)
        if self.show:
            cv2.imshow("ALPR worker", image)
            # Closing the window or pressing q stops the worker.
            if cv2.waitKey(1) & 0xFF == ord("q") or cv2.getWindowProperty("ALPR worker", cv2.WND_PROP_VISIBLE) < 1:
                self.closed = True

    def close(self):
        import cv2
        if self.writer is not None:
            self.writer.release()
        if self.show:
            cv2.destroyAllWindows()


class LiveFrameSender:
    """Sends the latest annotated frame to the API for the dashboard's live view, off the inference loop.

    Only the newest frame waits to be sent; an older one is dropped. Sending is limited to five frames a
    second, which keeps the worker well under the API's limit of 600 device requests a minute."""
    interval = .2

    def __init__(self, base_url, key):
        import httpx
        self.client = httpx.Client(base_url=base_url.rstrip("/") + "/", headers={"X-Device-Key": key}, timeout=2)
        self.lock = threading.Lock()
        self.image = None
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def update(self, image):
        with self.lock:
            self.image = image

    def run(self):
        import cv2
        import httpx
        failing = False
        while not self.stopped.wait(self.interval):
            with self.lock:
                image, self.image = self.image, None
            if image is None:
                continue
            ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not ok:
                continue
            try:
                self.client.put("worker/live-frame", content=encoded.tobytes(),
                                headers={"Content-Type": "image/jpeg"}).raise_for_status()
                failing = False
            except httpx.HTTPError:
                # A lost live frame only delays the dashboard's view; passages do not depend on it.
                if not failing:
                    log.warning("Live frame delivery failed")
                failing = True

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=5)
        self.client.close()
