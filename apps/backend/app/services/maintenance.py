from app.db.session import SessionLocal
from app.services.passages import expire_pending

def tick():
    with SessionLocal() as db:
        expire_pending(db)
        db.commit()
