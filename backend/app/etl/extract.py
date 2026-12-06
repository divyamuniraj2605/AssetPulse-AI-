"""EXTRACT: read CSV / Excel files (path or bytes) or existing database collections."""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}


class ExtractError(ValueError):
    pass


def extract_file(source: str | Path | bytes, filename: str = "") -> pd.DataFrame:
    """Read a CSV or XLSX source into a DataFrame (everything read as text first, typed later)."""
    name = filename or (str(source) if isinstance(source, (str, Path)) else "")
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ExtractError(f"Unsupported file type '{ext}'. Upload a .csv or .xlsx file.")
    buf = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        if ext == ".csv":
            df = pd.read_csv(buf, dtype=str, keep_default_na=True, skipinitialspace=True)
        else:
            df = pd.read_excel(buf, dtype=str, engine="openpyxl")
    except Exception as exc:  # malformed file
        raise ExtractError(f"Could not read the file: {exc}") from exc
    if df.empty:
        raise ExtractError("The file contains no data rows.")
    return df


def extract_collection(db, collection: str, query: dict | None = None, projection: dict | None = None) -> pd.DataFrame:
    """Read documents from MongoDB into a DataFrame."""
    proj = {"_id": 0, **(projection or {})}
    return pd.DataFrame(list(db[collection].find(query or {}, proj)))
