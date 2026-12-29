"""AI assistant: question -> tool routing -> data retrieval -> grounded answer; plus recommendations.

Grounding rules (Responsible AI):
  * Data always comes from `app.ai.tools` (predefined read-only queries) - never invented by the model.
  * The retrieved records are returned to the UI next to the answer so the user can verify them.
  * Without an LLM key the answer is produced by deterministic templates from the same records.
"""
from __future__ import annotations

import json
import logging
import re

from app.ai import llm, prompts, tools
from app.ml_models.features import LIMITATIONS
from app.ml_models.predict import bundle
from app.services import analytics_service as an
from app.utils.serialization import clean

log = logging.getLogger("assetpulse.ai")
DISCLAIMER = "AI output is advisory and based on stored records and model estimates. A qualified technician must review it before any action."
SUGGESTIONS = ["Which machines have a critical status?", "Which assets need review first?",
               "Show open maintenance tasks", "Which tasks are overdue?", "Give me a fleet overview",
               "Show details for AST-013", "Where is downtime highest?"]
ASSET_ID_RE = re.compile(r"\b([A-Za-z]{2,4}-\d{1,4})\b")


# ------------------------------------------------------------------ routing
def _find_asset_id(db, question: str) -> str | None:
    m = ASSET_ID_RE.search(question)
    if m and db.assets.find_one({"asset_id": m.group(1).upper()}):
        return m.group(1).upper()
    q = question.lower()
    for a in db.assets.find({}, {"asset_id": 1, "asset_name": 1}):
        if a["asset_name"].lower() in q:
            return a["asset_id"]
    return m.group(1).upper() if m else None     # unknown id: let the tool report "not found"


def route_offline(db, question: str) -> tuple[str, dict]:
    q = question.lower()
    aid = _find_asset_id(db, question)
    has = lambda *w: any(x in q for x in w)  # noqa: E731
    if aid and has("reading", "sensor", "temperature", "vibration", "trend", "pressure", "current"):
        return "recent_readings", {"asset_id": aid}
    if aid and has("task", "maintenance", "work order", "open", "pending", "scheduled"):
        return "open_maintenance", {"asset_id": aid}
    if aid:
        return "asset_details", {"asset_id": aid}
    if has("overdue", "late", "past due", "missed"):
        return "overdue_maintenance", {}
    if has("downtime"):
        return "downtime_summary", {}
    if has("cost", "spend", "spent", "expens"):
        return "cost_summary", {}
    if has("fault", "failure type", "common issue", "most common", "category"):
        return "fault_categories", {}
    if has("critical"):
        return "assets_by_condition", {"condition": "Critical"}
    if has("warning"):
        return "assets_by_condition", {"condition": "Warning"}
    if has("healthy", "good condition"):
        return "assets_by_condition", {"condition": "Healthy"}
    if has("review", "attention", "priorit", "inspect", "at risk", "risk", "need", "first", "urgent"):
        return "assets_needing_review", {}
    if has("task", "maintenance", "work order", "open", "pending"):
        return "open_maintenance", {}
    if has("overview", "summary", "how many", "status", "fleet", "total"):
        return "count_fleet_overview", {}
    return "none", {}


def route(db, question: str) -> tuple[str, dict, str]:
    """Return (tool, args, engine). The LLM router is validated; any problem falls back to keywords."""
    raw = llm.complete(prompts.ROUTER_SYSTEM, f"Q: {question}\nA:", max_tokens=120, temperature=0.0)
    if raw:
        try:
            parsed = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
            name = parsed.get("tool")
            if name in tools.TOOLS or name == "none":
                return name, parsed.get("args") or {}, "llm"
        except (ValueError, AttributeError):
            log.warning("LLM router returned unparseable output; using keyword router")
    name, args = route_offline(db, question)
    return name, args, "offline"


# ------------------------------------------------------------- offline answers
def _bullets(rows, fmt, limit=12):
    lines = [f"- {fmt(r)}" for r in rows[:limit]]
    if len(rows) > limit:
        lines.append(f"- ...and {len(rows) - limit} more (see the data table below).")
    return "\n".join(lines)


def render_offline(res: dict) -> str:
    tool, rows = res["tool"], res["records"]
    if res.get("error"):
        return res["error"] + " Please check the asset ID."
    if tool == "assets_by_condition":
        cond = res["args"]["condition"]
        if not rows:
            return f"No assets are currently classified as {cond}."
        return (f"{len(rows)} asset(s) are currently classified as {cond} (model estimates):\n" +
                _bullets(rows, lambda r: f"{r['asset_id']} - {r['asset_name']} ({r['location']}): est. remaining life {r['rul_display']}"))
    if tool == "assets_needing_review":
        if not rows:
            return "No assets are currently classified as Warning or Critical."
        return ("These assets are predicted to need review, ordered by shortest estimated remaining life:\n" +
                _bullets(rows, lambda r: f"{r['asset_id']} - {r['asset_name']}: {r['condition']}, est. {r['rul_display']}, {r['open_tasks']} open task(s)"))
    if tool == "count_fleet_overview":
        s = rows[0]
        c = s["condition_distribution"]
        return (f"The fleet has {s['total_assets']} assets. Predicted condition: {c['Healthy']} Healthy, "
                f"{c['Warning']} Warning, {c['Critical']} Critical, {c['Unknown']} without a prediction. "
                f"There are {s['open_tasks']} open maintenance task(s), {s['overdue_tasks']} of them overdue.")
    if tool == "asset_details":
        r = rows[0]
        a, h = r["asset"], r["asset"].get("health") or {}
        pred = (f"predicted {h['condition']} with an estimated remaining life of {h['rul_display']}"
                if h else "no prediction has been made yet")
        open_n = sum(1 for t in r["recent_maintenance"] if t["status"] in an.OPEN_STATES)
        return (f"{a['asset_id']} is {a['asset_name']} ({a['machine_type']}) at {a.get('location') or 'an unspecified location'}, "
                f"status {a['status']}; {pred}. Among its latest {len(r['recent_maintenance'])} maintenance records, {open_n} are open.")
    if tool == "recent_readings":
        if not rows:
            return "This asset has no sensor readings yet."
        l = rows[0]
        return (f"Latest reading ({l['timestamp'][:10]}): temperature {l['temperature']}, vibration {l['vibration']}, "
                f"pressure {l['pressure']}, speed {l['rotational_speed']}, current {l['current']}. The table lists the last {len(rows)} readings.")
    if tool in ("open_maintenance", "overdue_maintenance"):
        label = "overdue" if tool == "overdue_maintenance" else "open"
        if not rows:
            return f"There are no {label} maintenance tasks."
        return (f"There are {len(rows)} {label} task(s):\n" +
                _bullets(rows, lambda r: f"{r['asset_id']} - {r['issue'][:60]} [{r['priority']}, {r['status']}, due {r['scheduled_date']}]"))
    if tool == "downtime_summary":
        if not rows:
            return "No completed maintenance with downtime has been recorded."
        return "Downtime from completed work, highest first:\n" + _bullets(rows[:6], lambda r: f"{r['asset_id']} - {r['asset_name']}: {r['downtime_hours']} h over {r['completed_tasks']} task(s)")
    if tool == "cost_summary":
        r = rows[0]
        top = ", ".join(f"{x['fault_category']} ({x['cost']:,.0f})" for x in r["by_fault_category"][:3])
        return f"Total recorded cost of completed maintenance is {r['total_maintenance_cost']:,.0f}. Highest-cost fault categories: {top}."
    if tool == "fault_categories":
        if not rows:
            return "No maintenance records are available."
        return "Maintenance tasks by fault category:\n" + _bullets(rows, lambda r: f"{r['fault_category']}: {r['count']} task(s)")
    return "I could not find an answer in the records."


# ---------------------------------------------------------------- chat entry
def chat(db, question: str) -> dict:
    tool, args, router_engine = route(db, question)
    if tool == "none":
        return {"answer": "I can only answer questions about the assets, predictions, readings and maintenance "
                          "records stored in AssetPulse. Try one of the suggested questions.",
                "engine": router_engine, "tool": None, "data": [], "suggestions": SUGGESTIONS,
                "disclaimer": DISCLAIMER}
    result = tools.run_tool(db, tool, args)
    answer, engine = None, "offline-template"
    if not result.get("error"):
        payload = json.dumps(result["records"][:25], default=str)[:9000]
        answer = llm.complete(prompts.ANSWER_SYSTEM, f"QUESTION: {question}\n\nDATA (JSON, retrieved from the database "
                              f"by tool '{tool}'):\n{payload}", max_tokens=450)
        if answer:
            engine = llm.provider() or "llm"
    if not answer:
        answer = render_offline(result)
    return {"answer": answer, "engine": engine, "tool": tool, "tool_args": result.get("args", {}),
            "title": result["title"], "data": result["records"][:50], "record_count": result["count"],
            "disclaimer": DISCLAIMER}


# ------------------------------------------------------------ recommendations
RULES = {
    "vibration_high": ("Vibration is above the usual healthy range",
                       "Inspect bearings, coupling alignment, mounting bolts and rotor balance."),
    "temperature_high": ("Temperature is above the usual healthy range",
                         "Check lubrication level and condition, cooling airflow/fluid path and load conditions."),
    "pressure_low": ("Pressure is below the usual healthy range",
                     "Look for leaks, worn seals, blocked filters or valve problems."),
    "current_high": ("Motor current is above the usual healthy range",
                     "Check electrical load, winding/insulation condition and any mechanical binding."),
    "speed_low": ("Rotational speed is below the usual healthy range",
                  "Inspect the drive, belt or coupling and check for slip or increased load."),
}


def _deviations(feats: dict, base: dict) -> list[str]:
    out = []
    if feats["vibration"] > base["vibration"]["p95"]:
        out.append("vibration_high")
    if feats["temperature"] > base["temperature"]["p95"]:
        out.append("temperature_high")
    if feats["pressure"] < base["pressure"]["p05"]:
        out.append("pressure_low")
    if feats["current"] > base["current"]["p95"]:
        out.append("current_high")
    if feats["rotational_speed"] < base["rotational_speed"]["p05"]:
        out.append("speed_low")
    return out


def recommend(db, asset_id: str, prediction: dict) -> dict:
    """Inspection considerations built from rules + prediction facts; an LLM may only rephrase them."""
    from app.services.ml_service import latest_features
    asset = db.assets.find_one({"asset_id": asset_id}, {"_id": 0})
    feats, _ = latest_features(db, asset_id)
    base = bundle.load().meta["healthy_baseline"]
    flags = _deviations(feats, base)
    observations = [RULES[f][0] for f in flags]
    suggestions = [RULES[f][1] for f in flags]
    cond = prediction["condition"]
    open_tasks = db.maintenance.count_documents({"asset_id": asset_id, "status": {"$in": list(an.OPEN_STATES)}})
    if cond == "Critical":
        suggestions.insert(0, "Prioritise an inspection at the earliest safe opportunity.")
    elif cond == "Warning":
        suggestions.insert(0, "Plan an inspection within the coming maintenance window.")
    else:
        suggestions.append("Continue routine monitoring; no condition-based action is indicated by the model.")
    if not flags and cond != "Healthy":
        observations.append("No single sensor is outside its healthy range; the pattern across sensors drives the prediction.")
        suggestions.append("Review the sensor trend charts for gradual changes over the last weeks.")
    if open_tasks:
        suggestions.append(f"{open_tasks} maintenance task(s) are already open for this asset - review them before creating new ones.")

    facts = {"asset": asset["asset_name"], "type": asset["machine_type"], "predicted_condition": cond,
             "estimated_remaining_life": prediction["rul_display"], "model_confidence": prediction["confidence"],
             "observations": observations, "candidate_suggestions": suggestions, "open_tasks": open_tasks}
    text = llm.complete(prompts.RECOMMEND_SYSTEM, "FACTS:\n" + json.dumps(facts), max_tokens=400)
    engine = (llm.provider() or "llm") if text else "offline-template"
    if not text:
        text = "\n".join(f"- {s}" for s in suggestions) + "\n\nThese are suggestions only - a technician must review them and follow the manufacturer's procedures."
    return {"asset_id": asset_id, "asset_name": asset["asset_name"], "condition": cond,
            "rul_display": prediction["rul_display"], "confidence": prediction["confidence"],
            "observations": observations, "suggestions": suggestions, "text": text, "engine": engine,
            "limitations": LIMITATIONS[:2], "disclaimer": DISCLAIMER}
