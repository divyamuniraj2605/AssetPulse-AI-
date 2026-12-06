import pytest

from app.ml_models.predict import bundle

HEALTHY = dict(temperature=62, vibration=2.0, pressure=84, rotational_speed=2900, current=14, operating_hours=300)
WORN = dict(temperature=80, vibration=6.0, pressure=72, rotational_speed=2810, current=20, operating_hours=4500)


def test_models_metadata_has_three_ml_components():
    m = bundle.load().meta
    assert len(m["regression"]["models"]) >= 2 and len(m["classification"]["models"]) >= 2
    assert m["clustering"]["k"] == 3 and m["dataset"]["clean_rows"] >= 1000


def test_regression_beats_mean_baseline():
    m = bundle.load().meta["regression"]
    sel = next(x for x in m["models"] if x["model"] == m["selected"])
    assert sel["test"]["MAE"] < m["baseline_mean_predictor_test"]["MAE"]
    assert sel["test"]["R2"] > 0.7


def test_classifier_quality_on_held_out_machines():
    m = bundle.load().meta["classification"]
    sel = next(x for x in m["models"] if x["model"] == m["selected"])
    assert sel["test"]["accuracy"] > 0.8 and sel["test"]["f1_macro"] > 0.7


def test_prediction_direction_is_sensible():
    good, bad = bundle.predict(HEALTHY), bundle.predict(WORN)
    assert good["condition"] == "Healthy" and bad["condition"] in ("Warning", "Critical")
    assert good["rul_days"] > bad["rul_days"]
    assert abs(sum(good["probabilities"].values()) - 1) < 1e-3
    assert bad["cluster"]["label"] != good["cluster"]["label"]


def test_predict_endpoint(client, tech):
    r = client.post("/api/ml/predict", headers=tech, json=WORN)
    assert r.status_code == 200
    body = r.json()
    assert {"rul_days", "condition", "probabilities", "confidence", "cluster", "model_info", "limitations"} <= set(body)


def test_predict_endpoint_validates_input(client, tech):
    assert client.post("/api/ml/predict", headers=tech, json={**HEALTHY, "vibration": -1}).status_code == 422
    assert client.post("/api/ml/predict", headers=tech, json={"temperature": 60}).status_code == 422


def test_model_metadata_endpoint(client, tech):
    r = client.get("/api/ml/models", headers=tech)
    assert r.status_code == 200 and r.json()["synthetic_data"] is True and r.json()["limitations"]


def test_train_endpoint_admin_only(client, manager):
    assert client.post("/api/ml/train", headers=manager).status_code == 403
