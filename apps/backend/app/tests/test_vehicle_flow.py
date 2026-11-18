from datetime import datetime, timedelta, timezone

import pytest

from app.worker.vehicle_flow import VehicleDetection, VehicleFlow


def vehicle(center_x, center_y=30, class_name="truk"):
    return VehicleDetection((center_x - 15, center_y - 10,
                             center_x + 15, center_y + 10), class_name, .9)


def plate_observation(plate):
    return {"plate": plate, "raw_ocr_text": plate, "confidence_ocr": .9,
            "confidence_detection": .9, "detection_threshold": .25,
            "image": plate.encode(), "sharpness": 40.0,
            "plate_width": 100, "plate_height": 30, "crop_clipped": False}


def test_crossing_uses_each_vehicles_own_ocr_and_emits_once():
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    start = datetime.now(timezone.utc)
    passages = []
    for index, x in enumerate((30, 40, 50, 60, 70, 80)):
        detections = [vehicle(x, 25), vehicle(x, 75)]
        passages.extend(flow.process_frame(
            start + timedelta(milliseconds=250 * index), (100, 100), detections,
            lambda detection: plate_observation(
                "KT 1234 US" if detection.bbox[1] < 50 else "KT 5678 US"),
        ))
    assert len(passages) == 2
    assert {passage.winner.key for passage in passages} == {"KT1234US", "KT5678US"}
    assert len({passage.track_id for passage in passages}) == 2
    assert len({passage.client_passage_id for passage in passages}) == 2


def test_spacing_variants_vote_for_same_vehicle_plate():
    flow = VehicleFlow(((.5, 0), (.5, 1)), ocr_interval_seconds=0)
    start = datetime.now(timezone.utc)
    reads = iter(("KT 1234 US", "KT1234US", "KT 1234 UA", "KT1234US"))
    passages = []
    for index, x in enumerate((30, 40, 50, 60)):
        passages.extend(flow.process_frame(
            start + timedelta(milliseconds=150 * index), (100, 100), [vehicle(x)],
            lambda _detection: plate_observation(next(reads)),
        ))
    assert len(passages) == 1
    assert passages[0].winner.key == "KT1234US"


def test_tied_or_unreadable_ocr_requires_manual_verification():
    flow = VehicleFlow(((.5, 0), (.5, 1)), iou_threshold=.1, ocr_interval_seconds=0)
    start = datetime.now(timezone.utc)
    reads = iter(("KT 1234 US", "KT 1234 UA"))
    flow.process_frame(start, (100, 100), [vehicle(40)],
                       lambda _detection: plate_observation(next(reads)))
    passages = flow.process_frame(start + timedelta(milliseconds=200), (100, 100), [vehicle(60)],
                                lambda _detection: plate_observation(next(reads)))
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
                                         lambda _detection: plate_observation("KT 1234 US")))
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
                       lambda _: plate_observation("KT 1234 US"))
    passages = flow.process_frame(now + timedelta(milliseconds=200), (100, 100), [vehicle(60)],
                                lambda _: {"failure_type": "PLATE_UNREADABLE"})
    assert len(passages) == 1
    assert passages[0].winner is None
    assert passages[0].issue == "insufficient_confirmation"


def test_crossing_extension_outside_configured_segment_does_not_emit():
    flow = VehicleFlow(((.5, .6), (.5, 1)), iou_threshold=.1, ocr_interval_seconds=0)
    now = datetime.now(timezone.utc)
    passages = []
    for index, x in enumerate((40, 60)):
        passages.extend(flow.process_frame(now + timedelta(milliseconds=200 * index),
            (100, 100), [vehicle(x, 20)], lambda _: plate_observation("KT 1234 US")))
    assert passages == []


def test_simulation_can_wait_between_vehicles_without_false_crossings():
    from app.worker.adapters import SimulatedAdapter
    adapter = SimulatedAdapter("KT 1234 US", .95, .25)
    flow = VehicleFlow(((.5, 0), (.5, 1)))
    assert flow.process_frame(datetime.now(timezone.utc), (640, 360),
                              adapter.detect_vehicles(None), adapter.read_plate) == []
