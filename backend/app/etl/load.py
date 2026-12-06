"""LOAD: write cleaned data to MongoDB (analytics collections) and to S3 / local storage."""
from __future__ import annotations

import io
import math
import uuid
from datetime import datetime

import pandas as pd

from app.etl.transform import SENSOR_COLUMNS
from app.utils.storage import save_file


def _py(v):
    """Convert pandas/numpy scalars (incl. NaN/NA/NaT) into plain Python values for Mongo."""
    if v is None or v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if hasattr(v, "item"):
        return v.item()
    return v


def _records(df: pd.DataFrame) -> list[dict]:
    return [{k: _py(v) for k, v in row.items()} for row in df.to_dict("records")]


def load_readings(db, df: pd.DataFrame, create_missing_assets: bool = False) -> dict:
    """Insert readings. Existing (asset_id, timestamp) pairs are replaced; unknown assets are skipped."""
    known = {a["asset_id"] for a in db.assets.find({}, {"asset_id": 1})}
    unknown = sorted(set(df["asset_id"]) - known)
    if unknown and create_missing_assets:
        db.assets.insert_many([{
            "asset_id": a, "asset_name": a, "machine_type": "Unknown", "manufacturer": None,
            "location": None, "installation_date": None, "status": "active",
            "created_at": datetime.utcnow(), "health": None} for a in unknown])
        known |= set(unknown)
        unknown = []
    skipped = int(df["asset_id"].isin(unknown).sum())
    df = df[df["asset_id"].isin(known)]
    if df.empty:
        return {"inserted": 0, "updated": 0, "skipped_unknown_assets": skipped, "unknown_assets": unknown}

    existing = {(d["asset_id"], d["timestamp"]) for d in db.readings.find(
        {"asset_id": {"$in": list(df["asset_id"].unique())}}, {"asset_id": 1, "timestamp": 1})}
    new_docs, updated = [], 0
    for doc in _records(df.drop(columns=["rul_days"], errors="ignore")):
        key = (doc["asset_id"], doc["timestamp"])
        if key in existing:
            db.readings.replace_one({"asset_id": doc["asset_id"], "timestamp": doc["timestamp"]}, doc)
            updated += 1
        else:
            new_docs.append(doc)
    for i in range(0, len(new_docs), 2000):
        db.readings.insert_many(new_docs[i:i + 2000])
    return {"inserted": len(new_docs), "updated": updated, "skipped_unknown_assets": skipped,
            "unknown_assets": unknown}


def load_daily_aggregates(db, agg: pd.DataFrame) -> int:
    if agg.empty:
        return 0
    keys = set(map(tuple, agg[["asset_id", "date"]].values.tolist()))
    for aid, day in keys:
        db.daily_aggregates.delete_many({"asset_id": aid, "date": day})
    docs = _records(agg)
    for i in range(0, len(docs), 2000):
        db.daily_aggregates.insert_many(docs[i:i + 2000])
    return len(docs)


def load_assets(db, df: pd.DataFrame) -> dict:
    inserted = updated = 0
    for doc in _records(df):
        if db.assets.find_one({"asset_id": doc["asset_id"]}):
            db.assets.update_one({"asset_id": doc["asset_id"]}, {"$set": doc})
            updated += 1
        else:
            doc.update({"created_at": datetime.utcnow(), "health": None})
            db.assets.insert_one(doc)
            inserted += 1
    return {"inserted": inserted, "updated": updated}


def load_maintenance(db, df: pd.DataFrame) -> dict:
    emails = {u["email"]: u["user_id"] for u in db.users.find({}, {"email": 1, "user_id": 1})}
    known = {a["asset_id"] for a in db.assets.find({}, {"asset_id": 1})}
    inserted = updated = skipped = unmatched_tech = 0
    for doc in _records(df):
        if doc["asset_id"] not in known:
            skipped += 1
            continue
        tech = doc.pop("assigned_technician", None)
        doc["assigned_technician"] = emails.get(str(tech).lower()) if tech else None
        if tech and not doc["assigned_technician"]:
            unmatched_tech += 1
        mid = doc.get("maintenance_id") or f"MNT-{uuid.uuid4().hex[:8].upper()}"
        doc["maintenance_id"] = mid
        if db.maintenance.find_one({"maintenance_id": mid}):
            db.maintenance.update_one({"maintenance_id": mid}, {"$set": doc})
            updated += 1
        else:
            doc["created_at"] = datetime.utcnow()
            db.maintenance.insert_one(doc)
            inserted += 1
    return {"inserted": inserted, "updated": updated, "skipped_unknown_assets": skipped,
            "technicians_not_matched": unmatched_tech}


def archive_processed(df: pd.DataFrame, dataset_type: str, upload_id: str) -> str:
    """Write the cleaned data as CSV to S3 / local storage and return its location."""
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return save_file(f"processed/{dataset_type}/{upload_id}.csv", buf.getvalue().encode("utf-8"), "text/csv")
