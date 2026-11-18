from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, literal_column, select, func, or_
from app.core.auth import admin_user, current_user
from app.core.http import fail, row_dict
from app.db.models import Passage, Whitelist, utcnow
from app.db.session import get_db
from app.schemas.requests import WhitelistCreate, WhitelistPatch
from app.services.dashboard import DECISION_MS, log_view
from app.services.inference.decision import normalize_plate, plate_key, is_valid_plate

router = APIRouter(tags=["Whitelist and access log"])
LOCAL = timezone(timedelta(hours=8))

def day_start(day):
    """The start of a local calendar day, as the naive UTC the database stores."""
    return datetime.combine(day, datetime.min.time(), LOCAL).astimezone(timezone.utc).replace(tzinfo=None)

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
    return page_result(db, stmt, page, page_size, lambda r: row_dict(r[0], ("deleted_at", "plate_key")))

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

def log_query(q=None, decision=None, date_from=None, date_to=None, sort="timestamp", order="desc"):
    # The access log lists passages with an access decision.
    stmt = select(Passage).where(Passage.status == "decided")
    if q:
        stmt = stmt.where(or_(Passage.plate.contains(q, autoescape=True),
                              Passage.plate_key.contains(plate_key(q), autoescape=True),
                              Passage.owner_name.contains(q, autoescape=True)))
    if decision:
        stmt = stmt.where(Passage.decision == decision)
    if date_from:
        stmt = stmt.where(Passage.crossed_at >= day_start(date_from))
    if date_to:
        stmt = stmt.where(Passage.crossed_at < day_start(date_to + timedelta(days=1)))
    col = {"timestamp": Passage.crossed_at, "plate": Passage.plate,
           "confidence_ocr": Passage.confidence_ocr, "response_ms": DECISION_MS}[sort]
    return stmt.order_by(col.desc() if order == "desc" else col.asc(), Passage.id.desc())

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
    return page_result(db, filters.stmt, page, page_size, lambda r: log_view(r[0]))

@router.get("/logs/{log_id}")
def log_detail(log_id: int, user=Depends(current_user), db=Depends(get_db)):
    passage = db.scalar(select(Passage).where(Passage.id == log_id, Passage.status == "decided"))
    if not passage:
        fail(404, "NOT_FOUND", "Log not found")
    return log_view(passage)

@router.get("/stats/daily", summary="A day's passages, rejections and average passage latency")
def daily(date: date | None = None, user=Depends(current_user), db=Depends(get_db)):
    """Counts the passages that crossed the approach line on the given local day (today by default).

    The average passage latency covers that day's displayed passages (ADR 0001)."""
    day = date or datetime.now(LOCAL).date()
    passages = select(Passage).where(Passage.crossed_at >= day_start(day),
                                     Passage.crossed_at < day_start(day + timedelta(days=1))).subquery()
    # A summed comparison is typed Boolean by SQLAlchemy and would collapse to 0 or 1.
    def count(decision):
        return func.coalesce(func.sum(case((passages.c.decision == decision, 1), else_=0)), 0)
    latency = func.timestampdiff(literal_column("MICROSECOND"), passages.c.crossed_at, passages.c.displayed_at) / 1000
    total, accepted, rejected, average = db.execute(select(
        func.count(), count("Diterima"), count("Ditolak"), func.avg(latency)).select_from(passages)).one()
    return {"date": day.isoformat(), "passages": total, "accepted": int(accepted), "rejected": int(rejected),
            "average_passage_latency_ms": round(average) if average is not None else None}
