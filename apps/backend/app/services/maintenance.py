from datetime import timedelta
from sqlalchemy import select, delete
from app.core.config import settings
from app.db.models import *
from app.db.session import SessionLocal
from app.services.events import expire_pending

def tick():
    with SessionLocal() as db:
        expire_pending(db)
        db.commit()

def cleanup():
    now = utcnow()
    root = settings.snapshot_storage_path.resolve()
    with SessionLocal() as db:
        for snap in db.scalars(select(Snapshot).where(Snapshot.expires_at <= now, Snapshot.expired.is_(False))):
            path = (root / snap.filename).resolve()
            if not path.is_relative_to(root):
                raise RuntimeError("Snapshot path outside managed storage")
            path.unlink(missing_ok=True)
            snap.expired = True
        cutoff = now - timedelta(days=settings.record_retention_days)
        diagnostic = now - timedelta(days=settings.diagnostic_retention_days)
        ids = select(Inference.id).where(Inference.received_at < cutoff)
        db.execute(delete(GateCommand).where(GateCommand.inference_id.in_(ids)))
        db.execute(delete(AccessLog).where(AccessLog.inference_id.in_(ids)))
        db.execute(delete(Inference).where(Inference.received_at < cutoff))
        db.execute(delete(Failure).where(Failure.timestamp < cutoff))
        completed = select(Inference.detection_id)
        failed = select(Failure.detection_id)
        db.execute(delete(Detection).where(Detection.started_at < diagnostic,
            ~Detection.id.in_(completed), ~Detection.id.in_(failed)))
        db.execute(delete(Session).where(Session.expires_at < now))
        db.commit()

if __name__ == "__main__":
    cleanup()
