import re
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models.documents import new_id, now
from app.schemas.maintenance import MaintenanceIn, MaintenanceUpdate
from app.utils.serialization import clean

router = APIRouter(prefix="/api/maintenance", tags=["Maintenance"])
TECH_FIELDS = {"status", "action_taken", "cost", "downtime_hours", "completion_date"}


def _dt(d):
    return datetime(d.year, d.month, d.day) if d else None


def _enrich(db, tasks: list[dict]) -> list[dict]:
    names = {a["asset_id"]: a["asset_name"] for a in db.assets.find({}, {"asset_id": 1, "asset_name": 1})}
    users = {u["user_id"]: u["name"] for u in db.users.find({}, {"user_id": 1, "name": 1})}
    out = []
    for t in tasks:
        t = clean(t)
        t["asset_name"] = names.get(t["asset_id"])
        t["technician_name"] = users.get(t.get("assigned_technician"))
        out.append(t)
    return out


@router.get("")
def list_tasks(status: str | None = None, priority: str | None = None, asset_id: str | None = None,
               q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(10, ge=1, le=200),
               user: dict = Depends(get_current_user)):
    db = get_db()
    query: dict = {}
    if status:
        query["status"] = status
    if priority:
        query["priority"] = priority
    if asset_id:
        query["asset_id"] = asset_id.upper()
    if q:
        query["issue"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    if user["role"] == "technician":           # technicians only see tasks assigned to them
        query["assigned_technician"] = user["user_id"]
    total = db.maintenance.count_documents(query)
    rows = list(db.maintenance.find(query, {"_id": 0}).sort("scheduled_date", -1).skip((page - 1) * page_size).limit(page_size))
    return {"items": _enrich(db, rows), "total": total, "page": page, "page_size": page_size}


@router.post("", status_code=201)
def create_task(body: MaintenanceIn, user: dict = Depends(require_roles("admin", "manager"))):
    db = get_db()
    aid = body.asset_id.upper()
    if not db.assets.find_one({"asset_id": aid}):
        raise HTTPException(404, f"Asset {aid} not found")
    if body.assigned_technician and not db.users.find_one({"user_id": body.assigned_technician}):
        raise HTTPException(422, "Assigned technician does not exist")
    doc = body.model_dump()
    doc.update({"maintenance_id": new_id("MNT-"), "asset_id": aid, "scheduled_date": _dt(body.scheduled_date),
                "status": "open", "completion_date": None, "action_taken": None, "cost": None,
                "downtime_hours": None, "created_by": user["user_id"], "created_at": now()})
    db.maintenance.insert_one(doc)
    return _enrich(db, [doc])[0]


@router.get("/{maintenance_id}")
def get_task(maintenance_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    t = db.maintenance.find_one({"maintenance_id": maintenance_id}, {"_id": 0})
    if not t or (user["role"] == "technician" and t.get("assigned_technician") != user["user_id"]):
        raise HTTPException(404, "Task not found")
    return _enrich(db, [t])[0]


@router.put("/{maintenance_id}")
def update_task(maintenance_id: str, body: MaintenanceUpdate, user: dict = Depends(get_current_user)):
    db = get_db()
    t = db.maintenance.find_one({"maintenance_id": maintenance_id})
    if not t:
        raise HTTPException(404, "Task not found")
    changes = body.model_dump(exclude_none=True)
    if user["role"] == "technician":
        if t.get("assigned_technician") != user["user_id"]:
            raise HTTPException(403, "You can only update tasks assigned to you")
        forbidden = set(changes) - TECH_FIELDS
        if forbidden:
            raise HTTPException(403, f"Technicians cannot change: {', '.join(sorted(forbidden))}")
    tech = changes.get("assigned_technician")        # unchanged value: the account may have been deleted since
    if tech and tech != t.get("assigned_technician") and not db.users.find_one({"user_id": changes["assigned_technician"]}):
        raise HTTPException(422, "Assigned technician does not exist")
    for f in ("scheduled_date", "completion_date"):
        if f in changes:
            changes[f] = _dt(changes[f])
    if changes.get("status") == "completed" and not changes.get("completion_date") and not t.get("completion_date"):
        changes["completion_date"] = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    changes["updated_at"] = now()
    db.maintenance.update_one({"maintenance_id": maintenance_id}, {"$set": changes})
    return _enrich(db, [db.maintenance.find_one({"maintenance_id": maintenance_id}, {"_id": 0})])[0]


@router.delete("/{maintenance_id}")
def delete_task(maintenance_id: str, user: dict = Depends(require_roles("admin", "manager"))):
    res = get_db().maintenance.delete_one({"maintenance_id": maintenance_id})
    if not res.deleted_count:
        raise HTTPException(404, "Task not found")
    return {"deleted": maintenance_id}
