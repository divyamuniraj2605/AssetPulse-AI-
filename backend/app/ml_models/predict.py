"""Load the saved models and make predictions (pure functions, no database access)."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path

import joblib
import pandas as pd

from app.config import settings
from app.ml_models.features import (CLUSTER_FEATURES, FEATURES, LIMITATIONS, RUL_CAP, condition_from_rul)

log = logging.getLogger("assetpulse.predict")


class ModelBundle:
    def __init__(self, model_dir: Path | None = None):
        self.model_dir = Path(model_dir or settings.MODEL_DIR)
        self._lock = threading.Lock()
        self._loaded = False
        self.rul = self.clf = self.cluster = None
        self.meta: dict = {}

    def available(self) -> bool:
        return all((self.model_dir / f).exists() for f in
                   ("rul_model.joblib", "condition_model.joblib", "cluster_model.joblib", "metadata.json"))

    def load(self, force: bool = False) -> "ModelBundle":
        with self._lock:
            if self._loaded and not force:
                return self
            if not self.available():
                raise FileNotFoundError(
                    f"No trained models in {self.model_dir}. Run: python -m app.ml_models.train_model")
            self.rul = joblib.load(self.model_dir / "rul_model.joblib")
            self.clf = joblib.load(self.model_dir / "condition_model.joblib")
            self.cluster = joblib.load(self.model_dir / "cluster_model.joblib")
            self.meta = json.loads((self.model_dir / "metadata.json").read_text())
            self._loaded = True
            log.info("Loaded ML models, version %s", self.meta.get("version"))
        return self

    def predict(self, features: dict) -> dict:
        self.load()
        row = pd.DataFrame([{f: float(features[f]) for f in FEATURES}])
        rul = float(min(max(self.rul.predict(row[FEATURES])[0], 0.0), RUL_CAP))
        proba = self.clf.predict_proba(row[FEATURES])[0]
        probabilities = {c: round(float(p), 4) for c, p in zip(self.clf.classes_, proba)}
        condition = max(probabilities, key=probabilities.get)
        cid = int(self.cluster.predict(row[CLUSTER_FEATURES])[0])
        capped = rul >= RUL_CAP - 0.5
        return {
            "rul_days": round(rul, 1),
            "rul_display": f"{RUL_CAP}+ days" if capped else f"{round(rul)} days",
            "rul_capped": capped,
            "condition": condition,
            "probabilities": probabilities,
            "confidence": round(probabilities[condition], 4),
            "rul_based_condition": condition_from_rul(rul),
            "models_agree": condition == condition_from_rul(rul),
            "cluster": {"id": cid, "label": self.meta["cluster_names"][str(cid)]},
            "inputs": {f: float(features[f]) for f in FEATURES},
            "model_info": self.model_info(),
            "limitations": LIMITATIONS,
        }

    def model_info(self) -> dict:
        m = self.meta
        reg = m["regression"]
        clf = m["classification"]
        sel_reg = next(x for x in reg["models"] if x["model"] == reg["selected"])
        sel_clf = next(x for x in clf["models"] if x["model"] == clf["selected"])
        return {
            "version": m["version"], "trained_at": m["trained_at"], "synthetic_data": m["synthetic_data"],
            "regression_model": reg["selected"], "regression_test_metrics": sel_reg["test"],
            "classification_model": clf["selected"], "classification_test_metrics": sel_clf["test"],
            "clustering": f"K-Means (k={m['clustering']['k']})",
        }


bundle = ModelBundle()
