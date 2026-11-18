from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.v1.routes import accounts, records, runtime
from app.core.auth import admin_user, current_user
from app.db.session import get_db, SessionLocal
from app.db.models import User
from app.schemas.requests import NewUser, UserPatch


@pytest.mark.parametrize("method,path,body", [
    ("POST", "/whitelist", {"nomor_pelat": "KT 1 A", "nama_pemilik": "Owner"}),
    ("PATCH", "/whitelist/1", {"status": False}),
    ("DELETE", "/whitelist/1", None),
    ("GET", "/users", None),
    ("POST", "/users", {"username": "test", "password": "long-password-123", "role": "admin"}),
    ("PATCH", "/users/1", {"role": "admin"}),
    ("GET", "/devices", None),
    ("POST", "/devices", {"id": "test", "kind": "inference_worker"}),
    ("PATCH", "/devices/test", {"rotate_key": True}),
    ("POST", "/demo/inferences", {}),
    ("POST", "/demo/reset", None),
])
def test_officer_cannot_call_admin_routes(method, path, body):
    app = FastAPI()
    for router in (accounts.router, records.router, runtime.router):
        app.include_router(router)
    app.dependency_overrides[current_user] = lambda: SimpleNamespace(role="security_officer")
    app.dependency_overrides[get_db] = lambda: None
    with TestClient(app) as client:
        response = client.request(method, path, json=body)
    assert response.status_code == 403
    assert response.json()["detail"]["error"]["code"] == "FORBIDDEN"


def test_admin_guard_and_least_privilege_defaults():
    admin = SimpleNamespace(role="admin")
    assert admin_user(admin) is admin
    assert NewUser(username="officer", password="long-password-123").role == "security_officer"
    for value in ("superuser", "ADMIN", ""):
        with pytest.raises(ValueError):
            UserPatch(role=value)


def test_role_lifecycle_and_session_revocation(system):
    created = system.post("/api/v1/users", json={"username": "new-officer", "password": "test-password-123"})
    assert created.status_code == 201
    assert created.json()["role"] == "security_officer"
    officer_id = created.json()["id"]
    own_id = system.get("/api/v1/auth/me").json()["id"]
    assert system.patch(f"/api/v1/users/{own_id}", json={"role": "security_officer"}).status_code == 409
    promoted = system.patch(f"/api/v1/users/{officer_id}", json={"role": "admin"})
    assert promoted.status_code == 200
    system.post("/api/v1/auth/logout")
    assert system.post("/api/v1/auth/login", json={"username": "new-officer", "password": "test-password-123"}).status_code == 200
    assert system.get("/api/v1/users").status_code == 200
    with SessionLocal() as db:
        db.scalar(select(User).where(User.id == officer_id)).role = "security_officer"
        db.commit()
    assert system.get("/api/v1/users").status_code == 403
    assert system.get("/api/v1/logs").status_code == 200
