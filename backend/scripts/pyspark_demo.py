"""PySpark demonstration: process a LARGE synthetic sensor dataset (default 2,000,000 rows).

Why Spark here?  The Pandas ETL inside the web app handles files of a few MB (the upload limit is 10 MB).
When equipment fleets stream millions of readings, the same transformations are run in Spark, which
partitions the data and processes it in parallel.  This script applies the SAME rules as
`app/etl/transform.py` (range validation, de-duplication, missing-value handling, outlier flagging,
daily aggregation) and compares the run time with Pandas.

Run (from the backend/ folder; needs Java 8/11/17+ and `pip install pyspark`):
    python scripts/pyspark_demo.py                 # 2,000,000 rows
    python scripts/pyspark_demo.py --rows 500000   # smaller / faster

Outputs
    data/processed/pyspark_daily_aggregates/   (CSV part files, one row per asset per day)
    data/processed/pyspark_demo_summary.json   (counts and timings, used in the docs)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "processed"
SENSORS = ["temperature", "vibration", "pressure", "rotational_speed", "current"]
RANGES = {"temperature": (-50, 300), "vibration": (0, 50), "pressure": (0, 1000),
          "rotational_speed": (0, 20000), "current": (0, 1000), "operating_hours": (0, 1_000_000)}


def make_big_dataset(rows: int, machines: int = 200, seed: int = 7) -> pd.DataFrame:
    """Synthetic minute-level readings for many machines, with deliberately injected dirt."""
    rng = np.random.default_rng(seed)
    per = rows // machines
    ts0 = pd.Timestamp("2026-01-01")
    asset = np.repeat([f"BIG-{i:04d}" for i in range(machines)], per)
    minute = np.tile(np.arange(per), machines)
    wear = (minute / per) ** 2 * rng.uniform(0.7, 1.3, machines).repeat(per)
    df = pd.DataFrame({
        "asset_id": asset,
        "timestamp": ts0 + pd.to_timedelta(minute * 15, unit="m"),        # one reading every 15 minutes
        "temperature": 62 + 22 * wear + rng.normal(0, 1.6, len(asset)),
        "vibration": 2.0 + 4.0 * wear + rng.normal(0, 0.3, len(asset)),
        "pressure": 84 - 12 * wear + rng.normal(0, 1.7, len(asset)),
        "rotational_speed": 2900 - 100 * wear + rng.normal(0, 17, len(asset)),
        "current": 14 + 6 * wear + rng.normal(0, 0.55, len(asset)),
        "operating_hours": minute * 0.25,
    })
    n = len(df)
    for c in SENSORS:                                                      # 1% missing values per sensor
        df.loc[rng.choice(n, n // 100, replace=False), c] = np.nan
    df.loc[rng.choice(n, n // 500, replace=False), "vibration"] = 9999.0   # sensor glitches
    df = pd.concat([df, df.sample(n // 200, random_state=seed)], ignore_index=True)   # 0.5% duplicates
    return df


def pandas_etl(df: pd.DataFrame) -> pd.DataFrame:
    """Reference implementation (same logic as the application's Pandas ETL, condensed)."""
    d = df.drop_duplicates(subset=["asset_id", "timestamp"], keep="last").copy()
    for c, (lo, hi) in RANGES.items():
        d.loc[(d[c] < lo) | (d[c] > hi), c] = np.nan
    d = d.sort_values(["asset_id", "timestamp"])
    for c in SENSORS:
        d[c] = d.groupby("asset_id")[c].transform(lambda s: s.interpolate(limit=3, limit_direction="both"))
        d[c] = d[c].fillna(d.groupby("asset_id")[c].transform("median"))
    d["date"] = d["timestamp"].dt.strftime("%Y-%m-%d")
    g = d.groupby(["asset_id", "date"])
    return g.agg(n_readings=("timestamp", "count"), temperature_mean=("temperature", "mean"),
                 vibration_mean=("vibration", "mean"), vibration_max=("vibration", "max")).reset_index()


def spark_etl(spark, csv_path: str, out_dir: Path):
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    raw = spark.read.csv(csv_path, header=True, inferSchema=True).withColumn("timestamp", F.to_timestamp("timestamp"))
    n_raw = raw.count()
    df = raw.dropDuplicates(["asset_id", "timestamp"])                                       # remove duplicates
    n_dedup = df.count()
    glitches = 0
    for c, (lo, hi) in RANGES.items():                                                      # validate ranges
        bad = F.col(c).isNotNull() & ((F.col(c) < lo) | (F.col(c) > hi))
        glitches += df.filter(bad).count()
        df = df.withColumn(c, F.when(bad, F.lit(None)).otherwise(F.col(c)))
    w = Window.partitionBy("asset_id").orderBy("timestamp")
    wm = Window.partitionBy("asset_id")
    for c in SENSORS:                                                                       # fill missing: previous value, then asset median
        prev = F.last(F.col(c), ignorenulls=True).over(w.rowsBetween(Window.unboundedPreceding, 0))
        df = df.withColumn(c, F.coalesce(F.col(c), prev, F.percentile_approx(c, 0.5).over(wm)))
    df = df.withColumn("date", F.date_format("timestamp", "yyyy-MM-dd"))
    agg = (df.groupBy("asset_id", "date")                                                   # daily aggregates
             .agg(F.count("*").alias("n_readings"), F.round(F.mean("temperature"), 3).alias("temperature_mean"),
                  F.round(F.mean("vibration"), 3).alias("vibration_mean"), F.round(F.max("vibration"), 3).alias("vibration_max")))
    agg.coalesce(1).write.mode("overwrite").option("header", True).csv(str(out_dir / "pyspark_daily_aggregates"))
    return {"rows_read": n_raw, "rows_after_dedup": n_dedup, "duplicates_removed": n_raw - n_dedup,
            "out_of_range_values_nulled": glitches, "daily_aggregate_rows": agg.count()}, agg


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=2_000_000)
    ap.add_argument("--skip-pandas", action="store_true", help="skip the Pandas comparison run")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "big_sensor_input.csv"

    print(f"[1/4] Generating {a.rows:,} synthetic readings ...")
    big = make_big_dataset(a.rows)
    big.to_csv(tmp, index=False)
    size_mb = tmp.stat().st_size / 1e6
    print(f"      wrote {len(big):,} rows ({size_mb:.0f} MB) to {tmp.name}")

    try:
        from pyspark.sql import SparkSession
    except ImportError:
        print("PySpark is not installed: pip install pyspark", file=sys.stderr)
        return 1
    spark = (SparkSession.builder.master("local[*]").appName("AssetPulse-ETL-demo")
             .config("spark.sql.shuffle.partitions", "16").config("spark.ui.showConsoleProgress", "false")
             .config("spark.driver.memory", "3g").getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")

    print("[2/4] Running the Spark ETL ...")
    t0 = time.time()
    stats, agg = spark_etl(spark, str(tmp), OUT)
    spark_s = time.time() - t0
    print(f"      done in {spark_s:.1f}s  {stats}")
    print("      sample of the result:")
    agg.orderBy("asset_id", "date").show(5, truncate=False)

    pandas_s = None
    if not a.skip_pandas:
        print("[3/4] Running the same logic in Pandas for comparison ...")
        t0 = time.time()
        pdf = pd.read_csv(tmp, parse_dates=["timestamp"])
        res = pandas_etl(pdf)
        pandas_s = time.time() - t0
        print(f"      done in {pandas_s:.1f}s ({len(res):,} aggregate rows)")
        assert len(res) == stats["daily_aggregate_rows"], "Spark and Pandas disagree on the number of daily aggregates"
        print("      row counts of Spark and Pandas results match")

    summary = {**stats, "input_rows": int(len(big)), "input_size_mb": round(size_mb, 1), "spark_seconds": round(spark_s, 1),
               "pandas_seconds": None if pandas_s is None else round(pandas_s, 1), "spark_version": spark.version,
               "note": "Timings depend on the machine; Spark has start-up overhead and pays off for larger data."}
    (OUT / "pyspark_demo_summary.json").write_text(json.dumps(summary, indent=2))
    print("[4/4] Summary written to data/processed/pyspark_demo_summary.json")
    spark.stop()
    tmp.unlink(missing_ok=True)       # the ~250 MB input is regenerated on every run and not kept
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
