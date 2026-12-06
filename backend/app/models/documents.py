"""Document shapes (MongoDB collections) and small factory helpers.

users            user_id, name, email, password_hash, role, is_active, created_at
assets           asset_id, asset_name, machine_type, manufacturer, location, installation_date, status,
                 health{condition, rul_days, rul_display, cluster, confidence, model_version, predicted_at}, created_at
readings         asset_id, timestamp, temperature, vibration, pressure, rotational_speed, current,
                 operating_hours, is_outlier, date
daily_aggregates asset_id, date, n_readings, <sensor>_mean, temperature_max, vibration_max
predictions      asset_id, predicted_at, rul_days, condition, probabilities, cluster, model_version, inputs, requested_by
maintenance      maintenance_id, asset_id, issue, fault_category, priority, status, assigned_technician(user_id),
                 scheduled_date, completion_date, action_taken, cost, downtime_hours, created_by, created_at
reports          report_id, report_type, title, period, engine, data, content_md, created_by, created_at
uploads          upload_id, dataset_type, filename, etl, load, processed_file, uploaded_by, created_at
"""
import uuid
from datetime import datetime

ROLES = ("admin", "manager", "technician")
ASSET_STATUSES = ("active", "inactive", "under_maintenance", "retired")
PRIORITIES = ("low", "medium", "high", "critical")
TASK_STATUSES = ("open", "in_progress", "completed", "cancelled")
FAULT_CATEGORIES = ("Bearing wear", "Overheating", "Lubrication", "Misalignment", "Electrical",
                    "Seal leak", "Imbalance", "Other")


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:8].upper()}" if prefix else uuid.uuid4().hex


def now() -> datetime:
    return datetime.utcnow()
