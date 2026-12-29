from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.schemas.auth import UserCreate, UserUpdate
from app.services import auth_service
from app.utils.security import hash_password
from app.utils.serialization import clean_many

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/technicians")
def technicians(user: dict = Depends(require_roles("admin", "manager"))):
    rows = get_db().users.find({"role": "technician", "is_active": True}, {"_id": 0, "user_id": 1, "name": 1, "email": 1})
    return clean_many(rows)


@router.get("")
def list_users(user: dict = Depends(require_roles("admin"))):
    return clean_many(get_db().users.find({}, {"_id": 0, "password_hash": 0}).sort("name", 1))


@router.post("", status_code=201)
def create_user(body: UserCreate, user: dict = Depends(require_roles("admin"))):
    return auth_service.create_user(get_db(), body.name, body.email, body.password, body.role)


@router.put("/{user_id}")
def update_user(user_id: str, body: UserUpdate, user: dict = Depends(require_roles("admin"))):
    db = get_db()
    target = db.users.find_one({"user_id": user_id})
    if not target:
        raise HTTPException(404, "User not found")
    changes = body.model_dump(exclude_none=True)
    if user_id == user["user_id"] and (changes.get("role", user["role"]) != "admin" or changes.get("is_active") is False):
        raise HTTPException(400, "You cannot remove your own admin role or disable your own account")
    if "password" in changes:
        changes["password_hash"] = hash_password(changes.pop("password"))
    if changes:
        db.users.update_one({"user_id": user_id}, {"$set": changes})
    return auth_service.public_user(db.users.find_one({"user_id": user_id}))


@router.delete("/{user_id}")
def delete_user(user_id: str, user: dict = Depends(require_roles("admin"))):
    if user_id == user["user_id"]:
        raise HTTPException(400, "You cannot delete your own account")
    res = get_db().users.delete_one({"user_id": user_id})
    if not res.deleted_count:
        raise HTTPException(404, "User not found")
    get_db().maintenance.update_many({"assigned_technician": user_id, "status": {"$in": ["open", "in_progress"]}},
                                     {"$set": {"assigned_technician": None}})      # back to "Unassigned"
    return {"deleted": user_id}
