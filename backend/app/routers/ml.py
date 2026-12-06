from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.ml_models.features import LIMITATIONS
from app.ml_models.predict import bundle
from app.schemas.ml import PredictIn
from app.services import ml_service
from app.utils.serialization import clean_many

router = APIRouter(prefix="/api/ml", tags=["Machine Learning"])


@router.get("/models")
def model_metadata(user: dict = Depends(get_current_user)):
    """Metrics, model comparison, clusters and limitations of the deployed models."""
    meta = bundle.load().meta
    keep = ("version", "trained_at", "sklearn_version", "synthetic_data", "features", "rul_cap", "thresholds",
            "dataset", "split", "regression", "classification", "clustering", "feature_importance")
    return {**{k: meta[k] for k in keep}, "limitations": LIMITATIONS}


@router.post("/predict")
def predict(body: PredictIn, user: dict = Depends(get_current_user)):
    """What-if prediction from manually entered readings (nothing is stored)."""
    return bundle.predict(body.model_dump())


@router.post("/predict/asset/{asset_id}")
def predict_asset(asset_id: str, user: dict = Depends(get_current_user)):
    """Predict from the latest stored readings of an asset; stores the prediction and updates its health."""
    return ml_service.predict_for_asset(get_db(), asset_id.upper(), user["user_id"])


@router.post("/predict/all")
def predict_all(user: dict = Depends(require_roles("admin", "manager"))):
    return ml_service.predict_all(get_db(), user["user_id"])


@router.get("/predictions")
def latest_predictions(limit: int = Query(50, ge=1, le=500), user: dict = Depends(get_current_user)):
    return clean_many(get_db().predictions.find({}, {"_id": 0}).sort("predicted_at", -1).limit(limit))


@router.post("/train")
def train(user: dict = Depends(require_roles("admin"))):
    """Retrain all models from data/raw (takes roughly 30-60 seconds)."""
    meta = ml_service.retrain()
    return {"message": "Models retrained", "version": meta["version"],
            "regression_selected": meta["regression"]["selected"], "classification_selected": meta["classification"]["selected"]}
