"""User accounts and login (with a simple in-memory brute-force lock)."""
import time
from collections import defaultdict

from fastapi import HTTPException, status

from app.models.documents import new_id, now
from app.utils.security import create_access_token, hash_password, verify_password
from app.utils.serialization import clean

MAX_FAILURES = 5
LOCK_SECONDS = 300
_failures: dict[str, list[float]] = defaultdict(list)


def _recent_failures(email: str) -> list[float]:
    cutoff = time.time() - LOCK_SECONDS
    _failures[email] = [t for t in _failures[email] if t > cutoff]
    return _failures[email]


def create_user(db, name: str, email: str, password: str, role: str = "technician") -> dict:
    email = email.strip().lower()
    if db.users.find_one({"email": email}):
        raise HTTPException(status.HTTP_409_CONFLICT, "A user with this email already exists")
    doc = {"user_id": new_id(), "name": name.strip(), "email": email, "password_hash": hash_password(password),
           "role": role, "is_active": True, "created_at": now()}
    db.users.insert_one(doc)
    return public_user(doc)


def public_user(doc: dict) -> dict:
    out = clean(doc)
    out.pop("password_hash", None)
    return out


def login(db, email: str, password: str) -> dict:
    email = email.strip().lower()
    if len(_recent_failures(email)) >= MAX_FAILURES:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Try again in a few minutes.")
    user = db.users.find_one({"email": email})
    if not user or not user.get("is_active", True) or not verify_password(password, user["password_hash"]):
        _failures[email].append(time.time())
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    _failures.pop(email, None)
    return {"access_token": create_access_token(user["user_id"], user["role"]), "token_type": "bearer",
            "user": public_user(user)}


def reset_lockouts() -> None:
    _failures.clear()
