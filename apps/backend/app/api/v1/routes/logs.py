from fastapi import APIRouter, Query

router = APIRouter()


@router.get("/logs")
def list_logs(
    q: str | None = Query(default=None),
    decision: str | None = Query(default=None),
    date_from: str | None = Query(default=None, alias="date_from"),
    date_to: str | None = Query(default=None, alias="date_to"),
    sort: str | None = Query(default="timestamp"),
    order: str | None = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100, alias="page_size"),
):
    return {
        "items": [],
        "total": 0,
        "page": page,
        "page_size": page_size,
    }


@router.get("/logs/{log_id}")
def get_log(log_id: int):
    return {"id": log_id, "status": "not_implemented"}


@router.get("/logs/export.csv")
def export_logs_csv():
    return "id,inference_id,timestamp,plate,owner,confidence_ocr,confidence_detection,whitelist_verified,decision,reason,response_ms,camera_id\n"
