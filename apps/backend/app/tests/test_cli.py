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
