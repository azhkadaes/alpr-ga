from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import access_log, accounts, passages, runtime, whitelist
from app.core.auth import admin_user, current_user
from app.db.session import get_db


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/whitelist", {"nomor_pelat": "KT 1 A", "nama_pemilik": "Owner"}),
    ("PATCH", "/whitelist/1", {"status": False}),
    ("DELETE", "/whitelist/1", None),
])
def test_officer_cannot_call_admin_routes(method, path, body):
    app = FastAPI()
    for router in (accounts.router, passages.router, access_log.router, whitelist.router, runtime.router):
        app.include_router(router)
    app.dependency_overrides[current_user] = lambda: SimpleNamespace(role="security_officer")
    app.dependency_overrides[get_db] = lambda: None
    with TestClient(app) as client:
        response = client.request(method, path, json=body)
    assert response.status_code == 403
    assert response.json()["detail"]["error"]["code"] == "FORBIDDEN"


def test_admin_guard():
    admin = SimpleNamespace(role="admin")
    assert admin_user(admin) is admin
