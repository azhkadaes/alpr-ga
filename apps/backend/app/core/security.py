from fastapi import Header, HTTPException, status

from app.core.config import settings


def require_device_key(x_device_key: str | None = Header(default=None, alias="X-Device-Key")) -> None:
    if x_device_key is None or x_device_key != settings.device_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "Device key is invalid or missing.",
                    "field": "X-Device-Key",
                }
            },
        )
