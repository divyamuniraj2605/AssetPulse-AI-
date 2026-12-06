"""ETL orchestration: Extract -> Transform -> Load (+ archive to S3/local)."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd

from app.etl import extract, load, transform
from app.etl.transform import ETLReport, ETLValidationError, normalize_columns

log = logging.getLogger("assetpulse.etl")


def clean_dataframe(raw: pd.DataFrame, dataset_type: str) -> tuple[pd.DataFrame, ETLReport]:
    """Extract-free part of the pipeline (used by the ML training script too)."""
    if dataset_type not in transform.DATASET_SPECS:
        raise ETLValidationError(f"Unknown dataset type '{dataset_type}'.")
    report = ETLReport(dataset_type=dataset_type, rows_in=len(raw))
    df = normalize_columns(raw)
    df = transform._strip_strings(df)
    if dataset_type in ("readings", "training"):
        out = transform.transform_readings(df, report, with_label=(dataset_type == "training"))
    elif dataset_type == "assets":
        out = transform.transform_assets(df, report)
    else:
        out = transform.transform_maintenance(df, report)
    report.rows_out = len(out)
    return out, report


def run_pipeline(db, source, filename: str, dataset_type: str, *, create_missing_assets: bool = False,
                 archive: bool = True, load_to_db: bool = True) -> dict:
    """Full ETL run. Returns a JSON-friendly report."""
    started = datetime.utcnow()
    upload_id = uuid.uuid4().hex[:12]

    raw = extract.extract_file(source, filename)                       # E
    cleaned, report = clean_dataframe(raw, dataset_type)               # T
    load_info: dict = {}
    if load_to_db:                                                     # L
        if dataset_type == "readings":
            load_info = load.load_readings(db, cleaned, create_missing_assets)
            agg = transform.daily_aggregates(cleaned)
            load_info["daily_aggregates_written"] = load.load_daily_aggregates(db, agg)
        elif dataset_type == "assets":
            load_info = load.load_assets(db, cleaned)
        elif dataset_type == "maintenance":
            load_info = load.load_maintenance(db, cleaned)
        elif dataset_type == "training":
            raise ETLValidationError("'training' data is used for model training, not loaded into the live database.")
    location = load.archive_processed(cleaned, dataset_type, upload_id) if archive else None

    result = {
        "upload_id": upload_id,
        "dataset_type": dataset_type,
        "filename": Path(filename).name,
        "etl": report.to_dict(),
        "load": load_info,
        "processed_file": location,
        "duration_seconds": round((datetime.utcnow() - started).total_seconds(), 3),
        "created_at": started,
    }
    log.info("ETL %s finished: %s rows in -> %s rows out", dataset_type, report.rows_in, report.rows_out)
    return result
