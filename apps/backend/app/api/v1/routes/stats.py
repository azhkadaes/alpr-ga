from fastapi import APIRouter, Query

router = APIRouter()


@router.get("/stats/daily")
def stats_daily(date: str = Query(default="2026-09-18")):
    return {
        "date": date,
        "total_scans": 0,
        "accepted": 0,
        "rejected": 0,
        "avg_response_ms": 0,
    }
