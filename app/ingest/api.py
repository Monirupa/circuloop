"""Upload endpoints (added to the app with include_router; existing endpoints are untouched).

POST /api/upload                 multipart file (CSV or XLSX) -> id, columns, preview, suggested mapping
POST /api/upload/{id}/mapping    JSON mapping {"fields": {field: {"column": ..., "constant": ...}},
                                 optional "unit_overrides": {printed unit: {to, assumption, confirmed_by}}}
                                 -> canonical facts count and quality report (400 if an override lacks confirmed_by)
"""
from fastapi import APIRouter, Body, File, HTTPException, UploadFile

from .store import UploadError, apply_upload_mapping, save_upload

router = APIRouter()


@router.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    try:
        return save_upload(file.filename, await file.read())
    except UploadError as e:
        raise HTTPException(400, str(e))


@router.post("/api/upload/{upload_id}/mapping")
def upload_mapping(upload_id: str, mapping: dict = Body(...)):
    try:
        return apply_upload_mapping(upload_id, mapping)
    except UploadError as e:
        raise HTTPException(404 if "unknown" in str(e) or "invalid" in str(e) else 400, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))
