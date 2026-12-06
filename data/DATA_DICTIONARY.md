# Data Dictionary

All data are **synthetic** (generator: `backend/scripts/generate_dataset.py`, seed 42).

## predictive_maintenance_raw.csv (ML training set, 8,302 rows raw)
| Field | Type | Unit / range | Description |
|-------|------|--------------|-------------|
| asset_id | string | TRN-001…TRN-040 | Training machine id |
| timestamp | date | | Reading date |
| temperature | float | °C, valid −50…300 | Bearing/housing temperature |
| vibration | float | mm/s, valid 0…50 | RMS vibration; 9999 = injected sensor glitch |
| pressure | float | valid 0…1000 | Discharge/line pressure |
| rotational_speed | float | rpm, valid 0…20000 | Shaft speed |
| current | float | A, valid 0…1000 | Motor current |
| operating_hours | float | ≥0 | Hours since last overhaul |
| rul_days | int | 0…120 | Target: remaining useful life (capped) |

Derived: `condition` = Critical (RUL ≤20), Warning (≤60), Healthy.

## assets.csv (15 rows)
asset_id (AST-nnn, unique), asset_name, machine_type, manufacturer, location, installation_date (YYYY-MM-DD), status (active/inactive/under_maintenance/retired).

## sensor_readings.csv (2,017 rows)
asset_id, timestamp, temperature, vibration, pressure, rotational_speed, current, operating_hours (same units as above).

## maintenance_records.csv (47 rows)
asset_id, issue, fault_category (Bearing wear, Overheating, Lubrication, Misalignment, Electrical, Seal leak, Imbalance, Other), priority (low/medium/high/critical), status (open/in_progress/completed/cancelled), scheduled_date, completion_date, action_taken, cost, downtime_hours.

## Injected data-quality problems (raw file)
Missing sensor values, vibration=9999 glitches, duplicate (asset_id, timestamp) rows. See `docs/05_dataset_documentation.md`.
