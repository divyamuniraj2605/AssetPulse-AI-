"""Shared constants for ML training and prediction."""

SENSORS = ["temperature", "vibration", "pressure", "rotational_speed", "current"]
FEATURES = [*SENSORS, "operating_hours"]          # operating_hours = hours since last overhaul
CLUSTER_FEATURES = SENSORS

RUL_CAP = 120                                     # RUL target is capped (piece-wise linear degradation)
CRITICAL_RUL = 20                                 # RUL <= 20 days  -> Critical
WARNING_RUL = 60                                  # RUL <= 60 days  -> Warning, otherwise Healthy
CONDITIONS = ["Healthy", "Warning", "Critical"]

CLUSTER_NAMES = ["Normal operating pattern", "Elevated stress pattern", "High stress pattern"]

LIMITATIONS = [
    "Models are trained on SYNTHETIC run-to-failure data; they are a prototype and may not generalise to a real machine.",
    "RUL is capped at 120 days: a value shown as '120+' means 'at least 120 days', not an exact estimate.",
    "A Warning or Critical class is not proof that a machine will fail, and Healthy is not a guarantee it will not.",
    "Output is decision support only; a qualified technician must review it. Never override manufacturer procedures or safety rules.",
]


def condition_from_rul(rul: float) -> str:
    if rul <= CRITICAL_RUL:
        return "Critical"
    if rul <= WARNING_RUL:
        return "Warning"
    return "Healthy"
