import sys

import pytest

from app import cli

NEW_PASSWORD = "officer-password-123"


def run_cli(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["app.cli", *args])
    cli.main()


def login(client, username):
    client.post("/api/v1/auth/logout")
    return client.post("/api/v1/auth/login", json={"username": username, "password": NEW_PASSWORD})


def test_accounts_and_roles_are_managed_from_the_command_line(system, monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: NEW_PASSWORD)
    run_cli(monkeypatch, "bootstrap", "--username", "new-officer", "--role", "security_officer")
    assert login(system, "new-officer").status_code == 200
    entry = {"nomor_pelat": "KT 7 B", "nama_pemilik": "Owner"}
    assert system.post("/api/v1/whitelist", json=entry).status_code == 403
    assert system.get("/api/v1/passages").status_code == 200

    run_cli(monkeypatch, "set-role", "--username", "new-officer", "--role", "admin")
    assert system.get("/api/v1/passages").status_code == 401
    assert login(system, "new-officer").json()["role"] == "admin"
    assert system.post("/api/v1/whitelist", json=entry).status_code == 201

    with pytest.raises(SystemExit, match="already exists"):
        run_cli(monkeypatch, "bootstrap", "--username", "new-officer")


def test_a_forgotten_password_is_reset_from_the_command_line(system, monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: NEW_PASSWORD)
    run_cli(monkeypatch, "reset-password", "--username", "admin")
    # Sessions signed in with the old password end.
    assert system.get("/api/v1/passages").status_code == 401
    assert login(system, "admin").status_code == 200
    old = system.post("/api/v1/auth/login", json={"username": "admin", "password": "test-password-123"})
    assert old.status_code == 401

    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: "short")
    with pytest.raises(SystemExit, match="too short"):
        run_cli(monkeypatch, "reset-password", "--username", "admin")
    with pytest.raises(SystemExit, match="Account not found"):
        run_cli(monkeypatch, "reset-password", "--username", "nobody")


def test_device_keys_are_issued_from_the_command_line(system, monkeypatch, capsys):
    run_cli(monkeypatch, "device", "--device-id", "worker-02", "--kind", "inference_worker")
    first = capsys.readouterr().out.strip().splitlines()[-1]
    assert system.get("/api/v1/worker/config", headers={"X-Device-Key": first}).status_code == 200

    run_cli(monkeypatch, "device", "--device-id", "worker-02", "--kind", "inference_worker")
    second = capsys.readouterr().out.strip().splitlines()[-1]
    assert system.get("/api/v1/worker/config", headers={"X-Device-Key": second}).status_code == 200
    assert system.get("/api/v1/worker/config", headers={"X-Device-Key": first}).status_code == 401

    run_cli(monkeypatch, "device", "--device-id", "controller-02", "--kind", "gate_controller")
    controller = capsys.readouterr().out.strip().splitlines()[-1]
    assert system.get("/api/v1/gate-commands/pending", headers={"X-Device-Key": controller}).json() == []
    with pytest.raises(SystemExit, match="registered as gate_controller"):
        run_cli(monkeypatch, "device", "--device-id", "controller-02", "--kind", "inference_worker")


def test_the_worker_is_switched_between_the_clip_and_the_nvr_from_the_command_line(system, monkeypatch):
    worker = {"X-Device-Key": "test-worker-key"}
    run_cli(monkeypatch, "camera-config", "--line", ".1", ".5", ".9", ".5", "--direction", "negative_to_positive")
    clip_line = [[.1, .5], [.9, .5]]
    config = system.get("/api/v1/worker/config", headers=worker).json()
    assert (config["camera_source"], config["crossings"]["clip"]["line"]) == ("clip", clip_line)

    run_cli(monkeypatch, "camera-source", "--camera-source", "nvr")
    # The NVR uses the clip's approach line until it has one of its own.
    config = system.get("/api/v1/worker/config", headers=worker).json()
    assert (config["camera_source"], config["crossings"]["nvr"]["line"]) == ("nvr", clip_line)
    run_cli(monkeypatch, "camera-config", "--camera-source", "nvr", "--line", ".2", ".6", ".8", ".6",
            "--direction", "negative_to_positive")
    crossings = system.get("/api/v1/worker/config", headers=worker).json()["crossings"]
    assert (crossings["clip"]["line"], crossings["nvr"]["line"]) == (clip_line, [[.2, .6], [.8, .6]])
    workers = [d for d in system.get("/api/v1/monitor/current").json()["devices"] if d["kind"] == "inference_worker"]
    assert workers[0]["camera_source"] == "nvr"

    run_cli(monkeypatch, "camera-source", "--camera-source", "clip")
    assert system.get("/api/v1/worker/config", headers=worker).json()["camera_source"] == "clip"
    with pytest.raises(SystemExit, match="Camera not found"):
        run_cli(monkeypatch, "camera-source", "--camera-id", "CAM-99", "--camera-source", "nvr")


def test_the_worker_is_switched_to_a_webcam_with_its_own_approach_line(system, monkeypatch):
    worker = {"X-Device-Key": "test-worker-key"}
    run_cli(monkeypatch, "camera-config", "--line", ".1", ".5", ".9", ".5", "--direction", "negative_to_positive")
    run_cli(monkeypatch, "camera-source", "--camera-source", "webcam")
    config = system.get("/api/v1/worker/config", headers=worker).json()
    # The webcam uses the clip's approach line until it has one of its own.
    assert (config["camera_source"], config["crossings"]["webcam"]["line"]) == ("webcam", [[.1, .5], [.9, .5]])
    run_cli(monkeypatch, "camera-config", "--camera-source", "webcam", "--line", ".3", ".4", ".7", ".4",
            "--direction", "positive_to_negative")
    crossings = system.get("/api/v1/worker/config", headers=worker).json()["crossings"]
    assert (crossings["clip"]["line"], crossings["webcam"]["line"]) == ([[.1, .5], [.9, .5]], [[.3, .4], [.7, .4]])
