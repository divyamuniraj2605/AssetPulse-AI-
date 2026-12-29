"""Report generation: statistics are computed in Python, the narrative is written by an LLM or a template."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime

from fastapi import HTTPException

from app.ai import llm, prompts
from app.models.documents import new_id, now
from app.services import analytics_service as an
from app.utils.serialization import clean

TITLES = {"monthly_maintenance": "Monthly Maintenance Report", "asset_health": "Asset Health Report",
          "downtime_cost": "Downtime & Cost Report"}


def latest_month_with_data(db) -> str | None:
    months = an.maintenance_by_month(db, months=120)
    return months[-1]["month"] if months else None


def _md_table(headers: list[str], rows: list[list]) -> str:
    if not rows:
        return "_No records._\n"
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def _data_monthly(db, month: str) -> dict:
    tasks = [t for t in db.maintenance.find({}, {"_id": 0}) if t.get("scheduled_date")
             and t["scheduled_date"].strftime("%Y-%m") == month]
    done = [t for t in tasks if t["status"] == "completed"]
    return {
        "month": month, "tasks_scheduled": len(tasks), "completed": len(done),
        "open_or_in_progress": sum(1 for t in tasks if t["status"] in an.OPEN_STATES),
        "by_priority": dict(Counter(t["priority"] for t in tasks)),
        "by_fault_category": dict(Counter(t.get("fault_category") or "Uncategorised" for t in tasks)),
        "total_cost": round(sum(t.get("cost") or 0 for t in done), 2),
        "downtime_hours": round(sum(t.get("downtime_hours") or 0 for t in done), 1),
        "fleet": an.summary(db), "top_risk_assets": an.top_risk_assets(db, 5),
    }


def _data_health(db) -> dict:
    assets = list(db.assets.find({}, {"_id": 0}))
    open_by = Counter(t["asset_id"] for t in db.maintenance.find({"status": {"$in": list(an.OPEN_STATES)}}, {"asset_id": 1}))
    rows = sorted(({"asset_id": a["asset_id"], "asset_name": a["asset_name"], "condition": an.condition_of(a),
                    "rul_display": (a.get("health") or {}).get("rul_display", "-"),
                    "rul_days": (a.get("health") or {}).get("rul_days", 9999),
                    "open_tasks": open_by.get(a["asset_id"], 0)} for a in assets), key=lambda r: r["rul_days"])
    return {"fleet": an.summary(db), "assets": rows}


def _data_downtime(db) -> dict:
    return {"fleet": an.summary(db), "by_asset": an.downtime_by_asset(db, 10), "by_fault": an.fault_categories(db),
            "by_month": an.maintenance_by_month(db, 12)}


def _template_summary(rtype: str, d: dict) -> str:
    f = d["fleet"]
    c = f["condition_distribution"]
    fleet_line = (f"The fleet has {f['total_assets']} assets: {c['Healthy']} Healthy, {c['Warning']} Warning and "
                  f"{c['Critical']} Critical according to the latest model predictions.")
    if rtype == "monthly_maintenance":
        return (f"In {d['month']}, {d['tasks_scheduled']} maintenance task(s) were scheduled; {d['completed']} are completed "
                f"and {d['open_or_in_progress']} remain open or in progress. Completed work cost {d['total_cost']:,.0f} and "
                f"caused {d['downtime_hours']} hours of downtime. {fleet_line} {f['overdue_tasks']} task(s) are overdue.")
    if rtype == "asset_health":
        worst = d["assets"][0] if d["assets"] else None
        extra = f" The asset with the shortest estimated remaining life is {worst['asset_id']} ({worst['rul_display']})." if worst and worst["condition"] != "Unknown" else ""
        return f"{fleet_line}{extra} There are {f['open_tasks']} open task(s) across the fleet."
    top = d["by_asset"][0] if d["by_asset"] else None
    extra = f" {top['asset_id']} has the highest recorded downtime at {top['downtime_hours']} hours." if top else ""
    return (f"Completed maintenance has cost {f['total_maintenance_cost']:,.0f} and {f['total_downtime_hours']} hours of "
            f"downtime in total.{extra} {fleet_line}")


def _markdown(rtype: str, title: str, d: dict, summary: str, engine: str) -> str:
    md = [f"# {title}", f"_Generated {datetime.utcnow():%Y-%m-%d %H:%M} UTC · summary engine: {engine}_", "",
          "## Executive summary", summary, ""]
    f = d["fleet"]
    c = f["condition_distribution"]
    md += ["## Fleet snapshot", _md_table(["Metric", "Value"], [
        ["Total assets", f["total_assets"]], ["Healthy / Warning / Critical", f"{c['Healthy']} / {c['Warning']} / {c['Critical']}"],
        ["Open tasks", f["open_tasks"]], ["Overdue tasks", f["overdue_tasks"]],
        ["Total maintenance cost (completed)", f"{f['total_maintenance_cost']:,.0f}"],
        ["Total downtime hours (completed)", f["total_downtime_hours"]]])]
    if rtype == "monthly_maintenance":
        md += [f"## Tasks in {d['month']}", _md_table(["Metric", "Value"], [
            ["Scheduled", d["tasks_scheduled"]], ["Completed", d["completed"]], ["Open / in progress", d["open_or_in_progress"]],
            ["Cost of completed work", f"{d['total_cost']:,.0f}"], ["Downtime hours", d["downtime_hours"]]]),
            "### By priority", _md_table(["Priority", "Tasks"], list(d["by_priority"].items())),
            "### By fault category", _md_table(["Fault category", "Tasks"], list(d["by_fault_category"].items())),
            "## Assets with highest predicted risk", _md_table(["Asset", "Condition", "Est. remaining life", "Open tasks"],
                [[f"{r['asset_id']} {r['asset_name']}", r["condition"], r["rul_display"], r["open_tasks"]] for r in d["top_risk_assets"]])]
    elif rtype == "asset_health":
        md += ["## Asset condition table", _md_table(["Asset", "Condition", "Est. remaining life", "Open tasks"],
               [[f"{r['asset_id']} {r['asset_name']}", r["condition"], r["rul_display"], r["open_tasks"]] for r in d["assets"]])]
    else:
        md += ["## Downtime by asset", _md_table(["Asset", "Downtime (h)", "Cost", "Tasks"],
               [[f"{r['asset_id']} {r['asset_name']}", r["downtime_hours"], f"{r['cost']:,.0f}", r["completed_tasks"]] for r in d["by_asset"]]),
               "## Fault categories", _md_table(["Category", "Tasks", "Cost", "Downtime (h)"],
               [[r["fault_category"], r["count"], f"{r['cost']:,.0f}", r["downtime_hours"]] for r in d["by_fault"]]),
               "## Monthly trend", _md_table(["Month", "Tasks", "Completed", "Cost", "Downtime (h)"],
               [[r["month"], r["tasks"], r["completed"], f"{r['cost']:,.0f}", r["downtime_hours"]] for r in d["by_month"]])]
    md += ["", "---", "_Predictions are model estimates trained on synthetic data and require review by qualified maintenance "
           "personnel. They are not a basis for safety-critical decisions._"]
    return "\n".join(md)


def generate(db, rtype: str, month: str | None, user: dict) -> dict:
    if rtype == "monthly_maintenance":
        month = month or latest_month_with_data(db)
        if not month:
            raise HTTPException(422, "There are no maintenance records to report on yet")
        data, period = _data_monthly(db, month), month
    elif rtype == "asset_health":
        data, period = _data_health(db), "current"
    else:
        data, period = _data_downtime(db), "last 12 months"
    narrative = llm.complete(prompts.REPORT_SYSTEM, "STATISTICS (JSON):\n" + json.dumps(data, default=str)[:9000], max_tokens=450)
    engine = (llm.provider() or "llm") if narrative else "offline-template"
    summary = narrative or _template_summary(rtype, data)
    title = f"{TITLES[rtype]} - {period}"
    doc = {"report_id": new_id("RPT-"), "report_type": rtype, "title": title, "period": period, "engine": engine,
           "data": json.loads(json.dumps(data, default=str)), "content_md": _markdown(rtype, title, data, summary, engine),
           "created_by": user["user_id"], "created_by_name": user["name"], "created_at": now()}
    db.reports.insert_one(doc)
    try:  # archive a copy to S3 (or local storage)
        from app.utils.storage import save_file
        save_file(f"reports/{doc['report_id']}.md", doc["content_md"].encode("utf-8"), "text/markdown")
    except Exception:  # archiving must never break report generation
        pass
    return clean(doc)
