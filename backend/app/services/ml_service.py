"""Glue between the database and the ML models."""
from __future__ import annotations

import logging
import threading

from fastapi import HTTPException

from app.ml_models.features import FEATURES, SENSORS
from app.ml_models.predict import bundle
from app.models.documents import now

log = logging.getLogger("assetpulse.ml")
_train_lock = threading.Lock()
SMOOTHING_WINDOW = 3     # mean of the last N readings is used to reduce sensor noise


def ensure_models() -> None:
    """Train models on first start if no artifacts exist (e.g. fresh checkout)."""
    if bundle.available():
        bundle.load()
        return
    log.warning("No trained models found - training now (about 30-60 seconds)...")
    retrain()


def retrain() -> dict:
    from app.ml_models.train_model import train
    if not _train_lock.acquire(blocking=False):
        raise HTTPException(409, "Training is already running")
    try:
        meta = train()
        bundle.load(force=True)
        return meta
    finally:
        _train_lock.release()


def latest_features(db, asset_id: str) -> tuple[dict, dict]:
    """Return (features, info) from the most recent readings of an asset."""
    rows = list(db.readings.find({"asset_id": asset_id}, {"_id": 0}).sort("timestamp", -1).limit(SMOOTHING_WINDOW))
    if not rows:
        raise HTTPException(422, f"Asset {asset_id} has no sensor readings yet - upload or enter readings first")
    feats = {s: sum(r[s] for r in rows) / len(rows) for s in SENSORS}
    feats["operating_hours"] = rows[0]["operating_hours"]
    return feats, {"readings_used": len(rows), "latest_timestamp": rows[0]["timestamp"]}


def predict_for_asset(db, asset_id: str, user_id: str | None = None) -> dict:
    asset = db.assets.find_one({"asset_id": asset_id})
    if not asset:
        raise HTTPException(404, "Asset not found")
    feats, info = latest_features(db, asset_id)
    result = bundle.predict(feats)
    result.update({"asset_id": asset_id, **info})
    predicted_at = now()
    health = {"condition": result["condition"], "rul_days": result["rul_days"], "rul_display": result["rul_display"],
              "confidence": result["confidence"], "cluster": result["cluster"]["label"],
              "model_version": result["model_info"]["version"], "predicted_at": predicted_at}
    db.predictions.insert_one({
        "asset_id": asset_id, "predicted_at": predicted_at, "rul_days": result["rul_days"],
        "condition": result["condition"], "probabilities": result["probabilities"],
        "cluster": result["cluster"], "model_version": result["model_info"]["version"],
        "inputs": result["inputs"], "requested_by": user_id})
    db.assets.update_one({"asset_id": asset_id}, {"$set": {"health": health}})
    result["predicted_at"] = predicted_at.isoformat()
    return result


def predict_all(db, user_id: str | None = None) -> dict:
    done, skipped = 0, []
    for a in db.assets.find({"status": {"$ne": "retired"}}, {"asset_id": 1}):
        try:
            predict_for_asset(db, a["asset_id"], user_id)
            done += 1
        except HTTPException:
            skipped.append(a["asset_id"])
    return {"predicted": done, "skipped_no_readings": skipped}
