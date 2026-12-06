import importlib.util
import pathlib

LAMBDA = pathlib.Path(__file__).resolve().parents[2] / "deploy" / "aws" / "lambda" / "csv_validator" / "lambda_function.py"


def load():
    spec = importlib.util.spec_from_file_location("csv_validator", LAMBDA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validate_good_readings_csv():
    m = load()
    r = m.validate_csv(b"asset_id,timestamp,temperature,vibration,pressure,rotational_speed,current,operating_hours\nA,2026-01-01,1,1,1,1,1,1\n", "readings")
    assert r["valid"] and r["rows"] == 1


def test_validate_reports_missing_columns():
    m = load()
    r = m.validate_csv(b"asset_id,timestamp\nA,2026-01-01\n", "readings")
    assert not r["valid"] and "temperature" in r["missing_columns"]


def test_detect_dataset_type_from_key():
    m = load()
    assert m.detect_type("uploads/abc/readings_dec.csv") == "readings"
    assert m.detect_type("uploads/abc/maintenance.csv") == "maintenance"
