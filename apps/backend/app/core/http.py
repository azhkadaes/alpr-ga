from fastapi import HTTPException

def fail(status, code, message, field=None):
    raise HTTPException(status, detail={"error": {"code": code, "message": message, "field": field}})
