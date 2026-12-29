from fastapi import APIRouter, Depends

from app.ai import llm
from app.database import get_db
from app.deps import get_current_user
from app.schemas.ai import ChatIn
from app.services import ai_service, ml_service

router = APIRouter(prefix="/api/ai", tags=["Generative AI"])


@router.get("/status")
def status(user: dict = Depends(get_current_user)):
    engines = {"gemini": "Gemini + grounded tools", "anthropic": "Claude + grounded tools"}
    return {"llm_enabled": llm.is_enabled(), "engine": engines.get(llm.provider(), "offline grounded templates"),
            "suggestions": ai_service.SUGGESTIONS}


@router.post("/chat")
def chat(body: ChatIn, user: dict = Depends(get_current_user)):
    return ai_service.chat(get_db(), body.message.strip())


@router.post("/recommendation/{asset_id}")
def recommendation(asset_id: str, user: dict = Depends(get_current_user)):
    db = get_db()
    prediction = ml_service.predict_for_asset(db, asset_id.upper(), user["user_id"])
    return ai_service.recommend(db, asset_id.upper(), prediction)
