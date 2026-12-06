"""TRANSFORM: validate, clean, derive and aggregate data using Pandas.

Every function returns the cleaned DataFrame plus counters, so that the ETL
report can show exactly what was changed (rows dropped, values filled, ...).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

SENSOR_COLUMNS = ["temperature", "vibration", "pressure", "rotational_speed", "current"]
READING_COLUMNS = ["asset_id", "timestamp", *SENSOR_COLUMNS, "operating_hours"]

# Physical plausibility limits - values outside are treated as sensor glitches.
VALID_RANGES = {
    "temperature": (-50, 300),
    "vibration": (0, 50),
    "pressure": (0, 1000),
    "rotational_speed": (0, 20000),
    "current": (0, 1000),
    "operating_hours": (0, 1_000_000),
}

DATASET_SPECS = {
    "readings": {"required": READING_COLUMNS},
    "training": {"required": [*READING_COLUMNS, "rul_days"]},
    "assets": {"required": ["asset_id", "asset_name", "machine_type"]},
    "maintenance": {"required": ["asset_id", "issue", "priority", "scheduled_date"]},
}
PRIORITIES = {"low", "medium", "high", "critical"}
MAINT_STATUS = {"open", "in_progress", "completed", "cancelled"}
ASSET_STATUS = {"active", "inactive", "under_maintenance", "retired"}


class ETLValidationError(ValueError):
    """Raised when an uploaded file cannot be processed (e.g. missing columns)."""


@dataclass
class ETLReport:
    dataset_type: str
    rows_in: int = 0
    rows_out: int = 0
    invalid_rows_dropped: int = 0
    duplicates_removed: int = 0
    out_of_range_values: int = 0
    missing_values_filled: int = 0
    outliers_flagged: int = 0
    notes: list[str] = field(default_factory=list)
    stages: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]
    return df


def _strip_strings(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype("string").str.strip()
        df[col] = df[col].replace({"": pd.NA})
    return df


def _check_required(df: pd.DataFrame, dataset_type: str) -> None:
    missing = [c for c in DATASET_SPECS[dataset_type]["required"] if c not in df.columns]
    if missing:
        raise ETLValidationError(
            f"Missing required column(s) for '{dataset_type}' data: {', '.join(missing)}. "
            f"Found: {', '.join(df.columns)}")


# --------------------------------------------------------------------- readings
def transform_readings(df: pd.DataFrame, report: ETLReport, with_label: bool = False) -> pd.DataFrame:
    dtype = "training" if with_label else "readings"
    _check_required(df, dtype)
    cols = DATASET_SPECS[dtype]["required"]
    df = df[cols].copy()

    # 1. type conversion
    df["asset_id"] = df["asset_id"].astype("string").str.strip().str.upper()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True).dt.tz_localize(None)
    numeric = [*SENSOR_COLUMNS, "operating_hours"] + (["rul_days"] if with_label else [])
    for c in numeric:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    report.stages["type_conversion"] = "asset_id->UPPER, timestamp->datetime, sensors->float"

    # 2. drop rows without a usable key
    before = len(df)
    df = df.dropna(subset=["asset_id", "timestamp"])
    report.invalid_rows_dropped += before - len(df)

    # 3. remove duplicates (same asset + timestamp)
    before = len(df)
    df = df.drop_duplicates(subset=["asset_id", "timestamp"], keep="last")
    report.duplicates_removed += before - len(df)

    # 4. validate physical ranges -> glitches become missing
    for col, (lo, hi) in VALID_RANGES.items():
        bad = df[col].notna() & ((df[col] < lo) | (df[col] > hi))
        report.out_of_range_values += int(bad.sum())
        df.loc[bad, col] = np.nan

    # 5. handle missing values: interpolate within each asset, then asset median, then global median
    df = df.sort_values(["asset_id", "timestamp"]).reset_index(drop=True)
    missing_before = int(df[[*SENSOR_COLUMNS, "operating_hours"]].isna().sum().sum())
    for col in [*SENSOR_COLUMNS, "operating_hours"]:
        df[col] = df.groupby("asset_id")[col].transform(lambda s: s.interpolate(limit=3, limit_direction="both"))
        df[col] = df[col].fillna(df.groupby("asset_id")[col].transform("median"))
        df[col] = df[col].fillna(df[col].median())
    still = int(df[[*SENSOR_COLUMNS, "operating_hours"]].isna().sum().sum())
    report.missing_values_filled += missing_before - still
    if still:  # nothing to fill from (e.g. an entire column is empty)
        before = len(df)
        df = df.dropna(subset=[*SENSOR_COLUMNS, "operating_hours"])
        report.invalid_rows_dropped += before - len(df)
    if with_label:
        before = len(df)
        df = df.dropna(subset=["rul_days"])
        df = df[df["rul_days"] >= 0]
        report.invalid_rows_dropped += before - len(df)

    # 6. outlier analysis (IQR x 3). Outliers are FLAGGED, not removed - they may be genuine faults.
    flag = pd.Series(False, index=df.index)
    for col in SENSOR_COLUMNS:
        q1, q3 = df[col].quantile([0.25, 0.75])
        iqr = q3 - q1
        flag |= (df[col] < q1 - 3 * iqr) | (df[col] > q3 + 3 * iqr)
    df["is_outlier"] = flag
    report.outliers_flagged = int(flag.sum())

    # 7. derived columns
    df["date"] = df["timestamp"].dt.strftime("%Y-%m-%d")
    for c in SENSOR_COLUMNS + ["operating_hours"]:
        df[c] = df[c].round(3)
    return df


def daily_aggregates(readings: pd.DataFrame) -> pd.DataFrame:
    """Aggregate readings to one row per asset per day (analytics table)."""
    if readings.empty:
        return pd.DataFrame()
    g = readings.groupby(["asset_id", "date"])
    agg = g.agg(
        n_readings=("timestamp", "count"),
        **{f"{c}_mean": (c, "mean") for c in SENSOR_COLUMNS},
        temperature_max=("temperature", "max"),
        vibration_max=("vibration", "max"),
    ).reset_index()
    return agg.round(3)


# ----------------------------------------------------------------------- assets
def transform_assets(df: pd.DataFrame, report: ETLReport) -> pd.DataFrame:
    _check_required(df, "assets")
    for c in ["manufacturer", "location", "installation_date", "status"]:
        if c not in df.columns:
            df[c] = pd.NA
    df = df[["asset_id", "asset_name", "machine_type", "manufacturer", "location", "installation_date", "status"]].copy()
    df["asset_id"] = df["asset_id"].astype("string").str.upper()
    before = len(df)
    df = df.dropna(subset=["asset_id", "asset_name", "machine_type"])
    report.invalid_rows_dropped += before - len(df)
    before = len(df)
    df = df.drop_duplicates(subset=["asset_id"], keep="last")
    report.duplicates_removed += before - len(df)
    df["status"] = df["status"].astype("string").str.lower().str.replace(" ", "_")
    bad = ~df["status"].isin(ASSET_STATUS)
    report.missing_values_filled += int(bad.sum())
    df.loc[bad, "status"] = "active"
    df["installation_date"] = pd.to_datetime(df["installation_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    return df.reset_index(drop=True)


# ------------------------------------------------------------------ maintenance
def transform_maintenance(df: pd.DataFrame, report: ETLReport) -> pd.DataFrame:
    _check_required(df, "maintenance")
    optional = ["maintenance_id", "status", "assigned_technician", "fault_category", "completion_date",
                "action_taken", "cost", "downtime_hours"]
    for c in optional:
        if c not in df.columns:
            df[c] = pd.NA
    df = df[[*DATASET_SPECS["maintenance"]["required"], *optional]].copy()
    df["asset_id"] = df["asset_id"].astype("string").str.upper()
    df["priority"] = df["priority"].astype("string").str.lower()
    df["status"] = df["status"].astype("string").str.lower().str.replace(" ", "_")
    df["scheduled_date"] = pd.to_datetime(df["scheduled_date"], errors="coerce")
    df["completion_date"] = pd.to_datetime(df["completion_date"], errors="coerce")
    df["cost"] = pd.to_numeric(df["cost"], errors="coerce")
    df["downtime_hours"] = pd.to_numeric(df["downtime_hours"], errors="coerce")

    before = len(df)
    df = df.dropna(subset=["asset_id", "issue", "scheduled_date"])
    df = df[df["priority"].isin(PRIORITIES)]
    report.invalid_rows_dropped += before - len(df)

    before = len(df)
    key = df["maintenance_id"].notna()
    dup_ids = df[key].duplicated(subset=["maintenance_id"], keep="last")
    df = pd.concat([df[key][~dup_ids], df[~key]]).drop_duplicates(
        subset=["asset_id", "issue", "scheduled_date"], keep="last")
    report.duplicates_removed += before - len(df)

    bad_status = ~df["status"].isin(MAINT_STATUS)
    report.missing_values_filled += int(bad_status.sum())
    df.loc[bad_status, "status"] = "open"
    # negative costs / downtime are invalid
    neg = (df["cost"] < 0) | (df["downtime_hours"] < 0)
    report.out_of_range_values += int(neg.sum())
    df.loc[df["cost"] < 0, "cost"] = np.nan
    df.loc[df["downtime_hours"] < 0, "downtime_hours"] = np.nan
    return df.reset_index(drop=True)
