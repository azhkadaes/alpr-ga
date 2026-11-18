from datetime import date, datetime, timedelta, timezone
from typing import Literal
from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, or_, select
from app.core.auth import current_user
from app.core.http import fail, page_result
from app.db.models import GateCommand, Passage
from app.db.session import get_db
from app.services.access_decision import plate_key
from app.services.dashboard import PASSAGE_LATENCY_MS, passage_view

router = APIRouter(tags=["Access log"])
LOCAL = timezone(timedelta(hours=8))
SORT_COLUMNS = {"crossed_at": Passage.crossed_at, "confirmed_plate": Passage.plate,
                "confidence_ocr": Passage.confidence_ocr, "passage_latency_ms": PASSAGE_LATENCY_MS}


def day_start(day):
    """The start of a local calendar day, as the naive UTC the database stores."""
    return datetime.combine(day, datetime.min.time(), LOCAL).astimezone(timezone.utc).replace(tzinfo=None)


class AccessLogFilters:
    def __init__(self, q: str | None = Query(None, description="Part of the confirmed plate or the owner's name"),
                 access_decision: Literal["Diterima", "Ditolak", "none"] | None = Query(
                     None, description="`none` lists the recognition failures, which need manual handling"),
                 date_from: date | None = None, date_to: date | None = None,
                 sort: Literal["crossed_at", "confirmed_plate", "confidence_ocr", "passage_latency_ms"] = "crossed_at",
                 order: Literal["asc", "desc"] = "desc"):
        if date_from and date_to and date_from > date_to:
            fail(400, "VALIDATION_ERROR", "Invalid date range")
        # A passage still being processed has no outcome yet; the monitor shows it instead.
        stmt = (select(Passage, GateCommand.status).outerjoin(GateCommand, GateCommand.passage_id == Passage.id)
                .where(Passage.status != "processing"))
        if q:
            stmt = stmt.where(or_(Passage.plate.contains(q, autoescape=True),
                                  Passage.plate_key.contains(plate_key(q), autoescape=True),
                                  Passage.owner_name.contains(q, autoescape=True)))
        if access_decision == "none":
            stmt = stmt.where(Passage.decision.is_(None))
        elif access_decision:
            stmt = stmt.where(Passage.decision == access_decision)
        if date_from:
            stmt = stmt.where(Passage.crossed_at >= day_start(date_from))
        if date_to:
            stmt = stmt.where(Passage.crossed_at < day_start(date_to + timedelta(days=1)))
        column = SORT_COLUMNS[sort]
        self.stmt = stmt.order_by(column.desc() if order == "desc" else column.asc(), Passage.id.desc())


@router.get("/passages", summary="The access log")
def access_log(filters=Depends(AccessLogFilters), page: int = Query(1, ge=1),
               page_size: int = Query(10, ge=1, le=100), user=Depends(current_user), db=Depends(get_db)):
    """Passages with their access decision or recognition failure, filtered by crossing date, access decision and plate."""
    return page_result(db, filters.stmt, page, page_size, lambda row: passage_view(*row))


@router.get("/passages/{passage_id}", summary="One passage")
def passage_detail(passage_id: int, user=Depends(current_user), db=Depends(get_db)):
    passage = db.get(Passage, passage_id)
    if not passage:
        fail(404, "NOT_FOUND", "Passage not found")
    return passage_view(passage, db.scalar(select(GateCommand.status).where(GateCommand.passage_id == passage.id)))


@router.get("/stats/daily", summary="A day's passages, rejections and average passage latency")
def daily(date: date | None = None, user=Depends(current_user), db=Depends(get_db)):
    """Counts the passages that crossed the approach line on the given local day (today by default).

    The average passage latency covers that day's displayed passages (ADR 0001)."""
    day = date or datetime.now(LOCAL).date()
    # A summed comparison is typed Boolean by SQLAlchemy and would collapse to 0 or 1.
    def count(decision):
        return func.coalesce(func.sum(case((Passage.decision == decision, 1), else_=0)), 0)
    total, accepted, rejected, average = db.execute(
        select(func.count(Passage.id), count("Diterima"), count("Ditolak"), func.avg(PASSAGE_LATENCY_MS))
        .where(Passage.crossed_at >= day_start(day), Passage.crossed_at < day_start(day + timedelta(days=1)))).one()
    return {"date": day.isoformat(), "passages": total, "accepted": int(accepted), "rejected": int(rejected),
            "average_passage_latency_ms": round(average) if average is not None else None}
