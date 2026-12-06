import io
import logging

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.etl.extract import ExtractError
from app.etl.pipeline import run_pipeline
from app.etl.transform import DATASET_SPECS, ETLValidationError
from app.models.documents import now
from app.utils.serialization import clean, clean_many
from app.utils.storage import save_file

log = logging.getLogger("assetpulse.data")
router = APIRouter(prefix="/api/data", tags=["Data Upload & ETL"])
UPLOAD_TYPES = ("readings", "maintenance", "assets")
TEMPLATES = {
    "readings": "asset_id,timestamp,temperature,vibration,pressure,rotational_speed,current,operating_hours\nAST-001,2026-12-01,63.2,2.1,84.5,2895,14.2,3200\n",
    "assets": "asset_id,asset_name,machine_type,manufacturer,location,installation_date,status\nAST-100,Pump P-200,Centrifugal Pump,Helix Dynamics,Plant A - Line 1,2022-05-01,active\n",
    "maintenance": "maintenance_id,asset_id,issue,fault_category,priority,status,assigned_technician,scheduled_date,completion_date,action_taken,cost,downtime_hours\n,AST-001,Check bearing noise,Bearing wear,medium,open,tech1@assetpulse.local,2026-12-20,,,,\n",
}


@router.get("/template/{dataset_type}")
def template(dataset_type: str, user: dict = Depends(get_current_user)):
    if dataset_type not in TEMPLATES:
        raise HTTPException(404, "Unknown dataset type")
    return {"dataset_type": dataset_type, "required_columns": DATASET_SPECS[dataset_type]["required"],
            "csv_template": TEMPLATES[dataset_type]}


@router.post("/upload", status_code=201)
async def upload(file: UploadFile = File(...), dataset_type: str = Form(...), create_missing_assets: bool = Form(False),
                 user: dict = Depends(require_roles("admin", "manager"))):
    if dataset_type not in UPLOAD_TYPES:
        raise HTTPException(422, f"dataset_type must be one of: {', '.join(UPLOAD_TYPES)}")
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.MAX_UPLOAD_MB} MB")
    db = get_db()
    try:
        result = run_pipeline(db, content, file.filename or "upload.csv", dataset_type,
                              create_missing_assets=create_missing_assets)
    except (ExtractError, ETLValidationError) as exc:
        raise HTTPException(422, str(exc))
    try:
        result["original_file"] = save_file(f"uploads/{result['upload_id']}/{(file.filename or 'upload.csv').split('/')[-1]}", content)
    except Exception as exc:
        log.warning("Could not archive original upload: %s", exc)
        result["original_file"] = None
    db.uploads.insert_one({**result, "uploaded_by": user["user_id"], "uploaded_by_name": user["name"]})
    return clean(result)


@router.get("/uploads")
def upload_history(user: dict = Depends(require_roles("admin", "manager"))):
    return clean_many(get_db().uploads.find({}, {"_id": 0}).sort("created_at", -1).limit(30))
