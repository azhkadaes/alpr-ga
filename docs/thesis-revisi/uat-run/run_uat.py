"""Runs UAT-05 to UAT-08 against the running API, in the cloud container, on the real clock.

No models run here: the worker's side is played by item1/scripts/drive.py (same device key, same API calls
as the inference worker), so every decision, gate command and status comes from the real backend. The gate
controller is the repository's own simulated controller (app.worker.controller --gate simulated).

    python run_uat.py 05|06|07|08|all

Run from apps/backend with PYTHONPATH=. and the variables of env.sh (ITEM1_OFFSET=0). Results are written
to results.json in this folder, screenshots to uat-XX-*.png.
"""
import json
import os
import signal
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "item1" / "scripts"))
import drive  # noqa: E402  (the stand-in worker: passages, snapshots, heartbeat)
from drive import account, add_entry, check, now, start, worker  # noqa: E402

SCRATCH = Path(os.environ["ITEM1_SCRATCH"])
REPO = Path(os.environ["REPO"])
VENV_PY = os.environ["ITEM1_VENV"] + "/bin/python"
RESULTS = HERE / "results.json"


def save(key, value):
    """Keeps every scenario's measured values in one file, so a rerun of one scenario keeps the others."""
    data = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    data[key] = value
    RESULTS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(key, json.dumps(value, ensure_ascii=False))


def shoot(user, pw, path, name, wait_text="", row_text=""):
    """One light-mode screenshot through shoot.mjs."""
    subprocess.run(["node", str(HERE / "shoot.mjs"), user, pw, path, name, wait_text, row_text], check=True)


def start_process(name, args, env=None):
    log = open(SCRATCH / f"uat-{name}.log", "a")
    proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, cwd=REPO / "apps/backend",
                            env={**os.environ, "PYTHONPATH": ".", **(env or {})})
    (SCRATCH / f"uat-{name}.pid").write_text(str(proc.pid))
    return proc


def stop_process(name):
    pid_file = SCRATCH / f"uat-{name}.pid"
    if pid_file.exists():
        try:
            os.kill(int(pid_file.read_text()), signal.SIGTERM)
        except ProcessLookupError:
            pass
        pid_file.unlink()


def start_controller():
    return start_process("controller", [VENV_PY, "-u", "-m", "app.worker.controller", "--gate", "simulated"],
                         {"CONTROLLER_API_KEY": (SCRATCH / "controller.key").read_text().strip()})


def start_worker_heartbeat():
    return start_process("live", [VENV_PY, str(HERE.parent / "item1/scripts/drive.py"), "live"])


def worker_status(officer):
    """The worker's status as the monitor reads it: online or disconnected."""
    devices = check(officer.get("monitor/current"))["devices"]
    return next(d["status"] for d in devices if d["kind"] == "inference_worker")


def passage(officer, passage_id):
    return check(officer.get(f"passages/{passage_id}"))


def ensure_worker_online(officer):
    """Scenarios 05 to 07 run with the worker reporting ready, as on the bench."""
    if worker_status(officer) != "online":
        start_worker_heartbeat()
        wait_for_status(officer, "online", 20)


def uat05():
    """A registered, active plate read with OCR confidence 0.55 (below the 0.70 threshold)."""
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    ensure_worker_online(officer)
    add_entry(admin, "KT 1905 UA", "Uji UAT-05", True, "Kendaraan uji UAT-05")
    passage_id = drive.decided(officer, "uat05-1", 51, "KT 1905 UA", "frame-B1134RFW.jpg", 0, .55, .742)
    time.sleep(2)
    row = passage(officer, passage_id)
    shoot("petugas", "officer.pw", "/", "uat-05-monitor", "di bawah ambang batas")
    shoot("petugas", "officer.pw", "/access-log", "uat-05-access-log", row_text="KT 1905 UA")
    save("UAT-05", {"passage_id": passage_id, "plate": row.get("confirmed_plate"), "confidence_ocr": row.get("confidence_ocr"),
                    "failure_type": row.get("failure_type"), "decision": row.get("access_decision"),
                    "gate_command_status": row.get("gate_command_status"), "run_at": now().isoformat()})


def uat06():
    """The controller is stopped, an accepted passage gets a gate command, and the command expires unused."""
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    ensure_worker_online(officer)
    add_entry(admin, "KT 1906 UA", "Uji UAT-06", True, "Kendaraan uji UAT-06")
    stop_process("controller")
    passage_id = drive.decided(officer, "uat06-1", 61, "KT 1906 UA", "frame-B1020ZFN.jpg", 400, .962, .808)
    issued = passage(officer, passage_id).get("gate_command_status")
    # gate_command_ttl_seconds is 10 s and the maintenance tick runs every second.
    time.sleep(13)
    expired = passage(officer, passage_id).get("gate_command_status")
    shoot("petugas", "officer.pw", "/access-log", "uat-06-access-log", row_text="KT 1906 UA")
    log_before = (SCRATCH / "uat-controller.log").read_text() if (SCRATCH / "uat-controller.log").exists() else ""
    start_controller()
    time.sleep(6)
    log_after = (SCRATCH / "uat-controller.log").read_text()[len(log_before):]
    opened = [line for line in log_after.splitlines() if "opening" in line and passage_id in line]
    after_restart = passage(officer, passage_id).get("gate_command_status")
    save("UAT-06", {"passage_id": passage_id, "decision": passage(officer, passage_id).get("access_decision"),
                    "status_when_issued": issued, "status_after_13s": expired, "status_after_restart": after_restart,
                    "controller_openings_after_restart": opened, "controller_log_after_restart": log_after.strip().splitlines(),
                    "run_at": now().isoformat()})


def uat07():
    """The officer's session tries every whitelist change through the API; the page is captured as the officer sees it."""
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    ensure_worker_online(officer)
    entry = add_entry(admin, "KT 1907 UA", "Uji UAT-07", True, "Kendaraan uji UAT-07")
    if entry is None:
        entry = next(e for e in check(admin.get("whitelist", params={"q": "KT 1907 UA"}))["items"])
    attempts = {
        "POST /whitelist (add)": officer.post("whitelist", json={"nomor_pelat": "KT 9907 UA", "nama_pemilik": "Petugas",
                                                                  "status": True, "catatan": "UAT-07"}),
        "PATCH /whitelist/{id} (edit)": officer.patch(f"whitelist/{entry['id']}", json={"nama_pemilik": "Diubah petugas"}),
        "PATCH /whitelist/{id} (deactivate)": officer.patch(f"whitelist/{entry['id']}", json={"status": False}),
        "DELETE /whitelist/{id} (delete)": officer.delete(f"whitelist/{entry['id']}"),
    }
    view = officer.get("whitelist")
    shoot("petugas", "officer.pw", "/whitelist", "uat-07-officer-whitelist")
    save("UAT-07", {"whitelist_view_status": view.status_code,
                    "attempts": {k: {"status": r.status_code, "body": r.json() if r.content else None} for k, r in attempts.items()},
                    "entry_after": next(e for e in check(admin.get("whitelist", params={"q": "KT 1907 UA"}))["items"]),
                    "run_at": now().isoformat()})


def wait_for_status(officer, wanted, limit):
    began = time.monotonic()
    while time.monotonic() - began < limit:
        if worker_status(officer) == wanted:
            return round(time.monotonic() - began, 1)
        time.sleep(.5)
    return None


def uat08():
    """The worker's heartbeat stops, then starts again; the monitor's worker status is timed both ways."""
    officer = account("petugas", "officer.pw")
    start_worker_heartbeat()
    ready = wait_for_status(officer, "online", 20)
    shoot("petugas", "officer.pw", "/", "uat-08-1-ready", "Model GPU siap")
    stop_process("live")
    stopped_at = now().isoformat()
    to_disconnected = wait_for_status(officer, "disconnected", 60)
    shoot("petugas", "officer.pw", "/", "uat-08-2-disconnected", "Worker terputus")
    start_worker_heartbeat()
    to_online = wait_for_status(officer, "online", 30)
    shoot("petugas", "officer.pw", "/", "uat-08-3-restored", "Model GPU siap")
    save("UAT-08", {"online_before_stop_after_s": ready, "stopped_at": stopped_at,
                    "seconds_to_disconnected": to_disconnected, "seconds_to_online_after_restart": to_online,
                    "worker_stale_after_seconds": 30, "run_at": now().isoformat()})


if __name__ == "__main__":
    steps = {"05": uat05, "06": uat06, "07": uat07, "08": uat08}
    keys = list(steps) if sys.argv[1] == "all" else sys.argv[1:]
    for i, key in enumerate(keys):
        if i:
            # Sign-ins are limited to 10 a minute per address; each scenario signs in up to four times.
            time.sleep(61)
        steps[key]()
