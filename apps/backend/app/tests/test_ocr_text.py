from app.worker.ocr_text import select_plate_text


def test_validity_date_does_not_change_plate_or_reduce_its_confidence():
    result = select_plate_text(["KT 1234 US", "11.28"], [.96, .4])
    assert result.plate == "KT 1234 US"
    assert result.confidence == .96
    assert result.raw_text == "KT 1234 US | 11.28"


def test_separately_recognized_suffix_stays_with_plate():
    result = select_plate_text(["KT", "1234", "US"], [.98, .91, .94])
    assert result.plate == "KT 1234 US"
    assert result.confidence == .91


def test_competing_plate_strings_and_empty_ocr_are_ambiguous():
    assert select_plate_text(["KT 1234 US", "B 5678 ZZ"], [.95, .99]) is None
    assert select_plate_text([], []) is None
    assert select_plate_text(["11.28", "TRUCK"], [.98, .99]) is None


def test_a_region_letter_read_as_a_lookalike_digit_is_read_as_the_letter():
    result = select_plate_text(["8 2082 TKE"], [.98])
    assert result.plate == "B 2082 TKE"
    assert result.raw_text == "8 2082 TKE"
    assert select_plate_text(["B 2082 TKE"], [.98]).plate == "B 2082 TKE"
    assert select_plate_text(["1 2082 TKE"], [.98]) is None
    assert select_plate_text(["8", "32082 TKE"], [1, .95]) is None
