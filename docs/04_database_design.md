# 04 · Database Design (MongoDB document model)

![ER](diagrams/er_diagram.png)

| Collection | Key fields | Relationships |
|------------|-----------|---------------|
| users | user_id, name, email (unique), password_hash, role, is_active, created_at | assigned to maintenance |
| assets | asset_id (unique), asset_name, machine_type, manufacturer, location, installation_date, status, health{condition, rul_days, rul_display, cluster, confidence, model_version, predicted_at}, created_at | 1—N readings, predictions, maintenance |
| readings | asset_id, timestamp, temperature, vibration, pressure, rotational_speed, current, operating_hours, is_outlier, date | unique (asset_id, timestamp) |
| daily_aggregates | asset_id, date, n_readings, *_mean, temperature_max, vibration_max | derived from readings |
| predictions | asset_id, predicted_at, rul_days, condition, probabilities, cluster, model_version, inputs, requested_by | history per asset |
| maintenance | maintenance_id, asset_id, issue, fault_category, priority, status, assigned_technician, scheduled_date, completion_date, action_taken, cost, downtime_hours, created_by | N—1 asset, N—1 user |
| reports | report_id, report_type, title, period, engine, data, content_md, created_by, created_at | |
| uploads | upload_id, dataset_type, filename, etl, load, processed_file, uploaded_by, created_at | audit of ETL runs |

Embedding choice: the latest `health` is embedded in `assets` for fast list views; full history lives in `predictions`.
Indexes are created at start-up (`init_indexes`): unique on users.email/user_id, assets.asset_id, (readings.asset_id, timestamp), (daily_aggregates.asset_id, date), maintenance_id, report_id, upload_id; lookup indexes on predictions and (maintenance.asset_id, status).
Referential integrity is enforced in the application layer because MongoDB has no foreign keys: deleting an asset (admin only) cascades to its readings, daily aggregates, predictions and maintenance records; assigning a task requires an existing technician.
