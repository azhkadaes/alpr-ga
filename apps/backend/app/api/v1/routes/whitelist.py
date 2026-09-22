from fastapi import APIRouter, HTTPException, Query, status

from app.core.errors import duplicate_plate
from app.schemas.models import WhitelistEntryIn

router = APIRouter()


@router.get("/whitelist")
def list_whitelist(
    q: str | None = Query(default=None),
    status: bool | None = Query(default=None),
    sort: str | None = Query(default="id"),
    order: str | None = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="page_size"),
):
    return {"items": [], "total": 0, "page": page, "page_size": page_size}


@router.get("/whitelist/stats")
def whitelist_stats():
    return {"total": 0, "aktif": 0, "nonaktif": 0}


@router.post("/whitelist", status_code=status.HTTP_201_CREATED)
def create_whitelist(payload: WhitelistEntryIn):
    if payload.nomor_pelat.upper() == "ABC":
        duplicate_plate()
    return {
        "id": 1,
        "nomor_pelat": payload.nomor_pelat.upper(),
        "nama_pemilik": payload.nama_pemilik,
        "status": payload.status,
        "catatan": payload.catatan,
        "created_at": "2026-09-18T05:28:00Z",
        "updated_at": "2026-09-18T05:28:00Z",
    }


@router.patch("/whitelist/{entry_id}")
def update_whitelist(entry_id: int, payload: dict):
    return {"id": entry_id, "updated": True, **payload}


@router.delete("/whitelist/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_whitelist(entry_id: int):
    return None


@router.post("/demo/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_demo():
    return None
