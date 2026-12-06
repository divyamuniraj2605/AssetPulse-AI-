"""Predefined, read-only data-retrieval tools used by the AI assistant.

The assistant NEVER writes free-form database queries: it can only pick one of these functions
(with validated arguments). That keeps answers grounded in real records and prevents injection.
"""
from __future__ import annotations

from collections import Counter

from app.services import analytics_service as an
from app.utils.serialization import clean, clean_many

VALID_CONDITIONS = {"healthy": "Healthy", "warning": "Warning", "critical": "Critical"}
VALID_PRIORITIES = {"low", "medium", "high", "critical"}


def _names(db) -> dict:
    return {a["asset_id"]: a["asset_name"] for a in db.assets.find({}, {"asset_id": 1, "asset_name": 1})}


def _task_row(t: dict, names: dict) -> dict:
    return {"maintenance_id": t["maintenance_id"], "asset_id": t["asset_id"],
            "asset_name": names.get(t["asset_id"], t["asset_id"]), "issue": t["issue"], "priority": t["priority"],
            "status": t["status"], "scheduled_date": t["scheduled_date"].date().isoformat()}


def count_fleet_overview(db, **_) -> dict:
    s = an.summary(db)
    return {"tool": "count_fleet_overview", "title": "Fleet overview", "records": [s], "count": 1}


def assets_by_condition(db, condition: str = "Critical", **_) -> dict:
    cond = VALID_CONDITIONS.get(str(condition).lower())
    if not cond:
        return {"tool": "assets_by_condition", "title": "Assets by condition", "records": [], "count": 0,
                "error": f"Unknown condition '{condition}'."}
    rows = []
    for a in db.assets.find({"health.condition": cond}, {"_id": 0}):
        h = a["health"]
        rows.append({"asset_id": a["asset_id"], "asset_name": a["asset_name"], "machine_type": a["machine_type"],
                     "location": a.get("location"), "condition": cond, "rul_days": h["rul_days"],
                     "rul_display": h.get("rul_display"), "confidence": h.get("confidence")})
    rows.sort(key=lambda r: r["rul_days"])
    return {"tool": "assets_by_condition", "title": f"{cond} assets", "records": rows, "count": len(rows),
            "args": {"condition": cond}}


def assets_needing_review(db, **_) -> dict:
    rows = an.top_risk_assets(db, n=50)
    return {"tool": "assets_needing_review", "title": "Assets needing review (Warning + Critical)",
            "records": rows, "count": len(rows)}


def asset_details(db, asset_id: str = "", **_) -> dict:
    a = db.assets.find_one({"asset_id": str(asset_id).upper()}, {"_id": 0})
    if not a:
        return {"tool": "asset_details", "title": "Asset details", "records": [], "count": 0,
                "error": f"No asset with ID '{asset_id}' exists."}
    names = _names(db)
    latest = db.readings.find_one({"asset_id": a["asset_id"]}, {"_id": 0, "is_outlier": 0, "date": 0},
                                  sort=[("timestamp", -1)])
    tasks = list(db.maintenance.find({"asset_id": a["asset_id"]}, {"_id": 0}).sort("scheduled_date", -1).limit(5))
    rec = {"asset": clean(a), "latest_reading": clean(latest),
           "recent_maintenance": [_task_row(t, names) for t in tasks]}
    return {"tool": "asset_details", "title": f"Details for {a['asset_id']}", "records": [rec], "count": 1,
            "args": {"asset_id": a["asset_id"]}}


def recent_readings(db, asset_id: str = "", **_) -> dict:
    aid = str(asset_id).upper()
    if not db.assets.find_one({"asset_id": aid}):
        return {"tool": "recent_readings", "title": "Recent readings", "records": [], "count": 0,
                "error": f"No asset with ID '{asset_id}' exists."}
    rows = clean_many(db.readings.find({"asset_id": aid}, {"_id": 0, "is_outlier": 0, "date": 0, "asset_id": 0})
                      .sort("timestamp", -1).limit(7))
    return {"tool": "recent_readings", "title": f"Last {len(rows)} readings for {aid}", "records": rows,
            "count": len(rows), "args": {"asset_id": aid}}


def open_maintenance(db, asset_id: str | None = None, priority: str | None = None, **_) -> dict:
    q: dict = {"status": {"$in": list(an.OPEN_STATES)}}
    if asset_id:
        q["asset_id"] = str(asset_id).upper()
    if priority and str(priority).lower() in VALID_PRIORITIES:
        q["priority"] = str(priority).lower()
    names = _names(db)
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    rows = [_task_row(t, names) for t in db.maintenance.find(q, {"_id": 0})]
    rows.sort(key=lambda r: (order[r["priority"]], r["scheduled_date"]))
    return {"tool": "open_maintenance", "title": "Open maintenance tasks", "records": rows, "count": len(rows),
            "args": {k: v for k, v in {"asset_id": asset_id, "priority": priority}.items() if v}}


def overdue_maintenance(db, **_) -> dict:
    today = an._today()
    names = _names(db)
    rows = [_task_row(t, names) for t in db.maintenance.find(
        {"status": {"$in": list(an.OPEN_STATES)}, "scheduled_date": {"$lt": today}}, {"_id": 0})]
    rows.sort(key=lambda r: r["scheduled_date"])
    return {"tool": "overdue_maintenance", "title": "Overdue maintenance tasks", "records": rows, "count": len(rows)}


def downtime_summary(db, **_) -> dict:
    rows = an.downtime_by_asset(db, n=10)
    return {"tool": "downtime_summary", "title": "Downtime by asset (completed work)", "records": rows,
            "count": len(rows)}


def cost_summary(db, **_) -> dict:
    s = an.summary(db)
    by_fault = an.fault_categories(db)
    rec = {"total_maintenance_cost": s["total_maintenance_cost"], "by_fault_category": by_fault[:8]}
    return {"tool": "cost_summary", "title": "Maintenance cost summary", "records": [rec], "count": 1}


def fault_categories(db, **_) -> dict:
    rows = an.fault_categories(db)
    return {"tool": "fault_categories", "title": "Maintenance by fault category", "records": rows, "count": len(rows)}


TOOLS = {
    "count_fleet_overview": count_fleet_overview, "assets_by_condition": assets_by_condition,
    "assets_needing_review": assets_needing_review, "asset_details": asset_details,
    "recent_readings": recent_readings, "open_maintenance": open_maintenance,
    "overdue_maintenance": overdue_maintenance, "downtime_summary": downtime_summary,
    "cost_summary": cost_summary, "fault_categories": fault_categories,
}


def run_tool(db, name: str, args: dict | None) -> dict:
    fn = TOOLS[name]
    safe = {k: v for k, v in (args or {}).items() if k in {"condition", "asset_id", "priority"} and isinstance(v, str)}
    return fn(db, **safe)
