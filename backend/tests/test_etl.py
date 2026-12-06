import io

import numpy as np
import pandas as pd
import pytest

from app.etl.pipeline import clean_dataframe
from app.etl.transform import ETLValidationError, daily_aggregates


def make_readings(n=30):
    ts = pd.date_range("2026-01-01", periods=n, freq="D").strftime("%Y-%m-%d")
    return pd.DataFrame({"Asset ID": ["a-1"] * n, "Timestamp": ts, "Temperature": np.linspace(60, 65, n),
                         "Vibration": np.linspace(2, 3, n), "Pressure": 84.0, "Rotational Speed": 2900.0,
                         "Current": 14.0, "Operating Hours": np.arange(n) * 20.0}).astype(str)


def test_column_names_normalised_and_ids_uppercased():
    df, rep = clean_dataframe(make_readings(), "readings")
    assert set(df.asset_id) == {"A-1"} and rep.rows_out == 30


def test_duplicates_removed_and_counted():
    raw = pd.concat([make_readings(), make_readings().iloc[:5]], ignore_index=True)
    df, rep = clean_dataframe(raw, "readings")
    assert rep.duplicates_removed == 5 and len(df) == 30


def test_missing_values_interpolated():
    raw = make_readings()
    raw.loc[10, "Temperature"] = None
    df, rep = clean_dataframe(raw, "readings")
    assert rep.missing_values_filled == 1 and df.temperature.isna().sum() == 0
    assert 61 < df.loc[10, "temperature"] < 64


def test_out_of_range_values_treated_as_missing_not_kept():
    raw = make_readings()
    raw.loc[3, "Vibration"] = "9999"
    df, rep = clean_dataframe(raw, "readings")
    assert rep.out_of_range_values == 1 and df.vibration.max() < 50


def test_invalid_timestamp_row_dropped():
    raw = make_readings()
    raw.loc[0, "Timestamp"] = "not a date"
    df, rep = clean_dataframe(raw, "readings")
    assert rep.invalid_rows_dropped == 1 and len(df) == 29


def test_missing_required_column_raises_clear_error():
    with pytest.raises(ETLValidationError, match="vibration"):
        clean_dataframe(make_readings().drop(columns=["Vibration"]), "readings")


def test_outliers_flagged_not_removed():
    raw = make_readings(60)
    raw.loc[30, "Temperature"] = "250"        # in physical range but wildly unusual
    df, rep = clean_dataframe(raw, "readings")
    assert rep.outliers_flagged >= 1 and len(df) == 60 and df.is_outlier.sum() >= 1


def test_daily_aggregates():
    df, _ = clean_dataframe(make_readings(10), "readings")
    agg = daily_aggregates(df)
    assert len(agg) == 10 and {"temperature_mean", "vibration_max", "n_readings"} <= set(agg.columns)


def test_maintenance_cleaning_rules():
    raw = pd.DataFrame({"asset_id": ["ast-001", "ast-001", "ast-002"], "issue": ["Noise", "Noise", "Leak"],
                        "priority": ["HIGH", "HIGH", "urgent"], "scheduled_date": ["2026-12-01", "2026-12-01", "2026-12-02"],
                        "status": ["Open", "Open", "open"], "cost": ["100", "100", "-5"]})
    df, rep = clean_dataframe(raw, "maintenance")
    assert len(df) == 1 and df.iloc[0].priority == "high"       # duplicate merged, invalid priority dropped
    assert rep.duplicates_removed == 1 and rep.invalid_rows_dropped == 1


def test_training_dataset_pipeline_on_real_raw_file():
    from app.config import settings
    raw = pd.read_csv(settings.DATA_DIR / "raw" / "predictive_maintenance_raw.csv", dtype=str)
    df, rep = clean_dataframe(raw, "training")
    assert rep.duplicates_removed > 0 and rep.missing_values_filled > 0 and rep.out_of_range_values > 0
    assert df[["temperature", "vibration", "pressure", "rotational_speed", "current"]].isna().sum().sum() == 0
    assert len(df) >= 1000
