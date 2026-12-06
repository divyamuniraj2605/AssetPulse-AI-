from fastapi import APIRouter, Depends, Query

from app.database import get_db
from app.deps import get_current_user
from app.services import analytics_service as an

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/summary")
def summary(user: dict = Depends(get_current_user)):
    db = get_db()
    return {**an.summary(db), "top_risk_assets": an.top_risk_assets(db, 5)}


@router.get("/maintenance-by-month")
def by_month(months: int = Query(12, ge=1, le=60), user: dict = Depends(get_current_user)):
    return an.maintenance_by_month(get_db(), months)


@router.get("/fault-categories")
def faults(user: dict = Depends(get_current_user)):
    return an.fault_categories(get_db())


@router.get("/downtime-by-asset")
def downtime(user: dict = Depends(get_current_user)):
    return an.downtime_by_asset(get_db(), 10)


@router.get("/fleet-trend")
def fleet_trend(days: int = Query(30, ge=7, le=365), user: dict = Depends(get_current_user)):
    return an.fleet_trend(get_db(), days)
