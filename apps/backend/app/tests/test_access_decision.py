from types import SimpleNamespace
import pytest
from app.services.access_decision import decide_access, normalize_plate, plate_key, is_valid_plate

@pytest.mark.parametrize("entry,reason", [
    (None, "PLATE_NOT_REGISTERED"), (False, "ENTRY_DISABLED"), (True, "WHITELIST_MATCH"),
])
def test_an_access_decision_has_one_of_three_reasons(entry, reason):
    match = None if entry is None else SimpleNamespace(status=entry, nama_pemilik="Owner")
    result = decide_access(match)
    assert result["reason"] == reason
    assert result["decision"] == ("Diterima" if reason == "WHITELIST_MATCH" else "Ditolak")
    assert result["owner_name"] == (None if entry is None else "Owner")

@pytest.mark.parametrize("value,plate", [
    (" kt  1234 us ", "KT 1234 US"), ("KT1234US", "KT 1234 US"), ("B1134 RFW", "B 1134 RFW"),
    ("B 1134RFW", "B 1134 RFW"), ("KT1234", "KT 1234"), ("unreadable  text", "UNREADABLE TEXT"),
])
def test_a_valid_plate_is_written_as_region_number_and_suffix(value, plate):
    assert normalize_plate(value) == plate


def test_plate():
    assert plate_key(" kt  1234 us ") == plate_key("KT1234US") == "KT1234US"
    assert is_valid_plate("KT 1234 US")
    assert not is_valid_plate("unreadable")
