import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select, func, or_
from app.core.auth import admin_user, current_user
from app.core.http import fail
from app.db.models import AccessLog, Detection, Inference, Whitelist, utcnow
from app.db.session import get_db
from app.schemas.requests import WhitelistCreate, WhitelistPatch
from app.services.events import record, wire_log
from app.services.inference.decision import normalize_plate, plate_key, is_valid_plate

router = APIRouter()
LOCAL = timezone(timedelta(hours=8))

def plate(value):
    normalized = normalize_plate(value)
    if not is_valid_plate(normalized):
        fail(422, "INVALID_PLATE_FORMAT", "Format pelat tidak valid", "nomor_pelat")
    return normalized

def page_result(db, stmt, page, page_size, mapper):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    return {"items": [mapper(r) for r in db.execute(stmt.offset((page-1)*page_size).limit(page_size))],
            "total": total, "page": page, "page_size": page_size}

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
    return page_result(db, stmt, page, page_size, lambda r: record(r[0], ("deleted_at", "plate_key")))

@router.get("/whitelist/stats")
def whitelist_stats(user=Depends(current_user), db=Depends(get_db)):
    total = db.scalar(select(func.count()).select_from(Whitelist).where(Whitelist.deleted_at.is_(None)))
    active = db.scalar(select(func.count()).select_from(Whitelist).where(Whitelist.deleted_at.is_(None), Whitelist.status.is_(True)))
    return {"total": total, "aktif": active, "nonaktif": total-active}

@router.post("/whitelist", status_code=201)
def add_whitelist(payload: WhitelistCreate, user=Depends(admin_user), db=Depends(get_db)):
    values = payload.model_dump(exclude={"id"})
    values["nomor_pelat"] = plate(payload.nomor_pelat)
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
    return record(row, ("deleted_at", "plate_key"))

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
    return record(row, ("deleted_at", "plate_key"))

@router.delete("/whitelist/{entry_id}", status_code=204)
def delete_whitelist(entry_id: int, user=Depends(admin_user), db=Depends(get_db)):
    row = db.get(Whitelist, entry_id)
    if not row or row.deleted_at:
        fail(404, "NOT_FOUND", "Whitelist entry not found")
    row.deleted_at = utcnow()
    row.status = False
    db.commit()

def log_query(q=None, decision=None, date_from=None, date_to=None, sort="timestamp", order="desc"):
    stmt = select(AccessLog, Inference).join(Inference, Inference.id == AccessLog.inference_id)
    if q:
        stmt = stmt.where(or_(Inference.plate.contains(q, autoescape=True),
                              Inference.plate_key.contains(plate_key(q), autoescape=True),
                              AccessLog.owner_name.contains(q, autoescape=True)))
    if decision:
        stmt = stmt.where(AccessLog.decision == decision)
    if date_from:
        start = datetime.combine(date_from, datetime.min.time(), LOCAL).astimezone(timezone.utc).replace(tzinfo=None)
        stmt = stmt.where(Inference.timestamp >= start)
    if date_to:
        end = datetime.combine(date_to + timedelta(days=1), datetime.min.time(), LOCAL).astimezone(timezone.utc).replace(tzinfo=None)
        stmt = stmt.where(Inference.timestamp < end)
    col = getattr(Inference, sort)
    return stmt.order_by(col.desc() if order == "desc" else col.asc(), AccessLog.id.desc())

class LogFilters:
    def __init__(self, q: str | None = None, decision: Literal["Diterima", "Ditolak"] | None = None,
                 date_from: date | None = None, date_to: date | None = None,
                 sort: Literal["timestamp", "plate", "confidence_ocr", "response_ms"] = "timestamp",
                 order: Literal["asc", "desc"] = "desc"):
        if date_from and date_to and date_from > date_to:
            fail(400, "VALIDATION_ERROR", "Invalid date range")
        self.stmt = log_query(q, decision, date_from, date_to, sort, order)

@router.get("/logs")
def logs(filters=Depends(LogFilters), page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
         user=Depends(current_user), db=Depends(get_db)):
    return page_result(db, filters.stmt, page, page_size, lambda r: wire_log(db, *r))

@router.get("/logs/export.csv")
def export_logs(filters=Depends(LogFilters), user=Depends(current_user), db=Depends(get_db)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "inference_id", "timestamp", "plate", "owner", "confidence_ocr", "confidence_detection",
                     "whitelist_verified", "decision", "reason", "response_ms", "camera_id"])
    for log, event in db.execute(filters.stmt):
        detection = db.get(Detection, event.detection_id)
        values = [log.id, event.id, event.timestamp.isoformat()+"Z", event.plate, log.owner_name or "",
                  event.confidence_ocr, event.confidence_detection, log.whitelist_verified, log.decision,
                  log.reason, event.response_ms, detection.camera_id]
        writer.writerow(["'"+v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for v in values])
    return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=access-logs.csv"})

@router.get("/logs/{log_id}")
def log_detail(log_id: int, user=Depends(current_user), db=Depends(get_db)):
    row = db.execute(select(AccessLog, Inference).join(Inference).where(AccessLog.id == log_id)).first()
    if not row:
        fail(404, "NOT_FOUND", "Log not found")
    return wire_log(db, *row)

@router.get("/stats/daily")
def daily(date: date | None = None, user=Depends(current_user), db=Depends(get_db)):
    day = date or datetime.now(LOCAL).date()
    stmt = log_query(date_from=day, date_to=day).order_by(None).subquery()
    total, accepted, average = db.execute(select(func.count(), func.sum(stmt.c.decision == "Diterima"), func.avg(stmt.c.response_ms)).select_from(stmt)).one()
    return {"date": day.isoformat(), "total_scans": total, "accepted": int(accepted or 0),
            "rejected": total-int(accepted or 0), "avg_response_ms": round(average or 0)}
