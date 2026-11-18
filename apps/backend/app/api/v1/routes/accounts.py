import secrets
from datetime import timedelta
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from app.core.auth import current_user, digest, limit, origin_check, passwords
from app.core.config import settings
from app.core.http import fail
from app.db.models import User, Session, utcnow
from app.db.session import get_db
from app.schemas.requests import Login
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
    return record(user, ("password_hash",))

@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, user=Depends(current_user), db=Depends(get_db)):
    session = db.get(Session, digest(request.cookies[settings.session_cookie_name]))
    session.revoked_at = utcnow()
    db.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
