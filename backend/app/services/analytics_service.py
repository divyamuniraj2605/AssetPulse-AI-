"""Dashboard / reporting queries. Plain Python aggregation keeps this portable across MongoDB and mongomock."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta

from app.utils.serialization import clean_many

OPEN_STATES = ("open", "in_progress")
CONDITIONS = ["Healthy", "Warning", "Critical", "Unknown"]


def _today() -> datetime:
    n = datetime.utcnow()
    return datetime(n.year, n.month, n.day)


def condition_of(asset: dict) -> str:
    return (asset.get("health") or {}).get("condition") or "Unknown"


def summary(db) -> dict:
    assets = list(db.assets.find({}, {"_id": 0}))
    tasks = list(db.maintenance.find({}, {"_id": 0}))
    today = _today()
    open_tasks = [t for t in tasks if t["status"] in OPEN_STATES]
    overdue = [t for t in open_tasks if t.get("scheduled_date") and t["scheduled_date"] < today]
    completed = [t for t in tasks if t["status"] == "completed"]
    ruls = [a["health"]["rul_days"] for a in assets if a.get("health")]
    cond = Counter(condition_of(a) for a in assets)
    return {
        "total_assets": len(assets),
        "assets_by_status": dict(Counter(a.get("status", "active") for a in assets)),
        "condition_distribution": {c: cond.get(c, 0) for c in CONDITIONS},
        "open_tasks": len(open_tasks),
        "overdue_tasks": len(overdue),
        "high_or_critical_open_tasks": sum(1 for t in open_tasks if t["priority"] in ("critical", "high")),
        "completed_last_30_days": sum(1 for t in completed if t.get("completion_date")
                                      and t["completion_date"] >= today - timedelta(days=30)),
        "total_tasks": len(tasks),
        "total_maintenance_cost": round(sum(t.get("cost") or 0 for t in completed), 2),
        "total_downtime_hours": round(sum(t.get("downtime_hours") or 0 for t in completed), 1),
        "average_rul_days": round(sum(ruls) / len(ruls), 1) if ruls else None,
        "total_readings": db.readings.count_documents({}),
    }


def top_risk_assets(db, n: int = 5) -> list[dict]:
    risky = [a for a in db.assets.find({"health.condition": {"$in": ["Warning", "Critical"]}}, {"_id": 0})]
    risky.sort(key=lambda a: a["health"]["rul_days"])
    open_by_asset = Counter(t["asset_id"] for t in db.maintenance.find({"status": {"$in": list(OPEN_STATES)}},
                                                                       {"asset_id": 1}))
    out = []
    for a in risky[:n]:
        h = a["health"]
        out.append({"asset_id": a["asset_id"], "asset_name": a["asset_name"], "machine_type": a["machine_type"],
                    "location": a.get("location"), "condition": h["condition"], "rul_days": h["rul_days"],
                    "rul_display": h.get("rul_display"), "confidence": h.get("confidence"),
                    "open_tasks": open_by_asset.get(a["asset_id"], 0)})
    return out


def maintenance_by_month(db, months: int = 12) -> list[dict]:
    buckets: dict[str, dict] = defaultdict(lambda: {"tasks": 0, "completed": 0, "cost": 0.0, "downtime_hours": 0.0})
    for t in db.maintenance.find({}, {"_id": 0}):
        d = t.get("scheduled_date")
        if not d:
            continue
        b = buckets[d.strftime("%Y-%m")]
        b["tasks"] += 1
        if t["status"] == "completed":
            b["completed"] += 1
            b["cost"] += t.get("cost") or 0
            b["downtime_hours"] += t.get("downtime_hours") or 0
    rows = [{"month": m, **{k: round(v, 1) for k, v in b.items()}} for m, b in sorted(buckets.items())]
    return rows[-months:]


def fault_categories(db) -> list[dict]:
    agg: dict[str, dict] = defaultdict(lambda: {"count": 0, "cost": 0.0, "downtime_hours": 0.0})
    for t in db.maintenance.find({}, {"_id": 0}):
        c = t.get("fault_category") or "Uncategorised"
        agg[c]["count"] += 1
        agg[c]["cost"] += t.get("cost") or 0
        agg[c]["downtime_hours"] += t.get("downtime_hours") or 0
    rows = [{"fault_category": k, "count": v["count"], "cost": round(v["cost"], 2),
             "downtime_hours": round(v["downtime_hours"], 1)} for k, v in agg.items()]
    return sorted(rows, key=lambda r: -r["count"])


def downtime_by_asset(db, n: int = 10) -> list[dict]:
    names = {a["asset_id"]: a["asset_name"] for a in db.assets.find({}, {"asset_id": 1, "asset_name": 1})}
    agg: dict[str, dict] = defaultdict(lambda: {"downtime_hours": 0.0, "cost": 0.0, "tasks": 0})
    for t in db.maintenance.find({"status": "completed"}, {"_id": 0}):
        a = agg[t["asset_id"]]
        a["downtime_hours"] += t.get("downtime_hours") or 0
        a["cost"] += t.get("cost") or 0
        a["tasks"] += 1
    rows = [{"asset_id": k, "asset_name": names.get(k, k), "downtime_hours": round(v["downtime_hours"], 1),
             "cost": round(v["cost"], 2), "completed_tasks": v["tasks"]} for k, v in agg.items()]
    return sorted(rows, key=lambda r: -r["downtime_hours"])[:n]


def asset_trend(db, asset_id: str, limit: int = 120) -> list[dict]:
    rows = list(db.readings.find({"asset_id": asset_id}, {"_id": 0, "is_outlier": 0, "date": 0})
                .sort("timestamp", -1).limit(limit))
    return clean_many(reversed(rows))


def fleet_trend(db, days: int = 30) -> list[dict]:
    """Fleet-wide daily averages from the daily_aggregates analytics table."""
    last = db.daily_aggregates.find_one(sort=[("date", -1)])
    if not last:
        return []
    cutoff = (datetime.strptime(last["date"], "%Y-%m-%d") - timedelta(days=days)).strftime("%Y-%m-%d")
    by_day: dict[str, list[dict]] = defaultdict(list)
    for r in db.daily_aggregates.find({"date": {"$gt": cutoff}}, {"_id": 0}):
        by_day[r["date"]].append(r)
    out = []
    for day, rows in sorted(by_day.items()):
        n = len(rows)
        out.append({"date": day, "assets_reporting": n,
                    "avg_temperature": round(sum(r["temperature_mean"] for r in rows) / n, 2),
                    "avg_vibration": round(sum(r["vibration_mean"] for r in rows) / n, 3),
                    "avg_current": round(sum(r["current_mean"] for r in rows) / n, 2)})
    return out
