# 08 · Data Engineering Documentation

## 1. ETL architecture (diagram: `docs/diagrams/etl_flow.png`)
CSV (upload `/api/data/upload`, or CLI) → **Extract** → **Transform** → **Load** → MongoDB (+ processed CSV in storage/S3).
Code: `backend/app/etl/{extract,transform,load,pipeline}.py`. Each run returns an **ETLReport** (counters) stored in `uploads`.

## 2. Extract
Size limit 10 MB, `.csv` only, UTF-8/BOM tolerant, required columns checked per dataset type
(`sensor_readings`, `assets`, `maintenance`). Templates downloadable at `/api/data/template/{type}`.
The original upload is saved to local storage or S3 `uploads/`.

## 3. Transform (Pandas)
1. Normalise column names (trim, lower-case, underscores).
2. Type conversion with coercion (bad numbers/dates → NaN/NaT).
3. Drop rows with missing key (asset_id/timestamp).
4. De-duplicate on asset_id + timestamp (keep last).
5. Range validation: physical limits (e.g. vibration 0–50, temperature −50–300); violations → NaN (glitch).
6. Missing values: time interpolation (max 3 steps) per asset → asset median → global median.
7. Outliers: IQR × 3 → flagged `is_outlier=true`, kept (engineers decide).
8. Daily aggregates per asset (mean, max).
Result on training data: 8,302 → 8,261 rows; 41 duplicates, 16 glitches, 346 values filled.

## 4. Load
Upsert readings (idempotent on asset_id+timestamp), write `daily_aggregates`, record the upload with counters,
unknown asset ids are rejected and reported. Assets/maintenance uploads create/update documents with validation.

## 5. Processing and storage
Pandas for the in-app path (files ≤10 MB). MongoDB collections: `readings`, `daily_aggregates`, `assets`, `maintenance`, `predictions`, `uploads`, `reports`, `users`.
Files: local `storage/` or S3 bucket (`uploads/`, `processed/`, `reports/`). Lambda validates `uploads/*.csv` (header and row sanity) and writes a verdict to `validation/`.

## 6. PySpark demonstration (`backend/scripts/pyspark_demo.py`)
Generates 2,000,000+ synthetic readings (200 machines) with injected dirt, then applies the same rule set in Spark (`local[*]`, Spark 4.3.0) and in Pandas.

| Metric | Value |
|--------|-------|
| Rows read | 2,010,000 |
| Duplicates removed | 10,000 |
| Out-of-range values nulled | 4,000 |
| Daily aggregate rows | 21,000 |
| Spark time | 37.2 s |
| Pandas time | 4.2 s |
| Row counts of the two results | match |

**Honest reading:** on one laptop-class machine Pandas was ~9× faster; Spark has start-up and shuffle overhead and pays off only when data exceed one machine's memory or run on a cluster. The Spark fill logic (forward-fill, then median) is simplified relative to the Pandas ETL (interpolation). The demo shows the technique and equivalence of counts, not a performance win.
Run: `cd backend && python scripts/pyspark_demo.py --rows 500000` (needs Java and `pip install pyspark`).
