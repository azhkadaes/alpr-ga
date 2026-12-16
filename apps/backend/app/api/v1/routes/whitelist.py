from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, or_
from app.core.auth import admin_user, current_user
from app.core.http import fail, page_result, row_dict
from app.db.models import Whitelist, utcnow
from app.db.session import get_db
from app.schemas.requests import WhitelistCreate, WhitelistPatch
from app.services.access_decision import normalize_plate, plate_key, is_valid_plate

router = APIRouter(tags=["Whitelist"])

def plate(value):
    normalized = normalize_plate(value)
    if not is_valid_plate(normalized):
        fail(422, "INVALID_PLATE_FORMAT", "Format pelat tidak valid", "nomor_pelat")
    return normalized

@router.get("/whitelist")
def whitelist(q: str | None = None, status: bool | None = None,
              sort: Literal["nomor_pelat", "nama_pemilik", "id"] = "id", order: Literal["asc", "desc"] = "asc",
              page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
              user=Depends(current_user), db=Depends(get_db)):
    stmt = select(Whitelist).where(Whitelist.deleted_at.is_(None))
    if q:
        stmt = stmt.where(or_(Whitelist.nomor_pelat.contains(q, autoescape=True),
                              Whitelist.plate_key.contains(plate_key(q), autoescape=True),
                              Whitelist.nama_pemilik.contains(q, autoescape=True)))
    if status is not None:
        stmt = stmt.where(Whitelist.status == status)
    col = getattr(Whitelist, sort)
    stmt = stmt.order_by(col.desc() if order == "desc" else col.asc(), Whitelist.id)
    return page_result(db, stmt, page, page_size, lambda r: row_dict(r[0], ("deleted_at", "plate_key")))

@router.post("/whitelist", status_code=201)
def add_whitelist(payload: WhitelistCreate, user=Depends(admin_user), db=Depends(get_db)):
    values = payload.model_dump(exclude={"id"})
    # A restored entry may predate the plate format; it gets its plate back as it was.
    values["nomor_pelat"] = normalize_plate(payload.nomor_pelat) if payload.id else plate(payload.nomor_pelat)
    values["plate_key"] = plate_key(values["nomor_pelat"])
    values["nama_pemilik"] = payload.nama_pemilik.strip()
    if not values["nama_pemilik"]:
        fail(400, "VALIDATION_ERROR", "Owner required", "nama_pemilik")
    existing = db.scalar(select(Whitelist).where(Whitelist.plate_key == values["plate_key"]).with_for_update())
    if existing and existing.deleted_at is None:
        fail(409, "PLATE_DUPLICATE", "Nomor pelat sudah terdaftar", "nomor_pelat")
    if payload.id and (not existing or existing.id != payload.id):
        fail(409, "CONFLICT", "Only a deleted entry can be restored with its original ID")
    row = existing or Whitelist(**values)
    if existing:
        for k, v in values.items():
            setattr(row, k, v)
        row.deleted_at = None
    else:
        db.add(row)
    db.flush()
    db.commit()
    return row_dict(row, ("deleted_at", "plate_key"))

@router.patch("/whitelist/{entry_id}")
def update_whitelist(entry_id: int, payload: WhitelistPatch, user=Depends(admin_user), db=Depends(get_db)):
    row = db.get(Whitelist, entry_id)
    if not row or row.deleted_at:
        fail(404, "NOT_FOUND", "Whitelist entry not found")
    values = payload.model_dump(exclude_unset=True)
    for name in ("nomor_pelat", "nama_pemilik", "status"):
        if name in values and values[name] is None:
            fail(400, "VALIDATION_ERROR", "Value cannot be null", name)
    if "nomor_pelat" in values:
        values["nomor_pelat"] = plate(values["nomor_pelat"])
        values["plate_key"] = plate_key(values["nomor_pelat"])
        if db.scalar(select(Whitelist).where(Whitelist.plate_key == values["plate_key"], Whitelist.id != entry_id)):
            fail(409, "PLATE_DUPLICATE", "Nomor pelat sudah terdaftar", "nomor_pelat")
    if "nama_pemilik" in values:
        values["nama_pemilik"] = values["nama_pemilik"].strip()
        if not values["nama_pemilik"]:
            fail(400, "VALIDATION_ERROR", "Owner required", "nama_pemilik")
    for k, v in values.items():
        setattr(row, k, v)
    db.commit()
    return row_dict(row, ("deleted_at", "plate_key"))

@router.delete("/whitelist/{entry_id}", status_code=204)
def delete_whitelist(entry_id: int, user=Depends(admin_user), db=Depends(get_db)):
    row = db.get(Whitelist, entry_id)
    if not row or row.deleted_at:
        fail(404, "NOT_FOUND", "Whitelist entry not found")
    row.deleted_at = utcnow()
    row.status = False
    db.commit()
