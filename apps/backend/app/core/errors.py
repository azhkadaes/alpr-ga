from fastapi import HTTPException, status


class ApiError(HTTPException):
    def __init__(self, status_code: int, code: str, message: str, field: str | None = None):
        super().__init__(
            status_code=status_code,
            detail={
                "error": {
                    "code": code,
                    "message": message,
                    "field": field,
                }
            },
        )


def validation_error(message: str, field: str | None = None):
    raise ApiError(status.HTTP_400_BAD_REQUEST, "VALIDATION_ERROR", message, field)


def not_found(message: str = "Resource not found."):
    raise ApiError(status.HTTP_404_NOT_FOUND, "NOT_FOUND", message)


def duplicate_plate(message: str = "Nomor pelat sudah terdaftar"):
    raise ApiError(status.HTTP_409_CONFLICT, "PLATE_DUPLICATE", message, "nomor_pelat")


def invalid_plate(message: str = "Format pelat tidak valid"):
    raise ApiError(status.HTTP_422_UNPROCESSABLE_ENTITY, "INVALID_PLATE_FORMAT", message, "nomor_pelat")
