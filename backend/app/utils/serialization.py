"""Helpers for turning Mongo documents into JSON-friendly dicts."""
from datetime import date, datetime
from typing import Any, Iterable


def iso(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def clean(doc: dict | None) -> dict | None:
    """Drop Mongo's _id and convert datetimes to ISO strings."""
    if doc is None:
        return None
    out = {}
    for k, v in doc.items():
        if k == "_id":
            continue
        if isinstance(v, dict):
            v = clean(v)
        out[k] = iso(v)
    return out


def clean_many(docs: Iterable[dict]) -> list[dict]:
    return [clean(d) for d in docs]


def parse_dt(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None
