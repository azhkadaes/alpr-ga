import hashlib
import threading
import time
from collections import defaultdict, deque
from argon2 import PasswordHasher
from fastapi import Depends, Request
from sqlalchemy import select
from app.core.config import settings
from app.core.http import fail
from app.db.models import User, Session, Device, Camera, utcnow
from app.db.session import get_db

passwords = PasswordHasher()
def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

_buckets = defaultdict(deque)
_lock = threading.Lock()
def limit(key, maximum, seconds=60):
    now = time.monotonic()
    with _lock:
        for old in list(_buckets):
            if not _buckets[old] or _buckets[old][-1] <= now - seconds:
                del _buckets[old]
        bucket = _buckets[key]
        while bucket and bucket[0] <= now - seconds:
            bucket.popleft()
        if len(bucket) >= maximum:
            fail(429, "RATE_LIMITED", "Too many requests")
        bucket.append(now)

def origin_check(request: Request):
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin") not in settings.allowed_origins:
        fail(403, "FORBIDDEN", "Untrusted request origin")

def current_user(request: Request, db=Depends(get_db)):
    token = request.cookies.get(settings.session_cookie_name, "")
    session = db.get(Session, digest(token)) if token else None
    if not session or session.revoked_at or session.expires_at <= utcnow():
        fail(401, "UNAUTHORIZED", "Sign in required")
    user = db.get(User, session.user_id)
    if not user or not user.active:
        fail(401, "UNAUTHORIZED", "Account disabled")
    origin_check(request)
    return user

def device_auth(request: Request, db=Depends(get_db)):
    limit(("device-auth", request.client.host if request.client else ""), 600)
    key = request.headers.get("X-Device-Key", "")
    device = db.scalar(select(Device).where(Device.key_hash == digest(key))) if key else None
    if not device or not device.active:
        fail(401, "UNAUTHORIZED", "Device key is invalid or missing", "X-Device-Key")
    camera = db.get(Camera, device.camera_id)
    if not camera or not camera.active:
        fail(403, "FORBIDDEN", "Camera disabled")
    return device

def admin_user(user=Depends(current_user)):
    if user.role != "admin":
        fail(403, "FORBIDDEN", "Administrator permission required")
    return user

def inference_worker(device=Depends(device_auth)):
    """An inference worker, for its live frames and configuration reads.

    These do not count against passage publishing: the live view alone sends up to 300 frames a minute,
    which would leave no room for passages."""
    if device.kind != "inference_worker":
        fail(403, "FORBIDDEN", "Inference worker required")
    return device

def worker(device=Depends(inference_worker)):
    limit(("passage-publishing", device.id), 300)
    return device

def controller(device=Depends(device_auth)):
    if device.kind != "gate_controller":
        fail(403, "FORBIDDEN", "Gate controller required")
    limit(("controller", device.id), 300)
    return device
