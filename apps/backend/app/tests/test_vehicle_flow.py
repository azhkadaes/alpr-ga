from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.worker.vehicle_flow import VehicleDetection, VehicleFlow


def vehicle(center_x, center_y=30, class_name="truk"):
    return VehicleDetection((center_x - 15, center_y - 10,
                             center_x + 15, center_y + 10), class_name, .9)


def plate_observation(plate):
    return {"plate": plate, "raw_ocr_text": plate, "confidence_ocr": .9,
            "confidence_detection": .9, "detection_threshold": .25,
            "snapshot": plate.encode, "sharpness": 40.0,
            "plate_width": 100, "plate_height": 30, "crop_clipped": False}


def each(read):
    return lambda detections: [read(detection) for detection in detections]


def test_crossing_uses_each_vehicles_own_ocr_and_emits_once():
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    passages = []
    for index, x in enumerate((30, 40, 50, 60, 70, 80)):
        detections = [vehicle(x, 25), vehicle(x, 75)]
        passages.extend(flow.process_frame(
            start + timedelta(milliseconds=250 * index), (100, 100), detections,
            each(lambda detection: plate_observation(
                "KT 1234 US" if detection.bbox[1] < 50 else "KT 5678 US")),
        ))
    assert len(passages) == 2
    assert {passage.winner.key for passage in passages} == {"KT1234US", "KT5678US"}
    assert len({passage.track_id for passage in passages}) == 2
    assert len({passage.client_passage_id for passage in passages}) == 2


def test_a_vehicle_whose_label_changes_between_frames_is_one_passage_of_its_most_confident_class():
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    labels = [("truk", .6), ("bis", .8), ("mobil", .5), ("bis", .7), ("truk", .6), ("mobil", .4)]
    passages = []
    for index, (x, (class_name, confidence)) in enumerate(zip((30, 40, 50, 60, 70, 80), labels)):
        box = VehicleDetection((x - 15, 20, x + 15, 40), class_name, confidence)
        passages.extend(flow.process_frame(start + timedelta(milliseconds=250 * index), (100, 100), [box],
                                           each(lambda _detection: plate_observation("KT 1234 US"))))
    assert len(passages) == 1
    assert passages[0].class_name == "bis"
    assert passages[0].winner.key == "KT1234US"


def test_spacing_variants_vote_for_same_vehicle_plate():
    flow = VehicleFlow(((.5, 0), (.5, 1)), ocr_interval_seconds=0)
    start = datetime.now(timezone.utc)
    reads = iter(("KT 1234 US", "KT1234US", "KT 1234 UA", "KT1234US"))
    passages = []
    for index, x in enumerate((30, 40, 50, 60)):
        passages.extend(flow.process_frame(
            start + timedelta(milliseconds=150 * index), (100, 100), [vehicle(x)],
            each(lambda _detection: plate_observation(next(reads))),
        ))
    assert len(passages) == 1
    assert passages[0].winner.key == "KT1234US"


def test_tied_or_unreadable_ocr_requires_manual_verification():
    flow = VehicleFlow(((.5, 0), (.5, 1)), iou_threshold=.1, ocr_interval_seconds=0)
    start = datetime.now(timezone.utc)
    reads = iter(("KT 1234 US", "KT 1234 UA"))
    flow.process_frame(start, (100, 100), [vehicle(40)],
                       each(lambda _detection: plate_observation(next(reads))))
    passages = flow.process_frame(start + timedelta(milliseconds=200), (100, 100), [vehicle(60)],
                                each(lambda _detection: plate_observation(next(reads))))
    assert len(passages) == 1
    assert passages[0].winner is None
    assert passages[0].issue == "ambiguous_plate"


def test_wrong_direction_does_not_emit():
    flow = VehicleFlow(((.5, 0), (.5, 1)), direction="positive_to_negative")
    start = datetime.now(timezone.utc)
    passages = []
    for index, x in enumerate((70, 60, 50, 40, 30)):
        passages.extend(flow.process_frame(start + timedelta(milliseconds=250 * index),
                                         (100, 100), [vehicle(x)],
                                         each(lambda _detection: plate_observation("KT 1234 US"))))
    assert passages == []


def test_invalid_crossing_geometry_rejected():
    with pytest.raises(ValueError, match="normalized"):
        VehicleFlow(((0, 0), (200, 0)))
    with pytest.raises(ValueError, match="differ"):
        VehicleFlow(((.5, .5), (.5, .5)))


def test_one_readable_frame_and_one_failure_do_not_confirm_plate():
    flow = VehicleFlow(((.5, 0), (.5, 1)), iou_threshold=.1, ocr_interval_seconds=0)
    now = datetime.now(timezone.utc)
    flow.process_frame(now, (100, 100), [vehicle(40)],
                       each(lambda _: plate_observation("KT 1234 US")))
    passages = flow.process_frame(now + timedelta(milliseconds=200), (100, 100), [vehicle(60)],
                                each(lambda _: {"failure_type": "PLATE_UNREADABLE"}))
    assert len(passages) == 1
    assert passages[0].winner is None
    assert passages[0].issue == "insufficient_confirmation"


def test_crossing_extension_outside_configured_segment_does_not_emit():
    flow = VehicleFlow(((.5, .6), (.5, 1)), iou_threshold=.1, ocr_interval_seconds=0)
    now = datetime.now(timezone.utc)
    passages = []
    for index, x in enumerate((40, 60)):
        passages.extend(flow.process_frame(now + timedelta(milliseconds=200 * index),
            (100, 100), [vehicle(x, 20)], each(lambda _: plate_observation("KT 1234 US"))))
    assert passages == []


def test_simulation_can_wait_between_vehicles_without_false_crossings():
    from app.worker.adapters import SimulatedAdapter
    adapter = SimulatedAdapter("KT 1234 US", .95, .25)
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    assert flow.process_frame(datetime.now(timezone.utc), (640, 360),
                              adapter.detect_vehicles(None), lambda detections: adapter.read_plates(None, detections)) == []


@pytest.mark.parametrize("plays, passages", [((1, 1, 1), 1), ((1, 1, 2), 0)])
def test_tracking_starts_afresh_when_the_video_file_restarts(plays, passages):
    from app.schemas.requests import CrossingConfig
    from app.worker.capture import Frame
    from app.worker.run import CameraTracking
    from app.worker.settings import WorkerSettings
    # A vehicle nears the line at the end of the file. If the file then restarts, the vehicle
    # just past the line in the next play's first frame is another one, not a crossing.
    tracking = CameraTracking(lambda image: [vehicle(image.x)],
                              lambda image, vehicle_boxes: [plate_observation("KT 1234 US") for _ in vehicle_boxes],
                              CrossingConfig(line=((.5, 0), (.5, 1)), direction="positive_to_negative"),
                              WorkerSettings(_env_file=None))
    start = datetime.now(timezone.utc)
    frames = [Frame(start + timedelta(milliseconds=200 * index), SimpleNamespace(shape=(100, 100, 3), x=x), play)
              for index, (x, play) in enumerate(zip((40, 45, 55), plays))]
    assert len([passage for frame in frames for passage in tracking.process(frame)]) == passages


def test_a_weak_box_continues_a_vehicles_track_but_never_starts_one():
    flow = VehicleFlow(((.5, 0), (.5, 1)), start_track_confidence=.25)
    start = datetime.now(timezone.utc)
    passages = []
    for index, (x, confidence) in enumerate(((30, .9), (40, .15), (50, .9), (60, .15))):
        car = VehicleDetection((x - 15, 20, x + 15, 40), "mobil", confidence)
        stray = VehicleDetection((x - 15, 60, x + 15, 80), "motor", .15)
        passages.extend(flow.process_frame(start + timedelta(milliseconds=250 * index), (100, 100), [car, stray],
                                           each(lambda _detection: plate_observation("KT 1234 US"))))
    assert [passage.class_name for passage in passages] == ["mobil"]


def test_a_box_seen_once_does_not_wait_to_take_over_the_next_vehicle():
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    passages = []
    for index, detections in enumerate(([vehicle(45)], [], [vehicle(55)], [vehicle(65)])):
        passages.extend(flow.process_frame(start + timedelta(milliseconds=250 * index), (100, 100), detections,
                                           each(lambda _detection: plate_observation("KT 1234 US"))))
    assert passages == []


def queue(plates, frames=40, gap=26):
    """Passages of vehicles driving one behind the other in a single lane, every one of them in view."""
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    passages = []
    for index in range(frames):
        cars = {(80 + 4 * index - gap * place): plate for place, plate in enumerate(plates)}

        def read(detection):
            plate = cars[round((detection.bbox[0] + detection.bbox[2]) / 2)]
            return plate_observation(plate) if plate else {"failure_type": "PLATE_UNREADABLE"}

        passages.extend(flow.process_frame(start + timedelta(milliseconds=200 * index), (200, 100),
                                           [vehicle(x) for x in cars], each(read)))
    return passages


@pytest.mark.parametrize("gap", [40, 26])  # 26 < the 30-wide boxes: bumper to bumper, the boxes overlap.
def test_vehicles_queued_in_one_lane_each_cross_with_their_own_plate_in_order(gap):
    passages = queue(["KT 1234 US", "KT 9999 AA", "B 1134 RFW"], gap=gap)
    assert [passage.winner.key for passage in passages] == ["KT1234US", "KT9999AA", "B1134RFW"]


def test_an_unreadable_vehicle_does_not_take_the_plate_of_the_one_behind_it():
    passages = queue([None, "KT 1234 US"])
    assert [(p.winner and p.winner.key, p.issue) for p in passages] == [(None, "PLATE_UNREADABLE"), ("KT1234US", None)]


def test_plates_are_read_only_for_vehicles_still_approaching_the_line():
    # A vehicle beyond the line can no longer cross it in the entry direction; reading its plate
    # costs the frame time a busy scene needs for the vehicles that still can.
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    read = []

    def record(detections):
        read.extend(detection.bbox for detection in detections)
        return [plate_observation("KT 1234 US") for _ in detections]

    flow.process_frame(start, (100, 100), [vehicle(30, 25), vehicle(80, 75)], record)
    assert read == [vehicle(30, 25).bbox]
