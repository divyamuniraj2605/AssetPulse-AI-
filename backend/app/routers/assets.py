import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models.documents import now
from app.schemas.asset import AssetIn, AssetUpdate, ReadingIn
from app.services import analytics_service as an
from app.utils.serialization import clean, clean_many

router = APIRouter(prefix="/api/assets", tags=["Assets"])


def _dt(d):
    return datetime(d.year, d.month, d.day) if d else None


def _get_or_404(db, asset_id: str) -> dict:
    a = db.assets.find_one({"asset_id": asset_id.upper()}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Asset not found")
    return a


@router.get("")
def list_assets(q: str | None = None, status: str | None = None, condition: str | None = None,
                machine_type: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=100),
                user: dict = Depends(get_current_user)):
    query: dict = {}
    if q:
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"asset_id": rx}, {"asset_name": rx}, {"location": rx}, {"manufacturer": rx}]
    if status:
        query["status"] = status
    if machine_type:
        query["machine_type"] = machine_type
    if condition:
        query["health.condition"] = condition if condition != "Unknown" else None
    db = get_db()
    total = db.assets.count_documents(query)
    items = db.assets.find(query, {"_id": 0}).sort("asset_id", 1).skip((page - 1) * page_size).limit(page_size)
    return {"items": clean_many(items), "total": total, "page": page, "page_size": page_size}


@router.get("/types")
def machine_types(user: dict = Depends(get_current_user)):
    return sorted(t for t in get_db().assets.distinct("machine_type") if t)


@router.post("", status_code=201)
def create_asset(body: AssetIn, user: dict = Depends(require_roles("admin", "manager"))):
    db = get_db()
    aid = body.asset_id.upper()
    if db.assets.find_one({"asset_id": aid}):
        raise HTTPException(409, f"Asset {aid} already exists")
    doc = body.model_dump()
    doc.update({"asset_id": aid, "installation_date": _dt(body.installation_date), "health": None,
                "created_at": now(), "created_by": user["user_id"]})
    db.assets.insert_one(doc)
    return clean(doc)


@router.get("/{asset_id}")
def get_asset(asset_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    a = _get_or_404(db, asset_id)
    latest = db.readings.find_one({"asset_id": a["asset_id"]}, {"_id": 0, "is_outlier": 0, "date": 0}, sort=[("timestamp", -1)])
    a = clean(a)
    a["latest_reading"] = clean(latest)
    a["open_tasks"] = db.maintenance.count_documents({"asset_id": a["asset_id"], "status": {"$in": list(an.OPEN_STATES)}})
    a["reading_count"] = db.readings.count_documents({"asset_id": a["asset_id"]})
    return a


@router.put("/{asset_id}")
def update_asset(asset_id: str, body: AssetUpdate, user: dict = Depends(require_roles("admin", "manager"))):
    db = get_db()
    a = _get_or_404(db, asset_id)
    changes = body.model_dump(exclude_none=True)
    if "installation_date" in changes:
        changes["installation_date"] = _dt(changes["installation_date"])
    if changes:
        db.assets.update_one({"asset_id": a["asset_id"]}, {"$set": changes})
    return clean(db.assets.find_one({"asset_id": a["asset_id"]}))


@router.delete("/{asset_id}")
def delete_asset(asset_id: str, user: dict = Depends(require_roles("admin"))):
    """Deletes the asset and ALL its readings, predictions and maintenance records."""
    db = get_db()
    a = _get_or_404(db, asset_id)
    aid = a["asset_id"]
    removed = {c: getattr(db, c).delete_many({"asset_id": aid}).deleted_count
               for c in ("readings", "daily_aggregates", "predictions", "maintenance")}
    db.assets.delete_one({"asset_id": aid})
    return {"deleted": aid, "removed_related": removed}


@router.get("/{asset_id}/readings")
def get_readings(asset_id: str, limit: int = Query(120, ge=1, le=1000), user: dict = Depends(get_current_user)):
    db = get_db()
    a = _get_or_404(db, asset_id)
    return an.asset_trend(db, a["asset_id"], limit)


@router.post("/{asset_id}/readings", status_code=201)
def add_reading(asset_id: str, body: ReadingIn, user: dict = Depends(get_current_user)):
    db = get_db()
    a = _get_or_404(db, asset_id)
    ts = body.timestamp.replace(tzinfo=None) if body.timestamp else now()
    doc = body.model_dump()
    doc.update({"asset_id": a["asset_id"], "timestamp": ts, "is_outlier": False, "date": ts.strftime("%Y-%m-%d")})
    if db.readings.find_one({"asset_id": a["asset_id"], "timestamp": ts}):
        raise HTTPException(409, "A reading with this timestamp already exists for the asset")
    db.readings.insert_one(doc)
    return clean(doc)


@router.get("/{asset_id}/predictions")
def prediction_history(asset_id: str, limit: int = Query(20, ge=1, le=200), user: dict = Depends(get_current_user)):
    db = get_db()
    a = _get_or_404(db, asset_id)
    return clean_many(db.predictions.find({"asset_id": a["asset_id"]}, {"_id": 0}).sort("predicted_at", -1).limit(limit))
