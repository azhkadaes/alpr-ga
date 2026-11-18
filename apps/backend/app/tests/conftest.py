import os
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from alembic.config import Config
from alembic import command

url = os.environ.get("ALPR_TEST_DATABASE_URL")
if url:
    parsed = make_url(url)
    if parsed.drivername != "mysql+pymysql" or not parsed.database.endswith("_test"):
        raise RuntimeError("Tests require a dedicated MySQL database ending in _test")
    os.environ["DATABASE_URL"] = url
os.environ["COOKIE_SECURE"] = "false"
os.environ["DEMO_MODE"] = "true"

@pytest.fixture
def system(tmp_path):
    if not url:
        pytest.skip("Set ALPR_TEST_DATABASE_URL to a dedicated MySQL *_test database")
    from app.db.session import engine, SessionLocal
    from app.db.models import Base, User, Device, Camera, Whitelist
    from app.core.auth import passwords, digest, _buckets
    from app.core.config import settings
    from app.main import app
    from fastapi.testclient import TestClient
    command.upgrade(Config("alembic.ini"), "head")
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    _buckets.clear()
    settings.snapshot_storage_path = tmp_path / "snapshots"
    with SessionLocal() as db:
        db.add(Camera(id="CAM-01", name="Test"))
        db.flush()
        db.add_all([User(username="admin", role="admin", password_hash=passwords.hash("test-password-123")),
                    User(username="operator-2", password_hash=passwords.hash("test-password-123")),
                    Device(id="worker-01", camera_id="CAM-01", kind="inference_worker", key_hash=digest("test-worker-key")),
                    Device(id="controller-01", camera_id="CAM-01", kind="gate_controller", key_hash=digest("test-controller-key")),
                    Whitelist(nomor_pelat="KT 1234 US", plate_key="KT1234US", nama_pemilik="Owner", status=True)])
        db.commit()
    client = TestClient(app, headers={"Origin":"http://localhost:5173"})
    assert client.post("/api/v1/auth/login", json={"username":"admin","password":"test-password-123"}).status_code == 200
    yield client
    client.close()
