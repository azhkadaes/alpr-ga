"""Puts the data behind the new Chapter 4 UI screenshots (Figures 4.4 and 4.19 to 4.21) into the running API.

Same stand-in worker as item1/scripts/drive.py, on the real clock: the three UAT crossings of the scored
test clip, then the two passages of the phone test clip (B 1639 TAD), which the live view also shows.

    python scene.py

Run from apps/backend with PYTHONPATH=. and the variables of ../uat-run/env.sh, after clearing the passages.
"""
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "item1" / "scripts"))
from drive import account, add_entry, decided  # noqa: E402  (the stand-in worker)

PHONE = HERE / "frames"


def main():
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    add_entry(admin, "B 1020 ZFN", "Pengguna Uji Aktif", True, "Kendaraan uji UAT-01")
    add_entry(admin, "B 1134 RFW", "Pengguna Uji Nonaktif", False, "Kendaraan uji UAT-03, akses dinonaktifkan")
    add_entry(admin, "B 1639 TAD", "Pengguna Uji Klip Ponsel", True, "Kendaraan uji klip ponsel")
    # The scored test clip: crossings 3.5 s and 9.9 s apart, with the UAT latencies (334, 856, 591 ms).
    decided(officer, "scr-1", 12, "B 1020 ZFN", "frame-B1020ZFN.jpg", 334, .970, .796)
    time.sleep(3.5)
    decided(officer, "scr-2", 17, "B 2082 TKE", "frame-B2082TKE.jpg", 856, .962, .812)
    time.sleep(9.9)
    decided(officer, "scr-3", 23, "B 1134 RFW", "frame-B1134RFW.jpg", 591, .948, .781)
    time.sleep(5)
    # The phone test clip: crossings 9.5 s apart (about 3.0 s and 12.5 s of the joined clip), with the
    # decision latencies of the replay in docs/figures/alpr-gate-approach-replay.png (333 and 199 ms).
    decided(officer, "phone-1", 5, "B 1639 TAD", str(PHONE / "phone-passage-1.jpg"), 333, .958, .874)
    time.sleep(9.5)
    decided(officer, "phone-2", 9, "B 1639 TAD", str(PHONE / "phone-passage-2.jpg"), 199, .963, .889)


if __name__ == "__main__":
    main()
