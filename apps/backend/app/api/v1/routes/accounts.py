import secrets
from datetime import timedelta
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, update
from app.core.auth import admin_user, current_user, digest, limit, origin_check, passwords
from app.core.config import settings
from app.core.http import fail
from app.db.models import User, Session, Device, Camera, utcnow
from app.db.session import get_db
from app.schemas.requests import Login, NewUser, UserPatch, DeviceInput, DevicePatch
from app.services.events import record

router = APIRouter()
_dummy = passwords.hash(secrets.token_urlsafe(32))

@router.post("/auth/login")
def login(payload: Login, request: Request, response: Response, db=Depends(get_db)):
    origin_check(request)
    limit(("login-ip", request.client.host if request.client else ""), 10)
    limit(("login-user", payload.username), 10)
    user = db.scalar(select(User).where(User.username == payload.username))
    try:
        valid = passwords.verify(user.password_hash if user else _dummy, payload.password)
    except (VerificationError, InvalidHashError):
        valid = False
    if not user or not user.active or not valid:
        fail(401, "UNAUTHORIZED", "Invalid username or password")
    old = request.cookies.get(settings.session_cookie_name)
    if old:
        previous = db.get(Session, digest(old))
        if previous:
            previous.revoked_at = utcnow()
    token = secrets.token_urlsafe(48)
    db.add(Session(token_hash=digest(token), user_id=user.id,
                   expires_at=utcnow() + timedelta(seconds=settings.session_ttl_seconds)))
    db.commit()
    response.set_cookie(settings.session_cookie_name, token, httponly=True, secure=settings.cookie_secure,
                        samesite="strict", max_age=settings.session_ttl_seconds, path="/")
    response.headers["Cache-Control"] = "no-store"
    return record(user, ("password_hash",))

@router.get("/auth/me")
def me(user=Depends(current_user)):
    return {**record(user, ("password_hash",)), "demo_mode": settings.demo_mode}

@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)):
    session = db.get(Session, digest(request.cookies[settings.session_cookie_name]))
    session.revoked_at = utcnow()
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")

@router.get("/users")
def users(user=Depends(admin_user), db=Depends(get_db)):
    return [record(u, ("password_hash",)) for u in db.scalars(select(User))]

@router.post("/users", status_code=201)
def create_user(payload: NewUser, user=Depends(admin_user), db=Depends(get_db)):
    if db.scalar(select(User).where(User.username == payload.username)):
        fail(409, "CONFLICT", "Username already exists")
    row = User(username=payload.username, password_hash=passwords.hash(payload.password), role=payload.role)
    db.add(row)
    db.flush()
    db.commit()
    return record(row, ("password_hash",))

@router.patch("/users/{user_id}")
def update_user(user_id: int, payload: UserPatch, user=Depends(admin_user), db=Depends(get_db)):
    # Serialize role changes so two admins cannot concurrently demote each other.
    accounts = db.scalars(select(User).order_by(User.id).with_for_update()
                          .execution_options(populate_existing=True)).all()
    actor = next((account for account in accounts if account.id == user.id), None)
    if actor is None or not actor.active or actor.role != "admin":
        fail(403, "FORBIDDEN", "Administrator permission required")
    row = next((account for account in accounts if account.id == user_id), None)
    if not row:
        fail(404, "NOT_FOUND", "Account not found")
    if row.id == user.id and payload.active is False:
        fail(409, "CONFLICT", "Cannot disable your current account")
    if row.id == user.id and payload.role not in (None, "admin"):
        fail(409, "CONFLICT", "Cannot demote your current administrator account")
    if payload.role is not None:
        row.role = payload.role
    if payload.active is not None:
        row.active = payload.active
    if payload.password:
        row.password_hash = passwords.hash(payload.password)
    db.execute(update(Session).where(Session.user_id == user_id).values(revoked_at=utcnow()))
    db.commit()
    return record(row, ("password_hash",))

@router.get("/devices")
def devices(user=Depends(admin_user), db=Depends(get_db)):
    return [record(d, ("key_hash",)) for d in db.scalars(select(Device))]

@router.post("/devices", status_code=201)
def create_device(payload: DeviceInput, user=Depends(admin_user), db=Depends(get_db)):
    if db.get(Device, payload.id):
        fail(409, "CONFLICT", "Device already exists")
    if not db.get(Camera, payload.camera_id):
        fail(400, "VALIDATION_ERROR", "Unknown camera")
    key = secrets.token_urlsafe(48)
    row = Device(**payload.model_dump(), key_hash=digest(key))
    db.add(row)
    db.commit()
    # Provisioning response only: the secret is shown once and never stored in plaintext.
    return {**record(row, ("key_hash",)), "api_key": key}

@router.patch("/devices/{device_id}")
def update_device(device_id: str, payload: DevicePatch, user=Depends(admin_user), db=Depends(get_db)):
    row = db.get(Device, device_id)
    if not row:
        fail(404, "NOT_FOUND", "Device not found")
    if payload.active is not None:
        row.active = payload.active
    key = secrets.token_urlsafe(48) if payload.rotate_key else None
    if key:
        row.key_hash = digest(key)
    db.commit()
    return {**record(row, ("key_hash",)), **({"api_key": key} if key else {})}
