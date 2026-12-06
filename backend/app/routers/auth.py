from fastapi import APIRouter, Depends, HTTPException

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.schemas.auth import LoginIn, RegisterIn
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(body: LoginIn):
    return auth_service.login(get_db(), body.email, body.password)


@router.post("/register", status_code=201)
def register(body: RegisterIn):
    """Self-registration always creates a *technician*. Admins assign other roles via /api/users."""
    if not settings.ALLOW_SELF_REGISTRATION:
        raise HTTPException(403, "Self-registration is disabled. Ask an administrator for an account.")
    return auth_service.create_user(get_db(), body.name, body.email, body.password, "technician")


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    from app.utils.serialization import clean
    return clean(user)
