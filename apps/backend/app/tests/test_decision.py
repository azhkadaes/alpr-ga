from types import SimpleNamespace
import pytest
from app.services.inference.decision import evaluate_inference, normalize_plate, plate_key, is_valid_plate

@pytest.mark.parametrize("confidence,entry,reason", [
    (.699, None, "LOW_CONFIDENCE"), (.70, None, "PLATE_NOT_REGISTERED"),
    (.9, False, "ENTRY_DISABLED"), (.70, True, "WHITELIST_MATCH"),
    (.71, True, "WHITELIST_MATCH"), (.69, False, "LOW_CONFIDENCE"),
])
def test_decision_order(confidence, entry, reason):
    match = {} if entry is None else {"KT1234US": SimpleNamespace(status=entry, nama_pemilik="Owner")}
    result = evaluate_inference(SimpleNamespace(plate=" kt  1234 us ", confidence_ocr=confidence), match)
    assert result["reason"] == reason
    assert result["decision"] == ("Diterima" if reason == "WHITELIST_MATCH" else "Ditolak")
    assert result["whitelist_verified"] == (entry is not None)

def test_plate():
    assert normalize_plate(" kt  1234 us ") == "KT 1234 US"
    assert plate_key(" kt  1234 us ") == plate_key("KT1234US") == "KT1234US"
    assert is_valid_plate("KT 1234 US")
    assert not is_valid_plate("unreadable")
