from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import func, select

def fail(status, code, message, field=None):
    raise HTTPException(status, detail={"error": {"code": code, "message": message, "field": field}})

def iso(value):
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z") if value else None

def row_dict(row, exclude=()):
    return {c.name: iso(v) if isinstance(v, datetime) else v for c in row.__table__.columns
            if c.name not in exclude for v in [getattr(row, c.name)]}

def page_result(db, stmt, page, page_size, mapper):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    return {"items": [mapper(r) for r in db.execute(stmt.offset((page-1)*page_size).limit(page_size))],
            "total": total, "page": page, "page_size": page_size}
